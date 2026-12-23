"""Pantalla de ganancias: ventas, costos y margen por período."""

from datetime import date
from tkinter import messagebox

import customtkinter as ctk

from app.services import InventarioError, InventarioService
from app.ui.reports_view import a_fecha, vaciar
from app.ui.tabla import crear_tabla, formatear_porcentaje, formatear_precio
from app.ui.tarjetas import crear_tarjetas
from app.ui.tema import NARANJA, SECUNDARIO, encabezado

PERIODOS = ["Hoy", "Este mes", "Este año", "Todo"]
PERSONALIZADO = "Personalizado"

COLUMNAS = [
    ("sku", "SKU", 100, "w"),
    ("nombre", "Producto", 170, "w"),
    ("unidades", "Unidades", 105, "center"),
    ("ventas", "Ventas", 110, "e"),
    ("costo", "Costo", 110, "e"),
    ("ganancia", "Ganancia", 110, "e"),
    ("margen", "Margen", 90, "e"),
]


def inicio_periodo(periodo: str, hoy: date) -> date | None:
    """Primer día del período. None = desde siempre."""
    return {
        "Hoy": hoy,
        "Este mes": hoy.replace(day=1),
        "Este año": hoy.replace(month=1, day=1),
    }.get(periodo)


class ProfitsView(ctk.CTkFrame):
    def __init__(self, master, service: InventarioService):
        super().__init__(master, fg_color="transparent")
        self.service = service
        self.desde: date | None = None
        self.hasta: date | None = None

        barra, _ = encabezado(self, "Ganancias", "Ventas, costos y margen del período")
        barra.pack(fill="x", pady=(0, 16))
        self._crear_filtros()
        fila, self.valores = crear_tarjetas(
            self,
            [
                ("ventas", "Ventas"),
                ("costo", "Costo de lo vendido"),
                ("ganancia", "Ganancia"),
                ("margen", "Margen"),
            ],
        )
        fila.pack(fill="x", pady=(0, 12))
        self.aviso = ctk.CTkLabel(self, text="", anchor="w", text_color=NARANJA)
        self.aviso.pack(side="bottom", fill="x", pady=(8, 0))
        contenedor, self.tabla = crear_tabla(
            self,
            COLUMNAS,
            columna_flexible="nombre",
            numericas=["unidades", "ventas", "costo", "ganancia", "margen"],
        )
        contenedor.pack(fill="both", expand=True)

        self.menu_periodo.set("Este mes")
        self.elegir_periodo("Este mes")

    def _crear_filtros(self):
        barra = ctk.CTkFrame(self, fg_color="transparent")
        barra.pack(fill="x", pady=(0, 12))
        self.menu_periodo = ctk.CTkOptionMenu(
            barra, width=140, height=36, values=PERIODOS, command=self.elegir_periodo
        )
        self.menu_periodo.pack(side="left")
        self.entrada_desde = ctk.CTkEntry(barra, width=145, height=36, placeholder_text="Desde AAAA-MM-DD")
        self.entrada_hasta = ctk.CTkEntry(barra, width=145, height=36, placeholder_text="Hasta AAAA-MM-DD")
        for entrada in (self.entrada_desde, self.entrada_hasta):
            entrada.pack(side="left", padx=(8, 0))
            entrada.bind("<Return>", lambda _e: self.filtrar())
        ctk.CTkButton(barra, text="Ver período", width=100, height=36, command=self.filtrar, **SECUNDARIO).pack(
            side="left", padx=(8, 0)
        )

    # ------------------------------------------------------------------
    # Período
    # ------------------------------------------------------------------
    def elegir_periodo(self, periodo: str):
        self.desde, self.hasta = inicio_periodo(periodo, date.today()), None
        vaciar(self.entrada_desde)
        vaciar(self.entrada_hasta)
        if self.desde:
            self.entrada_desde.insert(0, self.desde.isoformat())
        self.recargar()

    def filtrar(self):
        """Usa las fechas escritas a mano."""
        try:
            desde = a_fecha(self.entrada_desde.get())
            hasta = a_fecha(self.entrada_hasta.get())
            self.service.ganancias(desde, hasta)  # valida antes de cambiar lo que se muestra
        except InventarioError as e:
            messagebox.showerror("Revisa las fechas", str(e))
            return
        self.desde, self.hasta = desde, hasta
        self.menu_periodo.set(PERSONALIZADO)
        self.recargar()

    # ------------------------------------------------------------------
    # Datos
    # ------------------------------------------------------------------
    def recargar(self):
        total, detalle = self.service.ganancias(self.desde, self.hasta)
        for clave, texto in self._textos(total).items():
            self.valores[clave].configure(text=texto)

        self.tabla.delete(*self.tabla.get_children())
        for g in detalle:
            t = self._textos(g)
            self.tabla.insert(
                "", "end",
                values=(g.sku, g.nombre, g.unidades, t["ventas"], t["costo"], t["ganancia"], t["margen"]),
                tags=("alerta",) if g.ganancia is not None and g.ganancia < 0 else (),
            )
        self.tabla.reordenar()

        aviso = ""
        if total.unidades_sin_costo:
            aviso = (
                f"Unidades vendidas sin costo registrado: {total.unidades_sin_costo}. "
                "Suman en Ventas, pero no en Ganancia ni en Margen."
            )
        self.aviso.configure(text=aviso)

    @staticmethod
    def _textos(g) -> dict[str, str]:
        return {
            "ventas": formatear_precio(g.ventas),
            "costo": "—" if g.ganancia is None else formatear_precio(g.costo),
            "ganancia": "—" if g.ganancia is None else formatear_precio(g.ganancia),
            "margen": "—" if g.margen is None else formatear_porcentaje(g.margen),
        }
