"""Pantalla de productos: búsqueda, tabla y acciones."""

from tkinter import filedialog, messagebox

import customtkinter as ctk

from app.services import ImportacionError, InventarioError, InventarioService
from app.ui.dialogs import CategoriasDialog, HistorialDialog, MovimientoDialog, ProductoDialog
from app.ui.tabla import crear_tabla, formatear_precio
from app.ui.tema import (
    ELEVADO,
    ENTRADA,
    PELIGRO,
    SALIDA,
    SECUNDARIO,
    TEXTO,
    TEXTO_TENUE,
    encabezado,
)

TODAS = "Todas las categorías"
MAX_ERRORES_VISIBLES = 10
MAX_NOMBRE_VISIBLE = 28

# (clave, título, ancho, alineación)
COLUMNAS = [
    ("sku", "SKU", 105, "w"),
    ("nombre", "Nombre", 200, "w"),
    ("categoria", "Categoría", 130, "w"),
    ("precio", "Precio", 100, "e"),
    ("stock", "Stock", 80, "center"),
    ("minimo", "Mínimo", 90, "center"),
    ("estado", "Estado", 115, "center"),
]


class ProductsView(ctk.CTkFrame):
    def __init__(self, master, service: InventarioService):
        super().__init__(master, fg_color="transparent")
        self.service = service
        self.categorias: dict[str, int] = {}

        self._crear_encabezado()
        self._crear_filtros()
        self._crear_barra_seleccion()  # antes que la tabla, para que no la tape si falta espacio
        self._crear_tabla()
        self._al_seleccionar()
        self.recargar()

    # ------------------------------------------------------------------
    # Construcción de la interfaz
    # ------------------------------------------------------------------
    def _crear_encabezado(self):
        barra, self.etiqueta_resumen = encabezado(self, "Productos")
        barra.pack(fill="x", pady=(0, 16))
        ctk.CTkButton(barra, text="+ Nuevo producto", width=140, height=36, command=self.nuevo).pack(
            side="right"
        )
        for texto, comando in [
            ("Importar CSV", self.importar),
            ("Categorías", self.gestionar_categorias),
        ]:
            ctk.CTkButton(barra, text=texto, width=110, height=36, command=comando, **SECUNDARIO).pack(
                side="right", padx=(0, 8)
            )

    def _crear_filtros(self):
        barra = ctk.CTkFrame(self, fg_color="transparent")
        barra.pack(fill="x", pady=(0, 12))
        self.menu_categoria = ctk.CTkOptionMenu(
            barra, width=210, height=36, values=[TODAS], command=lambda _v: self.refrescar()
        )
        self.menu_categoria.pack(side="right", padx=(8, 0))
        self.entrada_buscar = ctk.CTkEntry(barra, height=36, placeholder_text="Buscar por nombre o SKU")
        self.entrada_buscar.pack(side="left", fill="x", expand=True)
        self.entrada_buscar.bind("<KeyRelease>", lambda _e: self.refrescar())

    def _crear_tabla(self):
        contenedor, self.tabla = crear_tabla(
            self, COLUMNAS, columna_flexible="nombre", numericas=["precio", "stock", "minimo"]
        )
        contenedor.pack(fill="both", expand=True)
        self.tabla.bind("<Double-1>", self._al_doble_clic)
        self.tabla.bind("<<TreeviewSelect>>", lambda _e: self._al_seleccionar())

    def _crear_barra_seleccion(self):
        """Acciones sobre el producto elegido: se activan al hacer clic en una fila."""
        barra = ctk.CTkFrame(self, border_width=1)
        barra.pack(side="bottom", fill="x", pady=(12, 0))
        acciones = [
            ("Entrada", lambda: self.movimiento("entrada"), ENTRADA),
            ("Salida", lambda: self.movimiento("salida"), SALIDA),
            ("Ajustar", lambda: self.movimiento("ajuste"), SECUNDARIO),
            ("Historial", self.ver_historial, SECUNDARIO),
            ("Editar", self.editar, SECUNDARIO),
            ("Eliminar", self.eliminar, PELIGRO),
        ]
        self.botones_seleccion = []
        # Se agregan de derecha a izquierda para que queden en orden
        for i, (texto, comando, estilo) in enumerate(reversed(acciones)):
            boton = ctk.CTkButton(barra, text=texto, width=78, height=34, command=comando, **estilo)
            boton.pack(side="right", padx=(0, 12 if i == 0 else 6), pady=10)
            self.botones_seleccion.append((boton, estilo))
        self.etiqueta_seleccion = ctk.CTkLabel(barra, text="", anchor="w")
        self.etiqueta_seleccion.pack(side="left", fill="x", expand=True, padx=16)

    def _al_seleccionar(self):
        seleccion = self.tabla.selection()
        for boton, estilo in self.botones_seleccion:
            boton.configure(
                state="normal" if seleccion else "disabled",
                fg_color=estilo["fg_color"] if seleccion else ELEVADO,
            )
        if seleccion:
            nombre = self.tabla.set(seleccion[0], "nombre")
            if len(nombre) > MAX_NOMBRE_VISIBLE:
                nombre = nombre[: MAX_NOMBRE_VISIBLE - 1] + "…"
            self.etiqueta_seleccion.configure(text=nombre, text_color=TEXTO)
        else:
            self.etiqueta_seleccion.configure(text="Selecciona un producto", text_color=TEXTO_TENUE)

    def _al_doble_clic(self, evento):
        """Edita la fila. En los encabezados no: ahí dos clics seguidos ordenan la tabla."""
        if self.tabla.identify_row(evento.y):
            self.editar()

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
                    "Stock bajo" if p.stock_bajo else "OK",
                ),
                tags=("alerta",) if p.stock_bajo else (),
            )
        self.tabla.reordenar()
        # Mantener seleccionado el producto que estaba elegido
        if seleccion and self.tabla.exists(seleccion[0]):
            self.tabla.selection_set(seleccion[0])
        self._al_seleccionar()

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
