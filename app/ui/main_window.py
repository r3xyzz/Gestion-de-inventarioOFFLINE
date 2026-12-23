"""Ventana principal de la aplicación."""

from datetime import date
from tkinter import filedialog, messagebox

import customtkinter as ctk

from app.services import InventarioError, InventarioService
from app.ui import tema
from app.ui.products_view import ProductsView
from app.ui.profits_view import ProfitsView
from app.ui.reports_view import ReportsView


class MainWindow(ctk.CTk):
    def __init__(self, service: InventarioService):
        tema.aplicar()
        super().__init__()
        self.service = service
        self.title("Gestor de Inventario Offline")
        self.geometry("1240x740")
        self.minsize(1080, 620)
        self.grid_columnconfigure(1, weight=1)
        self.grid_rowconfigure(0, weight=1)

        contenido = ctk.CTkFrame(self, fg_color="transparent")
        contenido.grid(row=0, column=1, sticky="nsew", padx=24, pady=20)
        self.vista_productos = ProductsView(contenido, service)
        self.vista_reportes = ReportsView(contenido, service)
        self.vista_ganancias = ProfitsView(contenido, service)
        self.vistas = {
            "Productos": self.vista_productos,
            "Reportes": self.vista_reportes,
            "Ganancias": self.vista_ganancias,
        }
        self._crear_menu_lateral()
        self.mostrar("Productos")

    def _crear_menu_lateral(self):
        menu = ctk.CTkFrame(self, width=200, corner_radius=0, fg_color=tema.LATERAL)
        menu.grid(row=0, column=0, sticky="ns")
        menu.pack_propagate(False)  # mantiene el ancho aunque los botones sean más angostos

        ctk.CTkLabel(menu, text="Inventario", font=ctk.CTkFont(size=20, weight="bold")).pack(
            anchor="w", padx=20, pady=(22, 20)
        )
        self.botones_menu = {}
        for nombre in self.vistas:
            boton = self._boton_menu(menu, nombre, lambda n=nombre: self.mostrar(n))
            boton.pack(fill="x", padx=12, pady=2)
            self.botones_menu[nombre] = boton

        # Se agregan de abajo hacia arriba
        self._boton_menu(menu, "Restaurar copia", self.restaurar).pack(
            side="bottom", fill="x", padx=12, pady=(2, 16)
        )
        self._boton_menu(menu, "Respaldar datos", self.respaldar).pack(
            side="bottom", fill="x", padx=12, pady=2
        )
        ctk.CTkLabel(
            menu, text="Copias de seguridad", text_color=tema.TEXTO_TENUE, font=ctk.CTkFont(size=12)
        ).pack(side="bottom", anchor="w", padx=20, pady=(0, 4))

    @staticmethod
    def _boton_menu(master, texto: str, comando) -> ctk.CTkButton:
        return ctk.CTkButton(
            master,
            text=texto,
            command=comando,
            anchor="w",
            height=38,
            fg_color="transparent",
            hover_color=tema.ELEVADO,
            text_color=tema.TEXTO,
            font=ctk.CTkFont(size=14),
        )

    def mostrar(self, nombre: str):
        """Cambia de pantalla y vuelve a leer sus datos."""
        self.actual = nombre
        for otro, vista in self.vistas.items():
            activo = otro == nombre
            self.botones_menu[otro].configure(
                fg_color=tema.ACENTO if activo else "transparent",
                hover_color=tema.ACENTO_HOVER if activo else tema.ELEVADO,
            )
            if not activo:
                vista.pack_forget()
        self.vistas[nombre].pack(fill="both", expand=True)
        self.vistas[nombre].recargar()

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
        self.mostrar(self.actual)  # recarga la pantalla visible
        messagebox.showinfo("Datos restaurados", f"Los datos anteriores quedaron guardados en:\n{previa}")
