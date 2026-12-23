"""Colores, fuente y estilos de la interfaz. Para cambiar el aspecto, se edita aquí."""

from typing import Any

import customtkinter as ctk

FONDO = "#0f1218"
LATERAL = "#151922"
TARJETA = "#191e28"
ELEVADO = "#242b38"  # botones secundarios y campos
ELEVADO_HOVER = "#303949"
BORDE = "#2a3241"
TEXTO = "#e8ebf1"
TEXTO_TENUE = "#97a1b3"
TEXTO_INACTIVO = "#5f6a7d"
ACENTO = "#2563eb"
ACENTO_HOVER = "#1d4ed8"
SELECCION = "#1e3a6e"
VERDE = "#4ade80"
NARANJA = "#fbbf24"
ROJO = "#f87171"

FUENTE = "Segoe UI"

# Estilos para CTkButton(**ESTILO). Sin estilo, el botón es el principal (azul).
SECUNDARIO: dict[str, Any] = {"fg_color": ELEVADO, "hover_color": ELEVADO_HOVER, "text_color": TEXTO}
ENTRADA: dict[str, Any] = {"fg_color": "#15803d", "hover_color": "#166534"}
SALIDA: dict[str, Any] = {"fg_color": "#b45309", "hover_color": "#92400e"}
PELIGRO: dict[str, Any] = {"fg_color": "#3b1d24", "hover_color": "#5b2430", "text_color": ROJO}


def aplicar() -> None:
    """Configura CustomTkinter. Hay que llamarla antes de crear la ventana."""
    ctk.set_appearance_mode("dark")
    ctk.set_default_color_theme("blue")  # base: aquí solo se cambia lo necesario
    cambios = {
        "CTk": {"fg_color": FONDO},
        "CTkToplevel": {"fg_color": FONDO},
        "CTkFrame": {"corner_radius": 12, "fg_color": TARJETA, "top_fg_color": TARJETA, "border_color": BORDE},
        "CTkButton": {
            "corner_radius": 8,
            "fg_color": ACENTO,
            "hover_color": ACENTO_HOVER,
            "text_color": "#ffffff",
            "text_color_disabled": TEXTO_INACTIVO,
        },
        "CTkLabel": {"text_color": TEXTO},
        "CTkEntry": {
            "corner_radius": 8,
            "border_width": 1,
            "fg_color": TARJETA,
            "border_color": BORDE,
            "text_color": TEXTO,
            "placeholder_text_color": TEXTO_TENUE,
        },
        "CTkOptionMenu": {
            "corner_radius": 8,
            "fg_color": ELEVADO,
            "button_color": ELEVADO,
            "button_hover_color": ELEVADO_HOVER,
            "text_color": TEXTO,
        },
        "DropdownMenu": {"fg_color": ELEVADO, "hover_color": ACENTO, "text_color": TEXTO},
        "CTkScrollbar": {"button_color": ELEVADO_HOVER, "button_hover_color": TEXTO_INACTIVO},
        "CTkFont": {"family": FUENTE, "size": 13},
    }
    for widget, valores in cambios.items():
        ctk.ThemeManager.theme[widget].update(valores)


def encabezado(master, titulo: str, subtitulo: str = "") -> tuple[ctk.CTkFrame, ctk.CTkLabel]:
    """Título grande de una pantalla. Devuelve (barra, etiqueta del subtítulo);
    en la barra se pueden poner botones con pack(side="right")."""
    barra = ctk.CTkFrame(master, fg_color="transparent")
    textos = ctk.CTkFrame(barra, fg_color="transparent")
    textos.pack(side="left")
    ctk.CTkLabel(textos, text=titulo, font=ctk.CTkFont(size=24, weight="bold")).pack(anchor="w")
    etiqueta = ctk.CTkLabel(textos, text=subtitulo, text_color=TEXTO_TENUE)
    etiqueta.pack(anchor="w")
    return barra, etiqueta
