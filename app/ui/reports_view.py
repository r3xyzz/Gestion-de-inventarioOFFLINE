"""Pestaña de reportes: resumen, stock bajo, historial y exportar a CSV."""

from datetime import date, datetime
from tkinter import filedialog, messagebox

import customtkinter as ctk

from app.services import SIN_FILTRO, FiltroMovimientos, InventarioError, InventarioService
from app.ui.tabla import colorear_movimientos, crear_tabla, formatear_precio, texto_tipo

LIMITE_HISTORIAL = 200
TIPOS = {"Todos": None, "Entradas": "entrada", "Salidas": "salida"}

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


def a_fecha(texto: str) -> date | None:
    """Acepta 2026-01-31, 31-01-2026 y 31/01/2026. Vacío = None."""
    texto = texto.strip()
    if not texto:
        return None
    for formato in ("%Y-%m-%d", "%d-%m-%Y", "%d/%m/%Y"):
        try:
            return datetime.strptime(texto, formato).date()
        except ValueError:
            continue
    raise InventarioError(f"La fecha '{texto}' no es válida. Ejemplo: 2026-01-31.")


class ReportsView(ctk.CTkFrame):
    def __init__(self, master, service: InventarioService):
        super().__init__(master, fg_color="transparent")
        self.service = service
        self.filtro = SIN_FILTRO

        self._crear_tarjetas()
        self._crear_botones_exportar()  # antes que las tablas, para que no los tapen si falta espacio
        self._crear_tablas()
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
        zona.grid_rowconfigure(2, weight=1)

        titulo = ctk.CTkFont(size=15, weight="bold")
        ctk.CTkLabel(zona, text="⚠ Productos con stock bajo", font=titulo).grid(
            row=0, column=0, sticky="w", pady=(0, 6)
        )
        ctk.CTkLabel(zona, text=f"Últimos movimientos (máx. {LIMITE_HISTORIAL})", font=titulo).grid(
            row=0, column=1, sticky="w", padx=(12, 0), pady=(0, 6)
        )

        contenedor, self.tabla_bajo = crear_tabla(
            zona, COLUMNAS_STOCK_BAJO, columna_flexible="nombre", numericas=["stock", "minimo", "faltan"]
        )
        contenedor.grid(row=1, column=0, rowspan=2, sticky="nsew")

        self._crear_filtros(zona).grid(row=1, column=1, sticky="ew", padx=(12, 0), pady=(0, 6))

        contenedor, self.tabla_historial = crear_tabla(
            zona, COLUMNAS_HISTORIAL, columna_flexible="producto", numericas=["cantidad"]
        )
        contenedor.grid(row=2, column=1, sticky="nsew", padx=(12, 0))
        colorear_movimientos(self.tabla_historial)

    def _crear_filtros(self, master) -> ctk.CTkFrame:
        barra = ctk.CTkFrame(master, fg_color="transparent")
        self.menu_tipo = ctk.CTkOptionMenu(
            barra, width=105, values=list(TIPOS), command=lambda _v: self.filtrar()
        )
        self.menu_tipo.pack(side="left")
        self.entrada_desde = ctk.CTkEntry(barra, width=145, placeholder_text="Desde AAAA-MM-DD")
        self.entrada_hasta = ctk.CTkEntry(barra, width=145, placeholder_text="Hasta AAAA-MM-DD")
        for entrada in (self.entrada_desde, self.entrada_hasta):
            entrada.pack(side="left", padx=(6, 0))
            entrada.bind("<Return>", lambda _e: self.filtrar())
        ctk.CTkButton(barra, text="Filtrar", width=60, command=self.filtrar).pack(side="left", padx=(6, 0))
        ctk.CTkButton(
            barra, text="Limpiar", width=60, fg_color="gray", command=self.limpiar_filtros
        ).pack(side="left", padx=(6, 0))
        return barra

    def _crear_botones_exportar(self):
        barra = ctk.CTkFrame(self, fg_color="transparent")
        barra.pack(side="bottom", fill="x", pady=(12, 0))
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
        self.tabla_bajo.reordenar()
        self._recargar_historial()

    def _recargar_historial(self):
        self.tabla_historial.delete(*self.tabla_historial.get_children())
        for m, p in self.service.historial_detallado(LIMITE_HISTORIAL, self.filtro):
            self.tabla_historial.insert(
                "", "end",
                values=(m.fecha_corta, p.nombre, texto_tipo(m), m.cantidad, m.nota or ""),
                tags=(m.tipo,),
            )
        self.tabla_historial.reordenar()

    def filtrar(self):
        try:
            self.filtro = FiltroMovimientos(
                tipo=TIPOS[self.menu_tipo.get()],
                desde=a_fecha(self.entrada_desde.get()),
                hasta=a_fecha(self.entrada_hasta.get()),
            )
        except InventarioError as e:
            messagebox.showerror("Revisa las fechas", str(e))
            return
        self._recargar_historial()

    def limpiar_filtros(self):
        self.menu_tipo.set("Todos")
        self.entrada_desde.delete(0, "end")
        self.entrada_hasta.delete(0, "end")
        self.filtrar()

    # ------------------------------------------------------------------
    # Exportar
    # ------------------------------------------------------------------
    def exportar_inventario(self):
        self._exportar("inventario", self.service.exportar_inventario_csv)

    def exportar_movimientos(self):
        """Exporta los movimientos del filtro aplicado (todos, no solo los visibles)."""
        filtro = self.filtro
        self._exportar(
            "movimientos" if filtro == SIN_FILTRO else "movimientos_filtrados",
            lambda ruta: self.service.exportar_movimientos_csv(ruta, filtro),
        )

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
