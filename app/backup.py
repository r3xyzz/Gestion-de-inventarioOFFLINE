"""Copias de seguridad de la base de datos.

Se usa la función de respaldo de SQLite en vez de copiar el archivo a mano:
así la copia siempre queda completa, aunque la app esté abierta.
"""

import os
import sqlite3
import tempfile
from datetime import date, datetime
from pathlib import Path

from app.database import SCHEMA, migrar

MAX_AUTOMATICOS = 30
TABLAS = ("categorias", "productos", "movimientos")


class RespaldoError(Exception):
    """El respaldo no se puede crear o el archivo elegido no sirve."""


def crear_respaldo(conn, destino: str | Path) -> Path:
    """Copia toda la base en `destino`. Se escribe primero en un archivo
    temporal: si algo falla, un respaldo anterior con ese nombre no se pierde."""
    destino = Path(destino)
    if _es_la_base_activa(conn, destino):
        raise RespaldoError("Elige otro archivo: ese es el que la app está usando.")
    destino.parent.mkdir(parents=True, exist_ok=True)
    fd, temporal = tempfile.mkstemp(dir=destino.parent, suffix=".tmp")
    os.close(fd)
    try:
        copia = sqlite3.connect(temporal)
        try:
            conn.backup(copia)
        finally:
            copia.close()
        os.replace(temporal, destino)
    finally:
        Path(temporal).unlink(missing_ok=True)
    return destino


def traer_base_antigua(origen: Path, destino: Path) -> bool:
    """Copia la base desde su ubicación anterior, solo si en la nueva no hay ninguna.
    El archivo original no se modifica ni se borra."""
    if destino.exists() or not origen.is_file():
        return False
    conn = sqlite3.connect(origen)
    try:
        crear_respaldo(conn, destino)
    finally:
        conn.close()
    return True


def respaldo_automatico(conn, carpeta: str | Path) -> Path | None:
    """Guarda una copia por día y conserva las últimas MAX_AUTOMATICOS.

    Una base vacía no se respalda: si se perdió el archivo original, las
    copias vacías terminarían reemplazando a las buenas.
    """
    carpeta = Path(carpeta)
    destino = carpeta / f"auto_{date.today():%Y-%m-%d}.db"
    vacia = not conn.execute(
        "SELECT EXISTS (SELECT 1 FROM productos) OR EXISTS (SELECT 1 FROM categorias)"
    ).fetchone()[0]
    if vacia or destino.exists():
        return None
    crear_respaldo(conn, destino)
    # El nombre lleva la fecha, así que el orden alfabético es el cronológico
    for viejo in sorted(carpeta.glob("auto_????-??-??.db"))[:-MAX_AUTOMATICOS]:
        viejo.unlink()
    return destino


def restaurar_respaldo(conn, origen: str | Path, carpeta: str | Path) -> Path:
    """Reemplaza todos los datos por los de `origen`.

    Antes guarda una copia de los datos actuales en `carpeta` y devuelve su ruta.
    """
    origen = Path(origen)
    if not origen.is_file():
        raise RespaldoError("El archivo no existe.")
    if _es_la_base_activa(conn, origen):
        raise RespaldoError("Ese es el archivo que la app está usando, no un respaldo.")

    # Se carga y revisa en memoria: la base real no se toca hasta saber que sirve
    memoria = sqlite3.connect(":memory:")
    try:
        try:
            archivo = sqlite3.connect(origen)
            try:
                archivo.backup(memoria)
            finally:
                archivo.close()
            migrar(memoria)  # los respaldos de versiones anteriores también sirven
            valido = _es_inventario_valido(memoria)
        except sqlite3.DatabaseError:
            valido = False
        if not valido:
            raise RespaldoError("El archivo no es un respaldo válido de este programa.")

        previa = crear_respaldo(
            conn, Path(carpeta) / f"antes_de_restaurar_{datetime.now():%Y-%m-%d_%H%M%S_%f}.db"
        )
        memoria.backup(conn)
    finally:
        memoria.close()
    return previa


def _es_la_base_activa(conn, ruta: Path) -> bool:
    activa = conn.execute("PRAGMA database_list").fetchone()[2]  # "" si está en memoria
    return bool(activa) and ruta.exists() and os.path.samefile(activa, ruta)


def _columnas(conn) -> dict[str, set[str]]:
    return {t: {fila[1] for fila in conn.execute(f"PRAGMA table_info({t})")} for t in TABLAS}


def _es_inventario_valido(conn) -> bool:
    """Archivo sano, con las mismas tablas y columnas, y sin relaciones rotas."""
    modelo = sqlite3.connect(":memory:")
    try:
        modelo.executescript(SCHEMA)
        esperadas = _columnas(modelo)
    finally:
        modelo.close()
    return (
        _columnas(conn) == esperadas
        and conn.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
        and conn.execute("PRAGMA foreign_key_check").fetchone() is None
    )
