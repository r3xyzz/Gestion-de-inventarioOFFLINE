"""Fila de tarjetas con cifras grandes, para las pantallas de resumen."""

import customtkinter as ctk

from app.ui.tema import TEXTO_TENUE


def crear_tarjetas(master, tarjetas) -> tuple[ctk.CTkFrame, dict[str, ctk.CTkLabel]]:
    """tarjetas: lista de (clave, título).
    Devuelve (fila, etiquetas): las etiquetas se actualizan por su clave."""
    fila = ctk.CTkFrame(master, fg_color="transparent")
    valores = {}
    for columna, (clave, titulo) in enumerate(tarjetas):
        fila.grid_columnconfigure(columna, weight=1, uniform="tarjetas")
        tarjeta = ctk.CTkFrame(fila, border_width=1)
        tarjeta.grid(row=0, column=columna, sticky="ew", padx=(0 if columna == 0 else 12, 0))
        ctk.CTkLabel(tarjeta, text=titulo, text_color=TEXTO_TENUE).pack(anchor="w", padx=16, pady=(12, 0))
        valor = ctk.CTkLabel(tarjeta, text="—", font=ctk.CTkFont(size=24, weight="bold"))
        valor.pack(anchor="w", padx=16, pady=(0, 12))
        valores[clave] = valor
    return fila, valores
