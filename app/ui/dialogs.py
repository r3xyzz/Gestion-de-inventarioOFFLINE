"""Ventanas emergentes: productos, movimientos y categorías."""

from tkinter import messagebox

import customtkinter as ctk

from app.importador import leer_precio
from app.models import Producto
from app.services import InventarioError, InventarioService
from app.ui.tabla import colorear_movimientos, crear_tabla, formatear_precio, texto_tipo
from app.ui.tema import PELIGRO, SECUNDARIO, TEXTO_TENUE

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
    try:
        return leer_precio(texto, campo)
    except ValueError as e:
        raise InventarioError(str(e)) from None


def a_decimal_opcional(texto: str, campo: str) -> float | None:
    """Como a_decimal, pero vacío significa 'sin dato' y no cero."""
    return a_decimal(texto, campo) if texto.strip() else None


def numero_a_texto(valor: float | None) -> str:
    """Para rellenar un campo: 4990.0 -> '4990' | None -> ''"""
    if valor is None:
        return ""
    return str(int(valor)) if float(valor).is_integer() else str(valor)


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
            frame, text="Cancelar", width=100, command=self.destroy, **SECUNDARIO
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
        super().__init__(master, "Nuevo producto" if producto is None else f"Editar {producto.sku}")

        form = ctk.CTkFrame(self, fg_color="transparent")
        form.pack(padx=24, pady=20)

        campos = [("sku", "SKU *"), ("nombre", "Nombre *"), ("precio", "Precio de venta"), ("costo", "Costo por unidad")]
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

        if producto is not None:
            self._rellenar(producto)
        self.after(200, self.entradas["sku"].focus_set)

    def _cargar_categorias(self, seleccionar: str | None = None):
        self.categorias = {c.nombre: c.id for c in self.service.listar_categorias()}
        self.menu_categoria.configure(values=[SIN_CATEGORIA, *self.categorias])
        self.menu_categoria.set(seleccionar if seleccionar in self.categorias else SIN_CATEGORIA)

    def _rellenar(self, p: Producto):
        self.entradas["sku"].insert(0, p.sku)
        self.entradas["nombre"].insert(0, p.nombre)
        self.entradas["precio"].insert(0, numero_a_texto(p.precio))
        self.entradas["costo"].insert(0, numero_a_texto(p.costo))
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
            costo = a_decimal_opcional(self.entradas["costo"].get(), "El costo")
            stock_minimo = a_entero(self.entradas["stock_minimo"].get(), "El stock mínimo")
            categoria_id = self.categorias.get(self.menu_categoria.get())

            if self.producto is None:
                stock_inicial = a_entero(self.entradas["stock_inicial"].get(), "El stock inicial")
                self.service.crear_producto(
                    sku, nombre, precio, stock_inicial, stock_minimo, categoria_id, costo
                )
            else:
                self.producto.sku = sku
                self.producto.nombre = nombre
                self.producto.precio = precio
                self.producto.costo = costo
                self.producto.stock_minimo = stock_minimo
                self.producto.categoria_id = categoria_id
                self.service.actualizar_producto(self.producto)
        except InventarioError as e:
            self.mostrar_error(e)
            return
        self.destroy()


# ----------------------------------------------------------------------
# Entrada / salida / ajuste de stock
# ----------------------------------------------------------------------
# tipo -> (título, etiqueta de la cantidad, ejemplo de nota)
TEXTOS_MOVIMIENTO = {
    "entrada": ("Registrar entrada", "Cantidad *", "compra"),
    "salida": ("Registrar salida", "Cantidad *", "venta"),
    "ajuste": ("Ajustar stock por conteo", "Stock contado *", "conteo mensual"),
}

# tipo -> (etiqueta, ayuda)
TEXTOS_DINERO = {
    "entrada": ("Costo por unidad", "Vacío: se mantiene el costo actual."),
    "salida": ("Precio de venta por unidad", "Vacío: no es una venta (merma, uso interno)."),
}


