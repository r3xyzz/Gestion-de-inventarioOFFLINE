"""Lectura de archivos CSV de productos: convierte el texto en datos.

Acepta el mismo formato que exporta la app. No toca la base de datos.
"""

import csv
import io
import re
import unicodedata
from dataclasses import dataclass
from pathlib import Path

# Encabezado (sin acentos ni mayúsculas) -> campo
COLUMNAS = {
    "sku": "sku",
    "nombre": "nombre",
    "categoria": "categoria",
    "precio": "precio",
    "costo": "costo",
    "stock": "stock",
    "stock inicial": "stock",
    "stock minimo": "stock_minimo",
}
CALCULADAS = {"valor total", "estado"}  # la app las exporta, pero no se importan


class CsvError(Exception):
    """El archivo completo no se puede leer."""


@dataclass
class FilaCsv:
    linea: int
    datos: dict[str, str]
    sobran_datos: bool


def leer_csv(ruta: str | Path) -> tuple[list[FilaCsv], list[str]]:
    """Devuelve (filas, columnas ignoradas)."""
    texto = _decodificar(Path(ruta).read_bytes())
    primera = next((linea for linea in texto.splitlines() if linea.strip()), "")
    separador = max(";,\t", key=primera.count)
    lector = csv.reader(io.StringIO(texto, newline=""), delimiter=separador)
    try:
        encabezado = next((fila for fila in lector if any(c.strip() for c in fila)), [])
        campos = [COLUMNAS.get(_simplificar(c)) for c in encabezado]
        usados = [c for c in campos if c]
        if not {"sku", "nombre"} <= set(usados):
            raise CsvError("El archivo debe ser un CSV con las columnas SKU y Nombre en la primera fila.")
        if len(usados) != len(set(usados)):
            raise CsvError("El archivo tiene columnas repetidas.")

        filas = []
        for celdas in lector:
            if any(c.strip() for c in celdas):
                datos = {campo: valor.strip() for campo, valor in zip(campos, celdas) if campo}
                sobran = any(c.strip() for c in celdas[len(campos):])
                filas.append(FilaCsv(lector.line_num, datos, sobran))
    except csv.Error as e:
        raise CsvError(f"El CSV está dañado (línea {lector.line_num}): {e}") from None

    ignoradas = [
        titulo.strip()
        for titulo, campo in zip(encabezado, campos)
        if campo is None and titulo.strip() and _simplificar(titulo) not in CALCULADAS
    ]
    return filas, ignoradas


def leer_precio(texto: str, campo: str = "el precio") -> float:
    """Acepta 4990 | 1234,5 | 1234.5 | $1.234,50 | 1,234.50. Vacío = 0.

    '4.990' se rechaza: puede ser 4990 o 4,99, y adivinar mal
    cambiaría el precio mil veces.
    """
    limpio = re.sub(r"[\s$]", "", texto)
    if not limpio:
        return 0.0
    if re.fullmatch(r"[1-9]\d{0,2}[.,]\d{3}", limpio):
        raise ValueError(
            f"{campo} '{texto}' es ambiguo; escríbelo sin separador de miles "
            f"(ej: {re.sub('[.,]', '', limpio)})"
        )
    if re.fullmatch(r"[1-9]\d{0,2}(\.\d{3})+(,\d+)?", limpio):
        limpio = limpio.replace(".", "").replace(",", ".")
    elif re.fullmatch(r"[1-9]\d{0,2}(,\d{3})+(\.\d+)?", limpio):
        limpio = limpio.replace(",", "")
    elif re.fullmatch(r"\d+([.,]\d+)?", limpio):
        limpio = limpio.replace(",", ".")
    else:
        raise ValueError(f"{campo} '{texto}' no es un número válido (ej: 4990 o 4990,5)")
    return float(limpio)


def leer_entero(texto: str, campo: str) -> int:
    if not texto:
        return 0
    if not re.fullmatch(r"\d{1,12}", texto):
        raise ValueError(f"{campo} '{texto}' debe ser un número entero, sin puntos ni comas")
    return int(texto)


def leer_sku(texto: str) -> str:
    """Excel convierte los códigos largos en 7,80123E+12 y se pierden cifras."""
    if re.fullmatch(r"\d([.,]\d+)?E\+\d+", texto, re.IGNORECASE):
        raise ValueError(
            f"Excel cambió el SKU a '{texto}'; dale formato de texto a esa columna y corrígelo"
        )
    return texto


def _decodificar(contenido: bytes) -> str:
    # Excel en español puede guardar en UTF-8 o en la codificación de Windows
    for codificacion in ("utf-8-sig", "cp1252"):
        try:
            return contenido.decode(codificacion)
        except UnicodeDecodeError:
            continue
    raise CsvError("El archivo no es un CSV de texto.")


def _simplificar(titulo: str) -> str:
    """' Categoría ' -> 'categoria'"""
    descompuesto = unicodedata.normalize("NFD", titulo.strip().lower())
    return "".join(c for c in descompuesto if not unicodedata.combining(c))
