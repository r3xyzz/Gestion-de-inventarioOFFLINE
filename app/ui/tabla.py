"""Tabla reutilizable con el estilo oscuro de la app.

CustomTkinter no tiene un widget de tabla, así que usamos ttk.Treeview
de Tkinter y lo pintamos para que combine con el resto de la interfaz.
"""

from tkinter import font as tkfont
from tkinter import ttk

import customtkinter as ctk

ESTILO = "Inventario.Treeview"


def formatear_precio(valor: float) -> str:
    """4990 -> $4.990 | 1234.5 -> $1.234,50"""
    if float(valor).is_integer():
        texto = f"{valor:,.0f}"
    else:
        texto = f"{valor:,.2f}"
    return "$" + texto.translate(str.maketrans(",.", ".,"))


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


def crear_tabla(master, columnas, columna_flexible: str) -> tuple[ctk.CTkFrame, ttk.Treeview]:
    """Crea una tabla con barra de desplazamiento.

    columnas: lista de (clave, título, ancho, alineación)
    columna_flexible: la columna que se estira cuando la ventana crece.
    Devuelve (contenedor, tabla): el contenedor es lo que se ubica con pack/grid.
    """
    aplicar_estilo(master)
    contenedor = ctk.CTkFrame(master)

    tabla = ttk.Treeview(
        contenedor,
        columns=[c[0] for c in columnas],
        show="headings",
        style=ESTILO,
        selectmode="browse",
    )
    for clave, titulo, ancho, alineacion in columnas:
        tabla.heading(clave, text=titulo, anchor=alineacion)
        tabla.column(clave, width=ancho, minwidth=50, anchor=alineacion, stretch=clave == columna_flexible)

    scroll = ctk.CTkScrollbar(contenedor, command=tabla.yview)
    tabla.configure(yscrollcommand=scroll.set)
    tabla.pack(side="left", fill="both", expand=True, padx=(6, 0), pady=6)
    scroll.pack(side="right", fill="y", pady=6)

    tabla.tag_configure("alerta", foreground=color_alerta())
    return contenedor, tabla
