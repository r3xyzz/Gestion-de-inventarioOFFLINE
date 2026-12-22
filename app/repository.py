"""Acceso a datos: todas las consultas SQL del inventario viven aquí."""

from datetime import date
from typing import Optional

from app.models import Categoria, Ganancia, Movimiento, Producto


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

    def renombrar_categoria(self, categoria_id: int, nombre: str) -> bool:
        with self.conn:
            cur = self.conn.execute(
                "UPDATE categorias SET nombre = ? WHERE id = ?", (nombre, categoria_id)
            )
        return cur.rowcount > 0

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
                INSERT INTO productos (sku, nombre, categoria_id, precio, stock, stock_minimo, costo)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    producto.sku,
                    producto.nombre,
                    producto.categoria_id,
                    producto.precio,
                    producto.stock,
                    producto.stock_minimo,
                    producto.costo,
                ),
            )
        producto.id = cur.lastrowid
        return producto

    def importar_productos(self, filas: list[tuple[Producto, str]]) -> None:
        """Crea muchos productos en UNA sola transacción: o entran todos, o ninguno.

        Cada fila es (producto, nombre de categoría). Las categorías que no
        existen se crean, y el stock queda registrado como una entrada.
        """
        categorias = {c.nombre.lower(): c.id for c in self.listar_categorias()}
        with self.conn:
            for producto, categoria in filas:
                categoria_id = None
                if categoria:
                    categoria_id = categorias.get(categoria.lower())
                    if categoria_id is None:
                        categoria_id = self.conn.execute(
                            "INSERT INTO categorias (nombre) VALUES (?)", (categoria,)
                        ).lastrowid
                        categorias[categoria.lower()] = categoria_id
                producto_id = self.conn.execute(
                    """
                    INSERT INTO productos (sku, nombre, categoria_id, precio, stock, stock_minimo, costo)
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        producto.sku,
                        producto.nombre,
                        categoria_id,
                        producto.precio,
                        producto.stock,
                        producto.stock_minimo,
                        producto.costo,
                    ),
                ).lastrowid
                if producto.stock > 0:
                    self.conn.execute(
                        "INSERT INTO movimientos (producto_id, tipo, cantidad, nota, costo_unitario)"
                        " VALUES (?, ?, ?, ?, ?)",
                        (producto_id, "entrada", producto.stock, "Stock inicial", producto.costo),
                    )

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
        params: list[str | int] = [patron, patron]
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
                SET sku = ?, nombre = ?, categoria_id = ?, precio = ?, stock_minimo = ?,
                    costo = ?
                WHERE id = ?
                """,
                (
                    producto.sku,
                    producto.nombre,
                    producto.categoria_id,
                    producto.precio,
                    producto.stock_minimo,
                    producto.costo,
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
    def registrar_movimiento(
        self, movimiento: Movimiento, nuevo_stock: int, nuevo_costo: Optional[float]
    ) -> Movimiento:
        """Guarda el movimiento y actualiza stock y costo en UNA sola transacción:
        o se hace todo, o nada."""
        with self.conn:
            cur = self.conn.execute(
                """
                INSERT INTO movimientos
                    (producto_id, tipo, cantidad, nota, costo_unitario, precio_unitario)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    movimiento.producto_id,
                    movimiento.tipo,
                    movimiento.cantidad,
                    movimiento.nota,
                    movimiento.costo_unitario,
                    movimiento.precio_unitario,
                ),
            )
            self.conn.execute(
                "UPDATE productos SET stock = ?, costo = ? WHERE id = ?",
                (nuevo_stock, nuevo_costo, movimiento.producto_id),
            )
        fila = self.conn.execute(
            "SELECT * FROM movimientos WHERE id = ?", (cur.lastrowid,)
        ).fetchone()
        return Movimiento.from_row(fila)

    def listar_movimientos(
        self,
        producto_id: Optional[int] = None,
        tipo: Optional[str] = None,
        desde: Optional[date] = None,
        hasta: Optional[date] = None,
    ) -> list[Movimiento]:
        """Historial de movimientos, del más reciente al más antiguo.
        Las fechas `desde` y `hasta` están incluidas."""
        filtros = [
            ("producto_id = ?", producto_id),
            ("tipo = ?", tipo),
            ("date(fecha) >= ?", desde.isoformat() if desde else None),
            ("date(fecha) <= ?", hasta.isoformat() if hasta else None),
        ]
        activos = [(condicion, valor) for condicion, valor in filtros if valor is not None]
        sql = "SELECT * FROM movimientos"
        if activos:
            sql += " WHERE " + " AND ".join(condicion for condicion, _ in activos)
        params = [valor for _, valor in activos]
        sql += " ORDER BY fecha DESC, id DESC"
        return [Movimiento.from_row(fila) for fila in self.conn.execute(sql, params)]

    def ganancias_por_producto(
        self, desde: Optional[date] = None, hasta: Optional[date] = None
    ) -> list[Ganancia]:
        """Suma las ventas de cada producto. Una venta es una salida con precio:
        las mermas y los ajustes por conteo no lo tienen."""
        filas = self.conn.execute(
            """
            SELECT p.sku, p.nombre,
                   SUM(m.cantidad) AS unidades,
                   SUM(m.cantidad * m.precio_unitario) AS ventas,
                   SUM(CASE WHEN m.costo_unitario IS NULL THEN m.cantidad ELSE 0 END)
                       AS unidades_sin_costo,
                   SUM(CASE WHEN m.costo_unitario IS NULL THEN 0
                            ELSE m.cantidad * m.precio_unitario END) AS ventas_con_costo,
                   SUM(m.cantidad * COALESCE(m.costo_unitario, 0)) AS costo
            FROM movimientos m JOIN productos p ON p.id = m.producto_id
            WHERE m.tipo = 'salida' AND m.precio_unitario IS NOT NULL
              AND (:desde IS NULL OR date(m.fecha) >= :desde)
              AND (:hasta IS NULL OR date(m.fecha) <= :hasta)
            GROUP BY p.id
            ORDER BY ventas DESC
            """,
            {
                "desde": desde.isoformat() if desde else None,
                "hasta": hasta.isoformat() if hasta else None,
            },
        )
        return [Ganancia.from_row(fila) for fila in filas]
