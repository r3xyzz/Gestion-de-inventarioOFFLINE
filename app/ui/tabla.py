"""Tabla reutilizable con el estilo oscuro de la app.

CustomTkinter no tiene un widget de tabla, así que usamos ttk.Treeview
de Tkinter y lo pintamos para que combine con el resto de la interfaz.
"""

import unicodedata
from tkinter import font as tkfont
from tkinter import ttk

import customtkinter as ctk

from app.models import Movimiento

ESTILO = "Inventario.Treeview"


def formatear_precio(valor: float) -> str:
    """4990 -> $4.990 | 1234.5 -> $1.234,50"""
    if float(valor).is_integer():
        texto = f"{valor:,.0f}"
    else:
        texto = f"{valor:,.2f}"
    return "$" + texto.translate(str.maketrans(",.", ".,"))


def formatear_porcentaje(valor: float) -> str:
    """35.25 -> 35,2%"""
    return f"{valor:.1f}%".replace(".", ",")


def color_alerta() -> str:
    """Rojo para filas con problemas, legible en modo claro y oscuro."""
    return "#ff6b6b" if ctk.get_appearance_mode() == "Dark" else "#c62828"


def aplicar_estilo(widget) -> None:
    oscuro = ctk.get_appearance_mode() == "Dark"
    fondo = "#2b2b2b" if oscuro else "#ffffff"
    texto = "#e5e5e5" if oscuro else "#1a1a1a"
    cabecera = "#333333" if oscuro else "#e8e8e8"

    fuente = tkfont.Font(family="Segoe UI", size=11)
    style = ttk.Style(widget)
    style.theme_use("clam")
    style.configure(
        ESTILO,
        background=fondo,
        fieldbackground=fondo,
        foreground=texto,
        font=fuente,
        rowheight=fuente.metrics("linespace") + 12,
        borderwidth=0,
    )
    style.configure(
        f"{ESTILO}.Heading",
        background=cabecera,
        foreground=texto,
        font=("Segoe UI", 11, "bold"),
        relief="flat",
        padding=6,
    )
    style.map(f"{ESTILO}.Heading", background=[("active", cabecera)])
    # Quitar el borde claro que el tema "clam" dibuja alrededor de la tabla
    style.layout(ESTILO, [("Treeview.treearea", {"sticky": "nswe"})])
    style.map(
        ESTILO,
        background=[("selected", "#1f6aa5")],
        foreground=[("selected", "#ffffff")],
    )


def _clave_texto(texto: str) -> str:
    """Para ordenar sin distinguir mayúsculas ni acentos: 'Árbol' -> 'arbol'"""
    descompuesto = unicodedata.normalize("NFD", texto.casefold())
    return "".join(c for c in descompuesto if not unicodedata.combining(c))


def _clave_numero(texto: str) -> float:
    """'$1.234,50' -> 1234.5 | '35,2%' -> 35.2 | '—' (sin valor) -> 0"""
    try:
        return float(texto.replace("$", "").replace("%", "").replace(".", "").replace(",", "."))
    except ValueError:
        return 0.0


class Tabla(ttk.Treeview):
    """Treeview que se ordena al hacer clic en los encabezados."""

    def __init__(self, master, columnas, numericas=(), **kwargs):
        super().__init__(master, columns=[c[0] for c in columnas], show="headings", **kwargs)
        self.titulos = {c[0]: c[1] for c in columnas}
        self.numericas = set(numericas)
        self.orden: tuple[str, bool] | None = None  # (columna, descendente)
        for clave in self.titulos:
            self.heading(clave, command=lambda c=clave: self.ordenar_por(c))

    def ordenar_por(self, columna: str) -> None:
        """Primer clic: ascendente. Clic en la misma columna: invierte el orden."""
        descendente = self.orden == (columna, False)
        self.orden = (columna, descendente)
        for clave, titulo in self.titulos.items():
            flecha = (" ▼" if descendente else " ▲") if clave == columna else ""
            self.heading(clave, text=titulo + flecha)
        self.reordenar()

    def reordenar(self) -> None:
        """Aplica el orden elegido. Hay que llamarla después de volver a llenar la tabla."""
        if self.orden is None:
            return
        columna, descendente = self.orden
        clave = _clave_numero if columna in self.numericas else _clave_texto
        filas = sorted(
            self.get_children(), key=lambda iid: clave(str(self.set(iid, columna))), reverse=descendente
        )
        for posicion, iid in enumerate(filas):
            self.move(iid, "", posicion)


def texto_tipo(movimiento: Movimiento) -> str:
    return "▲ Entrada" if movimiento.tipo == "entrada" else "▼ Salida"


def colorear_movimientos(tabla: Tabla) -> None:
    """Verde para entradas y naranja para salidas (la fila lleva el tipo como tag)."""
    tabla.tag_configure("entrada", foreground="#4caf50")
    tabla.tag_configure("salida", foreground="#ffa726")


def crear_tabla(master, columnas, columna_flexible: str, numericas=()) -> tuple[ctk.CTkFrame, Tabla]:
    """Crea una tabla con barra de desplazamiento.

    columnas: lista de (clave, título, ancho, alineación)
    columna_flexible: la columna que se estira cuando la ventana crece.
    numericas: claves de las columnas que se ordenan como número y no como texto.
    Devuelve (contenedor, tabla): el contenedor es lo que se ubica con pack/grid.
    """
    aplicar_estilo(master)
    contenedor = ctk.CTkFrame(master)

    tabla = Tabla(contenedor, columnas, numericas, style=ESTILO, selectmode="browse")
    for clave, titulo, ancho, alineacion in columnas:
        tabla.heading(clave, text=titulo, anchor=alineacion)
        tabla.column(clave, width=ancho, minwidth=50, anchor=alineacion, stretch=clave == columna_flexible)

    scroll = ctk.CTkScrollbar(contenedor, command=tabla.yview)
    tabla.configure(yscrollcommand=scroll.set)
    tabla.pack(side="left", fill="both", expand=True, padx=(6, 0), pady=6)
    scroll.pack(side="right", fill="y", pady=6)

    tabla.tag_configure("alerta", foreground=color_alerta())
    return contenedor, tabla