class MovimientoDialog(DialogoBase):
    def __init__(self, master, service: InventarioService, producto: Producto, tipo: str):
        self.service = service
        self.producto = producto
        self.tipo = tipo
        titulo, etiqueta_cantidad, ejemplo_nota = TEXTOS_MOVIMIENTO[tipo]
        super().__init__(master, titulo)

        form = ctk.CTkFrame(self, fg_color="transparent")
        form.pack(padx=24, pady=20)

        ctk.CTkLabel(
            form,
            text=f"{producto.sku} · {producto.nombre}\nStock actual: {producto.stock}",
            font=ctk.CTkFont(weight="bold"),
            justify="left",
        ).grid(row=0, column=0, columnspan=2, sticky="w", pady=(0, 12))

        ctk.CTkLabel(form, text=etiqueta_cantidad, anchor="w").grid(row=1, column=0, sticky="w", padx=(0, 12), pady=6)
        self.entrada_cantidad = ctk.CTkEntry(form, width=240)
        self.entrada_cantidad.grid(row=1, column=1, pady=6)

        ctk.CTkLabel(form, text="Nota", anchor="w").grid(row=2, column=0, sticky="w", padx=(0, 12), pady=6)
        self.entrada_nota = ctk.CTkEntry(form, width=240, placeholder_text=ejemplo_nota)
        self.entrada_nota.grid(row=2, column=1, pady=6)

        self.entrada_dinero = ctk.CTkEntry(form, width=240)
        if tipo in TEXTOS_DINERO:
            etiqueta, ayuda = TEXTOS_DINERO[tipo]
            ctk.CTkLabel(form, text=etiqueta, anchor="w").grid(
                row=3, column=0, sticky="w", padx=(0, 12), pady=6
            )
            self.entrada_dinero.grid(row=3, column=1, pady=6)
            ctk.CTkLabel(form, text=ayuda, text_color=TEXTO_TENUE, anchor="w").grid(
                row=4, column=1, sticky="w"
            )
            # Un precio 0 significa que no se ha definido: no se propone como venta gratis
            sugerido = producto.costo if tipo == "entrada" else (producto.precio or None)
            self.entrada_dinero.insert(0, numero_a_texto(sugerido))

        self.botones(5, form)
        self.after(200, self.entrada_cantidad.focus_set)

    def guardar(self):
        try:
            texto = self.entrada_cantidad.get()
            if self.tipo == "ajuste" and not texto.strip():
                # a_entero lee vacío como 0, y aquí eso borraría todo el stock
                raise InventarioError("Escribe el stock contado (0 si no queda ninguno).")
            cantidad = a_entero(texto, "La cantidad")
            nota = self.entrada_nota.get()
            if self.tipo == "ajuste":
                if self.service.ajustar_stock(self.producto.id_guardado, cantidad, nota) is None:
                    messagebox.showinfo(
                        "Sin cambios", "El stock contado coincide con el registrado.", parent=self
                    )
            elif self.tipo == "entrada":
                costo = a_decimal_opcional(self.entrada_dinero.get(), "El costo")
                self.service.registrar_entrada(self.producto.id_guardado, cantidad, nota, costo)
            else:
                precio = a_decimal_opcional(self.entrada_dinero.get(), "El precio de venta")
                self.service.registrar_salida(self.producto.id_guardado, cantidad, nota, precio)
        except InventarioError as e:
            self.mostrar_error(e)
            return
        self.destroy()


# ----------------------------------------------------------------------
# Historial de un producto
# ----------------------------------------------------------------------
class HistorialDialog(DialogoBase):
    def __init__(self, master, service: InventarioService, producto: Producto):
        super().__init__(master, f"Historial de {producto.sku}")

        cuerpo = ctk.CTkFrame(self, fg_color="transparent")
        cuerpo.pack(padx=24, pady=20)
        movimientos = service.historial(producto.id)
        ctk.CTkLabel(
            cuerpo,
            text=f"{producto.sku} · {producto.nombre}\n"
            f"Stock actual: {producto.stock}   ·   Movimientos: {len(movimientos)}",
            font=ctk.CTkFont(weight="bold"),
            justify="left",
        ).pack(anchor="w", pady=(0, 12))

        columnas = [
            ("fecha", "Fecha", 150, "w"),
            ("tipo", "Tipo", 110, "center"),
            ("cantidad", "Cantidad", 110, "center"),
            ("costo", "Costo", 110, "e"),
            ("precio", "Venta", 110, "e"),
            ("nota", "Nota", 220, "w"),
        ]
        contenedor, self.tabla = crear_tabla(
            cuerpo, columnas, columna_flexible="nota", numericas=["cantidad", "costo", "precio"]
        )
        contenedor.pack(fill="both", expand=True)
        colorear_movimientos(self.tabla)
        for m in movimientos:
            self.tabla.insert(
                "", "end",
                values=(
                    m.fecha_corta,
                    texto_tipo(m),
                    m.cantidad,
                    "—" if m.costo_unitario is None else formatear_precio(m.costo_unitario),
                    "—" if m.precio_unitario is None else formatear_precio(m.precio_unitario),
                    m.nota or "",
                ),
                tags=(m.tipo,),
            )
        ctk.CTkButton(cuerpo, text="Cerrar", width=100, command=self.destroy, **SECUNDARIO).pack(
            anchor="e", pady=(12, 0)
        )

    def guardar(self):
        """No hay nada que guardar: la tecla Enter cierra la ventana."""
        self.destroy()


