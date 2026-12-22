"""Ventana principal de la aplicación."""

from datetime import date
from tkinter import filedialog, messagebox

import customtkinter as ctk

from app.services import InventarioError, InventarioService
from app.ui.products_view import ProductsView
from app.ui.profits_view import ProfitsView
from app.ui.reports_view import ReportsView


class MainWindow(ctk.CTk):
    def __init__(self, service: InventarioService):
        super().__init__()
        self.service = service
        self.title("Gestor de Inventario Offline")
        self.geometry("1150x680")
        self.minsize(1000, 560)

        cabecera = ctk.CTkFrame(self, fg_color="transparent")
        cabecera.pack(fill="x", padx=20, pady=(16, 0))
        ctk.CTkLabel(
            cabecera, text="📦 Gestor de Inventario", font=ctk.CTkFont(size=22, weight="bold")
        ).pack(side="left")
        ctk.CTkButton(cabecera, text="Restaurar", width=100, fg_color="gray", command=self.restaurar).pack(
            side="right"
        )
        ctk.CTkButton(cabecera, text="Respaldar", width=100, command=self.respaldar).pack(
            side="right", padx=(0, 8)
        )

        # command: al cambiar de pestaña, se recargan sus datos
        self.pestanas = ctk.CTkTabview(self, command=self._al_cambiar_pestana)
        self.pestanas.pack(fill="both", expand=True, padx=16, pady=(4, 16))

        tab_productos = self.pestanas.add("Productos")
        tab_reportes = self.pestanas.add("Reportes")
        tab_ganancias = self.pestanas.add("Ganancias")

        self.vista_productos = ProductsView(tab_productos, service)
        self.vista_productos.pack(fill="both", expand=True)

        self.vista_reportes = ReportsView(tab_reportes, service)
        self.vista_reportes.pack(fill="both", expand=True)

        self.vista_ganancias = ProfitsView(tab_ganancias, service)
        self.vista_ganancias.pack(fill="both", expand=True)

        self.vistas = {
            "Productos": self.vista_productos,
            "Reportes": self.vista_reportes,
            "Ganancias": self.vista_ganancias,
        }

    def _al_cambiar_pestana(self):
        self.vistas[self.pestanas.get()].recargar()

    # ------------------------------------------------------------------
    # Copias de seguridad
    # ------------------------------------------------------------------
    def respaldo_automatico(self):
        """Copia del día al abrir la app. Si falla se avisa, pero la app sigue."""
        try:
            self.service.respaldo_automatico()
        except InventarioError as e:
            messagebox.showwarning("No se pudo hacer la copia automática", str(e))

    def respaldar(self):
        ruta = filedialog.asksaveasfilename(
            title="Guardar copia de seguridad",
            defaultextension=".db",
            initialfile=f"respaldo_inventario_{date.today():%Y-%m-%d}.db",
            filetypes=[("Copia de seguridad", "*.db")],
        )
        if not ruta:  # el usuario canceló
            return
        try:
            self.service.respaldar(ruta)
        except InventarioError as e:
            messagebox.showerror("Error al respaldar", str(e))
            return
        messagebox.showinfo("Copia lista", f"Se guardó la copia de seguridad en:\n{ruta}")

    def restaurar(self):
        carpeta = self.service.carpeta_respaldos
        ruta = filedialog.askopenfilename(
            title="Elegir copia de seguridad",
            initialdir=carpeta if carpeta.is_dir() else None,
            filetypes=[("Copia de seguridad", "*.db")],
        )
        if not ruta:  # el usuario canceló
            return
        confirmar = messagebox.askyesno(
            "Restaurar copia de seguridad",
            "Todos los datos actuales se reemplazarán por los de la copia.\n\n"
            "Antes se guardará una copia de los datos actuales. ¿Continuar?",
            icon="warning",
        )
        if not confirmar:
            return
        try:
            previa = self.service.restaurar(ruta)
        except InventarioError as e:
            messagebox.showerror("Error al restaurar", str(e))
            return
        self._al_cambiar_pestana()  # recarga la pestaña visible
        messagebox.showinfo("Datos restaurados", f"Los datos anteriores quedaron guardados en:\n{previa}")
