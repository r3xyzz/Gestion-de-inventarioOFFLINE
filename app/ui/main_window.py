"""Ventana principal de la aplicación."""

import customtkinter as ctk

from app.services import InventarioService
from app.ui.products_view import ProductsView


class MainWindow(ctk.CTk):
    def __init__(self, service: InventarioService):
        super().__init__()
        self.title("Gestor de Inventario Offline")
        self.geometry("1150x650")
        self.minsize(950, 500)

        titulo = ctk.CTkLabel(
            self, text="📦 Gestor de Inventario", font=ctk.CTkFont(size=22, weight="bold")
        )
        titulo.pack(anchor="w", padx=20, pady=(16, 0))

        self.pestanas = ctk.CTkTabview(self)
        self.pestanas.pack(fill="both", expand=True, padx=16, pady=(4, 16))

        tab_productos = self.pestanas.add("Productos")
        tab_reportes = self.pestanas.add("Reportes")

        self.vista_productos = ProductsView(tab_productos, service)
        self.vista_productos.pack(fill="both", expand=True)

        # La pestaña de reportes la construimos en el siguiente paso
        ctk.CTkLabel(tab_reportes, text="Próximamente: reportes y exportar a CSV").pack(pady=40)
