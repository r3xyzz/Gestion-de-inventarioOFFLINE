"""Pestaña de productos: búsqueda, tabla y botones de acción."""

from tkinter import filedialog, messagebox

import customtkinter as ctk

from app.services import ImportacionError, InventarioError, InventarioService
from app.ui.dialogs import CategoriasDialog, HistorialDialog, MovimientoDialog, ProductoDialog
from app.ui.tabla import crear_tabla, formatear_precio

TODAS = "Todas las categorías"
MAX_ERRORES_VISIBLES = 10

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

        self.entrada_buscar = ctk.CTkEntry(barra, width=220, placeholder_text="🔍 Buscar por nombre o SKU")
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
        contenedor, self.tabla = crear_tabla(
            self, COLUMNAS, columna_flexible="nombre", numericas=["precio", "stock", "minimo"]
        )
        contenedor.pack(fill="both", expand=True)
        self.tabla.bind("<Double-1>", lambda _e: self.editar())

    def _crear_barra_inferior(self):
        barra = ctk.CTkFrame(self, fg_color="transparent")
        barra.pack(fill="x", pady=(8, 0))
        ctk.CTkButton(barra, text="⬆ Importar CSV", width=130, command=self.importar).pack(side="right")
        ctk.CTkButton(barra, text="Categorías", width=110, command=self.gestionar_categorias).pack(
            side="right", padx=(0, 8)
        )
        ctk.CTkButton(
            barra, text="Ajustar stock", width=110, command=lambda: self.movimiento("ajuste")
        ).pack(side="right", padx=(0, 8))
        ctk.CTkButton(barra, text="Historial", width=90, command=self.ver_historial).pack(
            side="right", padx=(0, 8)
        )
        self.etiqueta_resumen = ctk.CTkLabel(barra, text="", anchor="w")
        self.etiqueta_resumen.pack(side="left")

    # ------------------------------------------------------------------
    # Datos
    # ------------------------------------------------------------------
    def recargar(self):
        """Vuelve a leer las categorías y los productos."""
        self.categorias = {c.nombre: c.id_guardado for c in self.service.listar_categorias()}
        actual = self.menu_categoria.get()
        self.menu_categoria.configure(values=[TODAS, *self.categorias])
        if actual not in self.categorias:
            self.menu_categoria.set(TODAS)
        self.refrescar()

    def refrescar(self):
        """Vuelve a llenar la tabla según la búsqueda y la categoría elegida."""
        categoria_id = self.categorias.get(self.menu_categoria.get())
        productos = self.service.buscar_productos(self.entrada_buscar.get(), categoria_id)
        nombres_categoria: dict[int | None, str] = {i: n for n, i in self.categorias.items()}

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
                tags=("alerta",) if p.stock_bajo else (),
            )
        self.tabla.reordenar()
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

    def ver_historial(self):
        producto = self._producto_seleccionado()
        if producto:
            self._abrir(HistorialDialog(self, self.service, producto))

    def gestionar_categorias(self):
        self._abrir(CategoriasDialog(self, self.service))

    def importar(self):
        ruta = filedialog.askopenfilename(
            title="Importar productos", filetypes=[("Archivo CSV", "*.csv")]
        )
        if not ruta:  # el usuario canceló
            return
        try:
            resultado = self.service.importar_productos_csv(ruta)
        except ImportacionError as e:
            detalle = "\n".join(e.errores[:MAX_ERRORES_VISIBLES])
            restantes = len(e.errores) - MAX_ERRORES_VISIBLES
            if restantes > 0:
                detalle += f"\n... y {restantes} más."
            messagebox.showerror(
                "No se importó nada", f"Corrige estos errores en el archivo:\n\n{detalle}"
            )
            return
        except InventarioError as e:
            messagebox.showerror("No se importó nada", str(e))
            return
        self.recargar()

        mensaje = f"Productos creados: {resultado.creados}"
        if resultado.omitidos:
            mensaje += f"\nOmitidos porque su SKU ya existía: {len(resultado.omitidos)}"
        if resultado.columnas_ignoradas:
            mensaje += f"\nColumnas no reconocidas: {', '.join(resultado.columnas_ignoradas)}"
        messagebox.showinfo("Importación lista", mensaje)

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
            self.service.eliminar_producto(producto.id_guardado)
        except InventarioError as e:
            messagebox.showerror("Error", str(e))
        self.recargar()
