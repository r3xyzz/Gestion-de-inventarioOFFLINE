"""Acceso a datos: todas las consultas SQL del inventario viven aquí."""

from typing import Optional

from app.models import Categoria, Movimiento, Producto


class InventarioRepository:
    """Guarda, busca, edita y borra datos en SQLite.

    Recibe una conexión ya abierta (de database.get_connection).
    Así los tests pueden pasarle una base de datos temporal.
    """

    def __init__(self, conn):
        self.conn = conn

    # ------------------------------------------------------------------
    # Categorías
    # ------------------------------------------------------------------
    def crear_categoria(self, nombre: str) -> Categoria:
        nombre = nombre.strip()
        with self.conn:
            cur = self.conn.execute(
                "INSERT INTO categorias (nombre) VALUES (?)", (nombre,)
            )
        return Categoria(nombre=nombre, id=cur.lastrowid)

    def listar_categorias(self) -> list[Categoria]:
        filas = self.conn.execute("SELECT * FROM categorias ORDER BY nombre")
        return [Categoria.from_row(fila) for fila in filas]

    def eliminar_categoria(self, categoria_id: int) -> bool:
        with self.conn:
            cur = self.conn.execute(
                "DELETE FROM categorias WHERE id = ?", (categoria_id,)
            )
        return cur.rowcount > 0

    # ------------------------------------------------------------------
    # Productos
    # ------------------------------------------------------------------
    def crear_producto(self, producto: Producto) -> Producto:
        with self.conn:
            cur = self.conn.execute(
                """
                INSERT INTO productos (sku, nombre, categoria_id, precio, stock, stock_minimo)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    producto.sku,
                    producto.nombre,
                    producto.categoria_id,
                    producto.precio,
                    producto.stock,
                    producto.stock_minimo,
                ),
            )
        producto.id = cur.lastrowid
        return producto

    def obtener_producto(self, producto_id: int) -> Optional[Producto]:
        fila = self.conn.execute(
            "SELECT * FROM productos WHERE id = ?", (producto_id,)
        ).fetchone()
        return Producto.from_row(fila) if fila else None

    def obtener_por_sku(self, sku: str) -> Optional[Producto]:
        fila = self.conn.execute(
            "SELECT * FROM productos WHERE sku = ?", (sku,)
        ).fetchone()
        return Producto.from_row(fila) if fila else None

    def listar_productos(
        self, busqueda: str = "", categoria_id: Optional[int] = None
    ) -> list[Producto]:
        """Lista productos, filtrando por texto (nombre o SKU) y/o categoría."""
        patron = f"%{busqueda.strip()}%"
        sql = "SELECT * FROM productos WHERE (nombre LIKE ? OR sku LIKE ?)"
        params = [patron, patron]
        if categoria_id is not None:
            sql += " AND categoria_id = ?"
            params.append(categoria_id)
        sql += " ORDER BY nombre"
        return [Producto.from_row(fila) for fila in self.conn.execute(sql, params)]

    def listar_stock_bajo(self) -> list[Producto]:
        filas = self.conn.execute(
            "SELECT * FROM productos WHERE stock <= stock_minimo ORDER BY stock"
        )
        return [Producto.from_row(fila) for fila in filas]

    def actualizar_producto(self, producto: Producto) -> bool:
        """Edita los datos del producto. El stock NO se toca aquí:
        solo cambia a través de movimientos (entradas/salidas)."""
        if producto.id is None:
            raise ValueError("El producto no tiene id: guárdalo primero.")
        with self.conn:
            cur = self.conn.execute(
                """
                UPDATE productos
                SET sku = ?, nombre = ?, categoria_id = ?, precio = ?, stock_minimo = ?
                WHERE id = ?
                """,
                (
                    producto.sku,
                    producto.nombre,
                    producto.categoria_id,
                    producto.precio,
                    producto.stock_minimo,
                    producto.id,
                ),
            )
        return cur.rowcount > 0

    def eliminar_producto(self, producto_id: int) -> bool:
        with self.conn:
            cur = self.conn.execute(
                "DELETE FROM productos WHERE id = ?", (producto_id,)
            )
        return cur.rowcount > 0

    # ------------------------------------------------------------------
    # Movimientos
    # ------------------------------------------------------------------
    def registrar_movimiento(self, movimiento: Movimiento, nuevo_stock: int) -> Movimiento:
        """Guarda el movimiento y actualiza el stock en UNA sola transacción:
        o se hacen las dos cosas, o ninguna."""
        with self.conn:
            cur = self.conn.execute(
                "INSERT INTO movimientos (producto_id, tipo, cantidad, nota) VALUES (?, ?, ?, ?)",
                (movimiento.producto_id, movimiento.tipo, movimiento.cantidad, movimiento.nota),
            )
            self.conn.execute(
                "UPDATE productos SET stock = ? WHERE id = ?",
                (nuevo_stock, movimiento.producto_id),
            )
        fila = self.conn.execute(
            "SELECT * FROM movimientos WHERE id = ?", (cur.lastrowid,)
        ).fetchone()
        return Movimiento.from_row(fila)

    def listar_movimientos(self, producto_id: Optional[int] = None) -> list[Movimiento]:
        """Historial de movimientos, del más reciente al más antiguo."""
        sql = "SELECT * FROM movimientos"
        params = []
        if producto_id is not None:
            sql += " WHERE producto_id = ?"
            params.append(producto_id)
        sql += " ORDER BY fecha DESC, id DESC"
        return [Movimiento.from_row(fila) for fila in self.conn.execute(sql, params)]