# ----------------------------------------------------------------------
# Crear / renombrar / eliminar categorías
# ----------------------------------------------------------------------
class CategoriasDialog(DialogoBase):
    def __init__(self, master, service: InventarioService):
        self.service = service
        super().__init__(master, "Categorías")

        cuerpo = ctk.CTkFrame(self, fg_color="transparent")
        cuerpo.pack(padx=24, pady=20)

        columnas = [("nombre", "Categoría", 270, "w"), ("productos", "Productos", 110, "center")]
        contenedor, self.tabla = crear_tabla(cuerpo, columnas, columna_flexible="nombre", numericas=["productos"])
        contenedor.pack(fill="both", expand=True)
        self.tabla.bind("<<TreeviewSelect>>", lambda _e: self._al_seleccionar())

        self.entrada_nombre = ctk.CTkEntry(cuerpo, placeholder_text="Nombre de la categoría")
        self.entrada_nombre.pack(fill="x", pady=12)

        botones = ctk.CTkFrame(cuerpo, fg_color="transparent")
        botones.pack(fill="x")
        for texto, comando, extra in [
            ("Agregar", self.agregar, {}),
            ("Renombrar", self.renombrar, SECUNDARIO),
            ("Eliminar", self.eliminar, PELIGRO),
            ("Cerrar", self.destroy, SECUNDARIO),
        ]:
            ctk.CTkButton(botones, text=texto, width=95, command=comando, **extra).pack(
                side="left", padx=(0, 6)
            )
        self._recargar()
        self.after(200, self.entrada_nombre.focus_set)

    def _recargar(self):
        self.categorias = {c.id_guardado: c.nombre for c in self.service.listar_categorias()}
        self.tabla.delete(*self.tabla.get_children())
        for id_, nombre in self.categorias.items():
            self.tabla.insert("", "end", iid=str(id_), values=(nombre, self._cantidad_productos(id_)))
        self.tabla.reordenar()
        self.entrada_nombre.delete(0, "end")

    def _cantidad_productos(self, categoria_id: int) -> int:
        return len(self.service.buscar_productos(categoria_id=categoria_id))

    def _seleccionada(self) -> int | None:
        seleccion = self.tabla.selection()
        return int(seleccion[0]) if seleccion else None

    def _exigir_seleccion(self) -> int:
        categoria_id = self._seleccionada()
        if categoria_id is None:
            raise InventarioError("Primero haz clic en una categoría de la lista.")
        return categoria_id

    def _al_seleccionar(self):
        categoria_id = self._seleccionada()
        if categoria_id is not None:
            self.entrada_nombre.delete(0, "end")
            self.entrada_nombre.insert(0, self.categorias[categoria_id])

    def guardar(self):
        """Tecla Enter: renombra la categoría elegida o, si no hay ninguna, agrega."""
        if self._seleccionada() is None:
            self.agregar()
        else:
            self.renombrar()

    def agregar(self):
        try:
            self.service.crear_categoria(self.entrada_nombre.get())
        except InventarioError as e:
            self.mostrar_error(e)
            return
        self._recargar()

    def renombrar(self):
        try:
            self.service.renombrar_categoria(self._exigir_seleccion(), self.entrada_nombre.get())
        except InventarioError as e:
            self.mostrar_error(e)
            return
        self._recargar()

    def eliminar(self):
        try:
            categoria_id = self._exigir_seleccion()
            cantidad = self._cantidad_productos(categoria_id)
            confirmar = messagebox.askyesno(
                "Eliminar categoría",
                f"¿Eliminar la categoría '{self.categorias[categoria_id]}'?\n\n"
                f"Productos que quedarán sin categoría: {cantidad}. No se borra ningún producto.",
                icon="warning",
                parent=self,
            )
            if confirmar:
                self.service.eliminar_categoria(categoria_id)
        except InventarioError as e:
            self.mostrar_error(e)
            return
        self._recargar()
