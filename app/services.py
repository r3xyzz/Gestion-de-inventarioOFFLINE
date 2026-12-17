"""Reglas de negocio del inventario.

La interfaz gráfica habla SOLO con este archivo, nunca con el repositorio.
Aquí se valida todo antes de guardar y se traducen los errores
a mensajes claros para el usuario.
"""

from typing import Optional

from app.models import Categoria, Movimiento, Producto
from app.repository import InventarioRepository


class InventarioError(Exception):
    """Error de negocio con un mensaje listo para mostrar al usuario."""


def _validar_entero(valor, campo: str, minimo: int) -> None:
    # bool es subclase de int en Python, por eso se descarta aparte
    if isinstance(valor, bool) or not isinstance(valor, int) or valor < minimo:
        raise InventarioError(f"{campo} debe ser un número entero mayor o igual a {minimo}.")


class InventarioService:
    def __init__(self, repo: InventarioRepository):
        self.repo = repo

    # ------------------------------------------------------------------
    # Categorías
    # ------------------------------------------------------------------
    def crear_categoria(self, nombre: str) -> Categoria:
        nombre = (nombre or "").strip()
        if not nombre:
            raise InventarioError("El nombre de la categoría no puede estar vacío.")
        if any(c.nombre.lower() == nombre.lower() for c in self.repo.listar_categorias()):
            raise InventarioError(f"Ya existe la categoría '{nombre}'.")
        return self.repo.crear_categoria(nombre)

    def listar_categorias(self) -> list[Categoria]:
        return self.repo.listar_categorias()

    def eliminar_categoria(self, categoria_id: int) -> None:
        if not self.repo.eliminar_categoria(categoria_id):
            raise InventarioError("La categoría no existe.")

    # ------------------------------------------------------------------
    # Productos
    # ------------------------------------------------------------------
    def crear_producto(
        self,
        sku: str,
        nombre: str,
        precio: float = 0,
        stock_inicial: int = 0,
        stock_minimo: int = 0,
        categoria_id: Optional[int] = None,
    ) -> Producto:
        """Crea un producto. Si trae stock inicial, se registra como una
        'entrada' para que quede en el historial."""
        producto = Producto(
            sku=sku,
            nombre=nombre,
            precio=precio,
            stock=0,
            stock_minimo=stock_minimo,
            categoria_id=categoria_id,
        )
        self._normalizar_y_validar(producto)
        _validar_entero(stock_inicial, "El stock inicial", minimo=0)

        if self.repo.obtener_por_sku(producto.sku):
            raise InventarioError(f"Ya existe un producto con el SKU '{producto.sku}'.")

        producto = self.repo.crear_producto(producto)
        if stock_inicial > 0:
            self.registrar_entrada(producto.id, stock_inicial, "Stock inicial")
            producto.stock = stock_inicial
        return producto

    def obtener_producto(self, producto_id: int) -> Producto:
        producto = self.repo.obtener_producto(producto_id)
        if producto is None:
            raise InventarioError("El producto no existe.")
        return producto

    def buscar_productos(
        self, busqueda: str = "", categoria_id: Optional[int] = None
    ) -> list[Producto]:
        return self.repo.listar_productos(busqueda, categoria_id)

    def actualizar_producto(self, producto: Producto) -> Producto:
        """Guarda los cambios de un producto (el stock no cambia aquí)."""
        if producto.id is None:
            raise InventarioError("El producto no existe.")
        self.obtener_producto(producto.id)
        self._normalizar_y_validar(producto)

        otro = self.repo.obtener_por_sku(producto.sku)
        if otro and otro.id != producto.id:
            raise InventarioError(f"Ya existe otro producto con el SKU '{producto.sku}'.")

        self.repo.actualizar_producto(producto)
        return self.obtener_producto(producto.id)

    def eliminar_producto(self, producto_id: int) -> None:
        if not self.repo.eliminar_producto(producto_id):
            raise InventarioError("El producto no existe.")

    # ------------------------------------------------------------------
    # Movimientos de stock
    # ------------------------------------------------------------------
    def registrar_entrada(self, producto_id: int, cantidad: int, nota: str = "") -> Movimiento:
        return self._registrar_movimiento(producto_id, "entrada", cantidad, nota)

    def registrar_salida(self, producto_id: int, cantidad: int, nota: str = "") -> Movimiento:
        return self._registrar_movimiento(producto_id, "salida", cantidad, nota)

    def historial(self, producto_id: Optional[int] = None) -> list[Movimiento]:
        return self.repo.listar_movimientos(producto_id)

    # ------------------------------------------------------------------
    # Reportes
    # ------------------------------------------------------------------
    def productos_stock_bajo(self) -> list[Producto]:
        return self.repo.listar_stock_bajo()

    def valor_total_inventario(self) -> float:
        return sum(p.valor_total for p in self.repo.listar_productos())

    # ------------------------------------------------------------------
    # Ayudantes internos (el _ indica que son de uso interno)
    # ------------------------------------------------------------------
    def _registrar_movimiento(
        self, producto_id: int, tipo: str, cantidad: int, nota: str
    ) -> Movimiento:
        producto = self.obtener_producto(producto_id)
        _validar_entero(cantidad, "La cantidad", minimo=1)

        if tipo == "salida" and cantidad > producto.stock:
            raise InventarioError(
                f"Stock insuficiente para '{producto.nombre}': "
                f"hay {producto.stock} y quieres sacar {cantidad}."
            )
        nuevo_stock = producto.stock + cantidad if tipo == "entrada" else producto.stock - cantidad

        movimiento = Movimiento(
            producto_id=producto_id,
            tipo=tipo,
            cantidad=cantidad,
            nota=(nota or "").strip() or None,
        )
        return self.repo.registrar_movimiento(movimiento, nuevo_stock)

    def _normalizar_y_validar(self, producto: Producto) -> None:
        """Limpia los textos y revisa que los datos tengan sentido."""
        producto.sku = (producto.sku or "").strip().upper()
        producto.nombre = (producto.nombre or "").strip()

        if not producto.sku:
            raise InventarioError("El SKU no puede estar vacío.")
        if not producto.nombre:
            raise InventarioError("El nombre no puede estar vacío.")
        if (
            isinstance(producto.precio, bool)
            or not isinstance(producto.precio, (int, float))
            or producto.precio < 0
        ):
            raise InventarioError("El precio debe ser un número mayor o igual a 0.")
        _validar_entero(producto.stock_minimo, "El stock mínimo", minimo=0)

        if producto.categoria_id is not None:
            ids = {c.id for c in self.repo.listar_categorias()}
            if producto.categoria_id not in ids:
                raise InventarioError("La categoría seleccionada no existe.")