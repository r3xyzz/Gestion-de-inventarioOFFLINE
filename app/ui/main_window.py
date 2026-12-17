"""Ventana principal de la aplicación."""

import customtkinter as ctk

from app.services import InventarioService
from app.ui.products_view import ProductsView
from app.ui.reports_view import ReportsView


class MainWindow(ctk.CTk):
    def __init__(self, service: InventarioService):
        super().__init__()
        self.title("Gestor de Inventario Offline")
        self.geometry("1150x680")
        self.minsize(1000, 560)

        titulo = ctk.CTkLabel(
            self, text="📦 Gestor de Inventario", font=ctk.CTkFont(size=22, weight="bold")
        )
        titulo.pack(anchor="w", padx=20, pady=(16, 0))

        # command: al cambiar de pestaña, se recargan sus datos
        self.pestanas = ctk.CTkTabview(self, command=self._al_cambiar_pestana)
        self.pestanas.pack(fill="both", expand=True, padx=16, pady=(4, 16))

        tab_productos = self.pestanas.add("Productos")
        tab_reportes = self.pestanas.add("Reportes")

        self.vista_productos = ProductsView(tab_productos, service)
        self.vista_productos.pack(fill="both", expand=True)

        self.vista_reportes = ReportsView(tab_reportes, service)
        self.vista_reportes.pack(fill="both", expand=True)

    def _al_cambiar_pestana(self):
        if self.pestanas.get() == "Reportes":
            self.vista_reportes.recargar()
        else:
            self.vista_productos.recargar()
