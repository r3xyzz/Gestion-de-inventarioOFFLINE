"""Pestaña de reportes: resumen, stock bajo, historial y exportar a CSV."""

from datetime import date
from tkinter import filedialog, messagebox

import customtkinter as ctk

from app.services import InventarioError, InventarioService
from app.ui.tabla import crear_tabla, formatear_precio

LIMITE_HISTORIAL = 200

COLUMNAS_STOCK_BAJO = [
    ("sku", "SKU", 85, "w"),
    ("nombre", "Producto", 135, "w"),
    ("stock", "Stock", 60, "center"),
    ("minimo", "Mínimo", 72, "center"),
    ("faltan", "Faltan", 60, "center"),
]

COLUMNAS_HISTORIAL = [
    ("fecha", "Fecha", 135, "w"),
    ("producto", "Producto", 170, "w"),
    ("tipo", "Tipo", 95, "center"),
    ("cantidad", "Cantidad", 88, "center"),
    ("nota", "Nota", 130, "w"),
]


class ReportsView(ctk.CTkFrame):
    def __init__(self, master, service: InventarioService):
        super().__init__(master, fg_color="transparent")
        self.service = service

        self._crear_tarjetas()
        self._crear_tablas()
        self._crear_botones_exportar()
        self.recargar()

    # ------------------------------------------------------------------
    # Construcción de la interfaz
    # ------------------------------------------------------------------
    def _crear_tarjetas(self):
        """Cuatro tarjetas con las cifras principales del inventario."""
        fila = ctk.CTkFrame(self, fg_color="transparent")
        fila.pack(fill="x", pady=(0, 12))

        self.valores = {}
        tarjetas = [
            ("productos", "Productos"),
            ("unidades", "Unidades en stock"),
            ("valor", "Valor del inventario"),
            ("bajo", "Con stock bajo"),
        ]
        for columna, (clave, titulo) in enumerate(tarjetas):
            fila.grid_columnconfigure(columna, weight=1, uniform="tarjetas")
            tarjeta = ctk.CTkFrame(fila, corner_radius=10)
            tarjeta.grid(row=0, column=columna, sticky="ew", padx=(0 if columna == 0 else 10, 0))
            ctk.CTkLabel(tarjeta, text=titulo, text_color="gray").pack(anchor="w", padx=16, pady=(12, 0))
            valor = ctk.CTkLabel(tarjeta, text="—", font=ctk.CTkFont(size=24, weight="bold"))
            valor.pack(anchor="w", padx=16, pady=(0, 12))
            self.valores[clave] = valor

    def _crear_tablas(self):
        """Stock bajo a la izquierda, historial a la derecha."""
        zona = ctk.CTkFrame(self, fg_color="transparent")
        zona.pack(fill="both", expand=True)
        zona.grid_columnconfigure(0, weight=2, uniform="tablas")
        zona.grid_columnconfigure(1, weight=3, uniform="tablas")
        zona.grid_rowconfigure(1, weight=1)

        titulo = ctk.CTkFont(size=15, weight="bold")
        ctk.CTkLabel(zona, text="⚠ Productos con stock bajo", font=titulo).grid(
            row=0, column=0, sticky="w", pady=(0, 6)
        )
        ctk.CTkLabel(zona, text=f"Últimos movimientos (máx. {LIMITE_HISTORIAL})", font=titulo).grid(
            row=0, column=1, sticky="w", padx=(12, 0), pady=(0, 6)
        )

        contenedor, self.tabla_bajo = crear_tabla(zona, COLUMNAS_STOCK_BAJO, columna_flexible="nombre")
        contenedor.grid(row=1, column=0, sticky="nsew")

        contenedor, self.tabla_historial = crear_tabla(zona, COLUMNAS_HISTORIAL, columna_flexible="producto")
        contenedor.grid(row=1, column=1, sticky="nsew", padx=(12, 0))
        self.tabla_historial.tag_configure("entrada", foreground="#4caf50")
        self.tabla_historial.tag_configure("salida", foreground="#ffa726")

    def _crear_botones_exportar(self):
        barra = ctk.CTkFrame(self, fg_color="transparent")
        barra.pack(fill="x", pady=(12, 0))
        ctk.CTkButton(
            barra, text="⬇ Exportar movimientos (CSV)", command=self.exportar_movimientos
        ).pack(side="right")
        ctk.CTkButton(
            barra, text="⬇ Exportar inventario (CSV)", command=self.exportar_inventario
        ).pack(side="right", padx=(0, 8))

    # ------------------------------------------------------------------
    # Datos
    # ------------------------------------------------------------------
    def recargar(self):
        resumen = self.service.resumen()
        self.valores["productos"].configure(text=str(resumen.total_productos))
        self.valores["unidades"].configure(text=str(resumen.total_unidades))
        self.valores["valor"].configure(text=formatear_precio(resumen.valor_total))
        self.valores["bajo"].configure(text=str(resumen.productos_stock_bajo))

        self.tabla_bajo.delete(*self.tabla_bajo.get_children())
        for p in self.service.productos_stock_bajo():
            faltan = p.stock_minimo - p.stock
            self.tabla_bajo.insert(
                "", "end",
                values=(p.sku, p.nombre, p.stock, p.stock_minimo, faltan if faltan > 0 else "—"),
                tags=("alerta",),
            )

        self.tabla_historial.delete(*self.tabla_historial.get_children())
        for m, p in self.service.historial_detallado(limite=LIMITE_HISTORIAL):
            tipo = "▲ Entrada" if m.tipo == "entrada" else "▼ Salida"
            self.tabla_historial.insert(
                "", "end",
                values=(m.fecha[:16], p.nombre, tipo, m.cantidad, m.nota or ""),  # fecha sin segundos
                tags=(m.tipo,),
            )

    # ------------------------------------------------------------------
    # Exportar
    # ------------------------------------------------------------------
    def exportar_inventario(self):
        self._exportar("inventario", self.service.exportar_inventario_csv)

    def exportar_movimientos(self):
        self._exportar("movimientos", self.service.exportar_movimientos_csv)

    def _exportar(self, nombre: str, funcion_exportar):
        ruta = filedialog.asksaveasfilename(
            title=f"Exportar {nombre}",
            defaultextension=".csv",
            initialfile=f"{nombre}_{date.today():%Y-%m-%d}.csv",
            filetypes=[("Archivo CSV", "*.csv")],
        )
        if not ruta:  # el usuario canceló
            return
        try:
            filas = funcion_exportar(ruta)
        except InventarioError as e:
            messagebox.showerror("Error al exportar", str(e))
            return
        messagebox.showinfo("Exportación lista", f"Se guardaron {filas} filas en:\n{ruta}")
