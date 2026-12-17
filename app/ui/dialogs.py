"""Ventanas emergentes: formulario de producto y registro de movimientos."""

from tkinter import messagebox

import customtkinter as ctk

from app.models import Producto
from app.services import InventarioError, InventarioService

SIN_CATEGORIA = "Sin categoría"


# ----------------------------------------------------------------------
# Conversión de texto a número (lo que escribe el usuario siempre es texto)
# ----------------------------------------------------------------------
def a_entero(texto: str, campo: str) -> int:
    texto = texto.strip()
    if not texto:
        return 0
    try:
        return int(texto)
    except ValueError:
        raise InventarioError(f"{campo} debe ser un número entero.") from None


def a_decimal(texto: str, campo: str) -> float:
    texto = texto.strip().replace(",", ".")
    if not texto:
        return 0.0
    try:
        return float(texto)
    except ValueError:
        raise InventarioError(f"{campo} debe ser un número (ej: 4990 o 4990.5).") from None


# ----------------------------------------------------------------------
# Base para todos los diálogos
# ----------------------------------------------------------------------
class DialogoBase(ctk.CTkToplevel):
    """Ventana modal: bloquea la ventana principal hasta que se cierra."""

    def __init__(self, master, titulo: str):
        super().__init__(master)
        self.title(titulo)
        self.resizable(False, False)
        self.transient(master.winfo_toplevel())
        self.bind("<Escape>", lambda _e: self.destroy())
        self.bind("<Return>", lambda _e: self.guardar())
        # CustomTkinter necesita que la ventana ya se vea antes de hacerla modal
        self.after(150, self._hacer_modal)

    def _hacer_modal(self):
        self.lift()
        self.focus_force()
        self.grab_set()

    def guardar(self):
        raise NotImplementedError

    def mostrar_error(self, error: Exception):
        messagebox.showerror("Revisa los datos", str(error), parent=self)

    def botones(self, fila: int, master):
        frame = ctk.CTkFrame(master, fg_color="transparent")
        frame.grid(row=fila, column=0, columnspan=2, sticky="e", pady=(16, 0))
        ctk.CTkButton(
            frame, text="Cancelar", width=100, fg_color="gray", command=self.destroy
        ).pack(side="left", padx=(0, 8))
        ctk.CTkButton(frame, text="Guardar", width=100, command=self.guardar).pack(side="left")


