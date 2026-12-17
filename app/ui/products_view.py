"""Pestaña de productos: búsqueda, tabla y botones de acción."""

from tkinter import font as tkfont
from tkinter import messagebox, ttk

import customtkinter as ctk

from app.services import InventarioError, InventarioService
from app.ui.dialogs import MovimientoDialog, ProductoDialog

TODAS = "Todas las categorías"

# (clave, título, ancho, alineación)
COLUMNAS = [
    ("sku", "SKU", 110, "w"),
    ("nombre", "Nombre", 260, "w"),
    ("categoria", "Categoría", 150, "w"),
    ("precio", "Precio", 110, "e"),
    ("stock", "Stock", 80, "center"),
    ("minimo", "Mínimo", 80, "center"),
    ("estado", "Estado", 120, "center"),
]


def formatear_precio(valor: float) -> str:
    """4990 -> $4.990 | 1234.5 -> $1.234,50"""
    if float(valor).is_integer():
        texto = f"{valor:,.0f}"
    else:
        texto = f"{valor:,.2f}"
    return "$" + texto.translate(str.maketrans(",.", ".,"))


class ProductsView(ctk.CTkFrame):
    def __init__(self, master, service: InventarioService):
        super().__init__(master, fg_color="transparent")
        self.service = service
        self.categorias: dict[str, int] = {}

        self._crear_barra_superior()
        self._crear_tabla()
        self._crear_barra_inferior()
        self.recargar()

    # ------------------------------------------------------------------
    # Construcción de la interfaz
    # ------------------------------------------------------------------
    def _crear_barra_superior(self):
        barra = ctk.CTkFrame(self, fg_color="transparent")
        barra.pack(fill="x", pady=(0, 10))

        self.entrada_buscar = ctk.CTkEntry(barra, width=280, placeholder_text="🔍 Buscar por nombre o SKU")
        self.entrada_buscar.pack(side="left")
        self.entrada_buscar.bind("<KeyRelease>", lambda _e: self.refrescar())

        self.menu_categoria = ctk.CTkOptionMenu(
            barra, width=200, values=[TODAS], command=lambda _v: self.refrescar()
        )
        self.menu_categoria.pack(side="left", padx=10)

        acciones = [
            ("+ Nuevo", self.nuevo, None),
            ("Editar", self.editar, None),
            ("Eliminar", self.eliminar, ("#c62828", "#8e0000")),
            ("▲ Entrada", lambda: self.movimiento("entrada"), ("#2e7d32", "#1b5e20")),
            ("▼ Salida", lambda: self.movimiento("salida"), ("#ef6c00", "#b53d00")),
        ]
        # Se agregan de derecha a izquierda para que queden en orden
        for texto, comando, colores in reversed(acciones):
            extra = {"fg_color": colores[0], "hover_color": colores[1]} if colores else {}
            ctk.CTkButton(barra, text=texto, width=95, command=comando, **extra).pack(
                side="right", padx=(6, 0)
            )

    def _crear_tabla(self):
        contenedor = ctk.CTkFrame(self)
        contenedor.pack(fill="both", expand=True)

        self._aplicar_estilo_tabla()
        self.tabla = ttk.Treeview(
            contenedor,
            columns=[c[0] for c in COLUMNAS],
            show="headings",
            style="Inventario.Treeview",
            selectmode="browse",
        )
        for clave, titulo, ancho, alineacion in COLUMNAS:
            self.tabla.heading(clave, text=titulo, anchor=alineacion)
            self.tabla.column(clave, width=ancho, anchor=alineacion, stretch=clave == "nombre")

        scroll = ctk.CTkScrollbar(contenedor, command=self.tabla.yview)
        self.tabla.configure(yscrollcommand=scroll.set)
        self.tabla.pack(side="left", fill="both", expand=True, padx=(6, 0), pady=6)
        scroll.pack(side="right", fill="y", pady=6)

        oscuro = ctk.get_appearance_mode() == "Dark"
        self.tabla.tag_configure("bajo", foreground="#ff6b6b" if oscuro else "#c62828")
        self.tabla.bind("<Double-1>", lambda _e: self.editar())

    def _aplicar_estilo_tabla(self):
        """ttk.Treeview no es de CustomTkinter, así que lo pintamos a mano."""
        oscuro = ctk.get_appearance_mode() == "Dark"
        fondo = "#2b2b2b" if oscuro else "#ffffff"
        texto = "#e5e5e5" if oscuro else "#1a1a1a"
        cabecera = "#333333" if oscuro else "#e8e8e8"

        fuente = tkfont.Font(family="Segoe UI", size=11)
        style = ttk.Style(self)
        style.theme_use("clam")
        style.configure(
            "Inventario.Treeview",
            background=fondo,
            fieldbackground=fondo,
            foreground=texto,
            font=fuente,
            rowheight=fuente.metrics("linespace") + 12,
            borderwidth=0,
        )
        style.configure(
            "Inventario.Treeview.Heading",
            background=cabecera,
            foreground=texto,
            font=("Segoe UI", 11, "bold"),
            relief="flat",
            padding=6,
        )
        style.map("Inventario.Treeview.Heading", background=[("active", cabecera)])
        # Quitar el borde claro que el tema "clam" dibuja alrededor de la tabla
        style.layout("Inventario.Treeview", [("Treeview.treearea", {"sticky": "nswe"})])
        style.map(
            "Inventario.Treeview",
            background=[("selected", "#1f6aa5")],
            foreground=[("selected", "#ffffff")],
        )

    def _crear_barra_inferior(self):
        self.etiqueta_resumen = ctk.CTkLabel(self, text="", anchor="w")
        self.etiqueta_resumen.pack(fill="x", pady=(8, 0))

    # ------------------------------------------------------------------
    # Datos
    # ------------------------------------------------------------------
    def recargar(self):
        """Vuelve a leer las categorías y los productos."""
        self.categorias = {c.nombre: c.id for c in self.service.listar_categorias()}
        actual = self.menu_categoria.get()
        self.menu_categoria.configure(values=[TODAS, *self.categorias])
        if actual not in self.categorias:
            self.menu_categoria.set(TODAS)
        self.refrescar()

    def refrescar(self):
        """Vuelve a llenar la tabla según la búsqueda y la categoría elegida."""
        categoria_id = self.categorias.get(self.menu_categoria.get())
        productos = self.service.buscar_productos(self.entrada_buscar.get(), categoria_id)
        nombres_categoria = {i: n for n, i in self.categorias.items()}

        seleccion = self.tabla.selection()
        self.tabla.delete(*self.tabla.get_children())
        for p in productos:
            self.tabla.insert(
                "",
                "end",
                iid=str(p.id),
                values=(
                    p.sku,
                    p.nombre,
                    nombres_categoria.get(p.categoria_id, "—"),
                    formatear_precio(p.precio),
                    p.stock,
                    p.stock_minimo,
                    "⚠ Stock bajo" if p.stock_bajo else "OK",
                ),
                tags=("bajo",) if p.stock_bajo else (),
            )
        # Mantener seleccionado el producto que estaba elegido
        if seleccion and self.tabla.exists(seleccion[0]):
            self.tabla.selection_set(seleccion[0])

        bajos = sum(p.stock_bajo for p in productos)
        valor = sum(p.valor_total for p in productos)
        self.etiqueta_resumen.configure(
            text=f"{len(productos)} productos   ·   Valor en stock: {formatear_precio(valor)}"
            f"   ·   {bajos} con stock bajo"
        )

    def _producto_seleccionado(self):
        seleccion = self.tabla.selection()
        if not seleccion:
            messagebox.showinfo("Selecciona un producto", "Primero haz clic en un producto de la tabla.")
            return None
        return self.service.obtener_producto(int(seleccion[0]))

    # ------------------------------------------------------------------
    # Acciones de los botones
    # ------------------------------------------------------------------
    def _abrir(self, dialogo):
        """Espera a que se cierre el diálogo y luego actualiza la tabla."""
        self.wait_window(dialogo)
        self.recargar()

    def nuevo(self):
        self._abrir(ProductoDialog(self, self.service))

    def editar(self):
        producto = self._producto_seleccionado()
        if producto:
            self._abrir(ProductoDialog(self, self.service, producto))

    def movimiento(self, tipo: str):
        producto = self._producto_seleccionado()
        if producto:
            self._abrir(MovimientoDialog(self, self.service, producto, tipo))

    def eliminar(self):
        producto = self._producto_seleccionado()
        if not producto:
            return
        confirmar = messagebox.askyesno(
            "Eliminar producto",
            f"¿Eliminar '{producto.nombre}' ({producto.sku})?\n\n"
            "También se borrará su historial de movimientos. No se puede deshacer.",
            icon="warning",
        )
        if not confirmar:
            return
        try:
            self.service.eliminar_producto(producto.id)
        except InventarioError as e:
            messagebox.showerror("Error", str(e))
        self.recargar()