# ----------------------------------------------------------------------
# Crear / editar producto
# ----------------------------------------------------------------------
class ProductoDialog(DialogoBase):
    def __init__(self, master, service: InventarioService, producto: Producto | None = None):
        self.service = service
        self.producto = producto
        self.es_nuevo = producto is None
        super().__init__(master, "Nuevo producto" if self.es_nuevo else f"Editar {producto.sku}")

        form = ctk.CTkFrame(self, fg_color="transparent")
        form.pack(padx=24, pady=20)

        campos = [("sku", "SKU *"), ("nombre", "Nombre *"), ("precio", "Precio")]
        if self.es_nuevo:
            campos.append(("stock_inicial", "Stock inicial"))
        campos.append(("stock_minimo", "Stock mínimo"))

        self.entradas = {}
        for fila, (clave, etiqueta) in enumerate(campos):
            ctk.CTkLabel(form, text=etiqueta, anchor="w").grid(
                row=fila, column=0, sticky="w", padx=(0, 12), pady=6
            )
            entrada = ctk.CTkEntry(form, width=280)
            entrada.grid(row=fila, column=1, pady=6)
            self.entradas[clave] = entrada

        # Categoría: menú desplegable + botón para crear una nueva
        fila = len(campos)
        ctk.CTkLabel(form, text="Categoría", anchor="w").grid(
            row=fila, column=0, sticky="w", padx=(0, 12), pady=6
        )
        frame_cat = ctk.CTkFrame(form, fg_color="transparent")
        frame_cat.grid(row=fila, column=1, sticky="ew", pady=6)
        self.menu_categoria = ctk.CTkOptionMenu(frame_cat, width=240, values=[SIN_CATEGORIA])
        self.menu_categoria.pack(side="left")
        ctk.CTkButton(frame_cat, text="+", width=32, command=self._nueva_categoria).pack(
            side="left", padx=(8, 0)
        )
        self._cargar_categorias()

        self.botones(fila + 1, form)

        if not self.es_nuevo:
            self._rellenar(producto)
        self.after(200, self.entradas["sku"].focus_set)

    def _cargar_categorias(self, seleccionar: str | None = None):
        self.categorias = {c.nombre: c.id for c in self.service.listar_categorias()}
        self.menu_categoria.configure(values=[SIN_CATEGORIA, *self.categorias])
        self.menu_categoria.set(seleccionar if seleccionar in self.categorias else SIN_CATEGORIA)

    def _rellenar(self, p: Producto):
        precio = int(p.precio) if float(p.precio).is_integer() else p.precio
        self.entradas["sku"].insert(0, p.sku)
        self.entradas["nombre"].insert(0, p.nombre)
        self.entradas["precio"].insert(0, str(precio))
        self.entradas["stock_minimo"].insert(0, str(p.stock_minimo))
        nombre_cat = next((n for n, i in self.categorias.items() if i == p.categoria_id), None)
        self._cargar_categorias(seleccionar=nombre_cat)

    def _nueva_categoria(self):
        nombre = ctk.CTkInputDialog(text="Nombre de la nueva categoría:", title="Nueva categoría").get_input()
        self.grab_set()  # el diálogo de texto nos quita el modo modal; lo recuperamos
        if nombre is None:
            return
        try:
            categoria = self.service.crear_categoria(nombre)
        except InventarioError as e:
            self.mostrar_error(e)
            return
        self._cargar_categorias(seleccionar=categoria.nombre)

    def guardar(self):
        try:
            sku = self.entradas["sku"].get()
            nombre = self.entradas["nombre"].get()
            precio = a_decimal(self.entradas["precio"].get(), "El precio")
            stock_minimo = a_entero(self.entradas["stock_minimo"].get(), "El stock mínimo")
            categoria_id = self.categorias.get(self.menu_categoria.get())

            if self.es_nuevo:
                stock_inicial = a_entero(self.entradas["stock_inicial"].get(), "El stock inicial")
                self.service.crear_producto(
                    sku, nombre, precio, stock_inicial, stock_minimo, categoria_id
                )
            else:
                self.producto.sku = sku
                self.producto.nombre = nombre
                self.producto.precio = precio
                self.producto.stock_minimo = stock_minimo
                self.producto.categoria_id = categoria_id
                self.service.actualizar_producto(self.producto)
        except InventarioError as e:
            self.mostrar_error(e)
            return
        self.destroy()


# ----------------------------------------------------------------------
# Entrada / salida de stock
# ----------------------------------------------------------------------
class MovimientoDialog(DialogoBase):
    def __init__(self, master, service: InventarioService, producto: Producto, tipo: str):
        self.service = service
        self.producto = producto
        self.tipo = tipo
        super().__init__(master, "Registrar entrada" if tipo == "entrada" else "Registrar salida")

        form = ctk.CTkFrame(self, fg_color="transparent")
        form.pack(padx=24, pady=20)

        ctk.CTkLabel(
            form,
            text=f"{producto.sku} · {producto.nombre}\nStock actual: {producto.stock}",
            font=ctk.CTkFont(weight="bold"),
            justify="left",
        ).grid(row=0, column=0, columnspan=2, sticky="w", pady=(0, 12))

        ctk.CTkLabel(form, text="Cantidad *", anchor="w").grid(row=1, column=0, sticky="w", padx=(0, 12), pady=6)
        self.entrada_cantidad = ctk.CTkEntry(form, width=240)
        self.entrada_cantidad.grid(row=1, column=1, pady=6)

        ctk.CTkLabel(form, text="Nota", anchor="w").grid(row=2, column=0, sticky="w", padx=(0, 12), pady=6)
        self.entrada_nota = ctk.CTkEntry(
            form, width=240, placeholder_text="compra" if tipo == "entrada" else "venta"
        )
        self.entrada_nota.grid(row=2, column=1, pady=6)

        self.botones(3, form)
        self.after(200, self.entrada_cantidad.focus_set)

    def guardar(self):
        try:
            cantidad = a_entero(self.entrada_cantidad.get(), "La cantidad")
            nota = self.entrada_nota.get()
            if self.tipo == "entrada":
                self.service.registrar_entrada(self.producto.id, cantidad, nota)
            else:
                self.service.registrar_salida(self.producto.id, cantidad, nota)
        except InventarioError as e:
            self.mostrar_error(e)
            return
        self.destroy()
