"""Reglas de negocio del inventario.

La interfaz gráfica habla SOLO con este archivo, nunca con el repositorio.
Aquí se valida todo antes de guardar y se traducen los errores
a mensajes claros para el usuario.
"""

import csv
import math
import sqlite3
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Optional

from app import backup, importador
from app.models import Categoria, Ganancia, Movimiento, Producto
from app.database import DB_PATH
from app.repository import InventarioRepository

CARPETA_RESPALDOS = DB_PATH.parent / "respaldos"
NOTA_AJUSTE = "Ajuste por conteo"


class InventarioError(Exception):
    """Error de negocio con un mensaje listo para mostrar al usuario."""


@dataclass
class Resumen:
    """Cifras generales del inventario para la pestaña de reportes."""

    total_productos: int
    total_unidades: int
    valor_total: float
    productos_stock_bajo: int


@dataclass(frozen=True)
class FiltroMovimientos:
    """Qué movimientos mostrar. None = sin filtrar. Las fechas están incluidas."""

    tipo: Optional[str] = None
    desde: Optional[date] = None
    hasta: Optional[date] = None

    def __post_init__(self):
        if self.desde and self.hasta and self.desde > self.hasta:
            raise InventarioError("La fecha 'desde' no puede ser posterior a la fecha 'hasta'.")


SIN_FILTRO = FiltroMovimientos()


@dataclass
class ResultadoImportacion:
    creados: int
    omitidos: list[str]  # SKU que ya existían: no se modifican
    columnas_ignoradas: list[str]


class ImportacionError(InventarioError):
    """El CSV tiene filas con errores. No se importó nada."""

    def __init__(self, errores: list[str]):
        self.errores = errores
        super().__init__("\n".join(errores))


def _numero_csv(valor: Optional[float]) -> str:
    """Formato que Excel en español entiende: 4990 -> '4990' | 1234.5 -> '1234,5' | None -> ''."""
    if valor is None:
        return ""
    if float(valor).is_integer():
        return str(int(valor))
    return str(valor).replace(".", ",")


def _validar_dinero(valor, campo: str) -> None:
    if (
        isinstance(valor, bool)
        or not isinstance(valor, (int, float))
        or not math.isfinite(valor)  # descarta nan e inf
        or valor < 0
    ):
        raise InventarioError(f"{campo} debe ser un número mayor o igual a 0.")


def _validar_entero(valor, campo: str, minimo: int) -> None:
    # bool es subclase de int en Python, por eso se descarta aparte
    if isinstance(valor, bool) or not isinstance(valor, int) or valor < minimo:
        raise InventarioError(f"{campo} debe ser un número entero mayor o igual a {minimo}.")


class InventarioService:
    def __init__(self, repo: InventarioRepository, carpeta_respaldos: str | Path = CARPETA_RESPALDOS):
        self.repo = repo
        self.carpeta_respaldos = Path(carpeta_respaldos)

    # ------------------------------------------------------------------
    # Categorías
    # ------------------------------------------------------------------
    def crear_categoria(self, nombre: str) -> Categoria:
        return self.repo.crear_categoria(self._validar_nombre_categoria(nombre))

    def renombrar_categoria(self, categoria_id: int, nombre: str) -> None:
        nombre = self._validar_nombre_categoria(nombre, ignorar_id=categoria_id)
        if not self.repo.renombrar_categoria(categoria_id, nombre):
            raise InventarioError("La categoría no existe.")

    def _validar_nombre_categoria(self, nombre: str, ignorar_id: Optional[int] = None) -> str:
        nombre = (nombre or "").strip()
        if not nombre:
            raise InventarioError("El nombre de la categoría no puede estar vacío.")
        for c in self.repo.listar_categorias():
            if c.id != ignorar_id and c.nombre.lower() == nombre.lower():
                raise InventarioError(f"Ya existe la categoría '{nombre}'.")
        return nombre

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
        costo: Optional[float] = None,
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
            costo=costo,
        )
        self._normalizar_y_validar(producto)
        _validar_entero(stock_inicial, "El stock inicial", minimo=0)

        if self.repo.obtener_por_sku(producto.sku):
            raise InventarioError(f"Ya existe un producto con el SKU '{producto.sku}'.")

        producto = self.repo.crear_producto(producto)
        if stock_inicial > 0:
            self.registrar_entrada(producto.id_guardado, stock_inicial, "Stock inicial")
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
    def registrar_entrada(
        self, producto_id: int, cantidad: int, nota: str = "", costo: Optional[float] = None
    ) -> Movimiento:
        """Suma stock. Si se indica el costo por unidad, actualiza el costo promedio."""
        return self._registrar_movimiento(producto_id, "entrada", cantidad, nota, costo=costo)

    def registrar_salida(
        self, producto_id: int, cantidad: int, nota: str = "", precio: Optional[float] = None
    ) -> Movimiento:
        """Resta stock. Con precio por unidad es una venta; sin precio, una merma o uso interno."""
        return self._registrar_movimiento(producto_id, "salida", cantidad, nota, precio=precio)

    def ajustar_stock(self, producto_id: int, stock_real: int, nota: str = "") -> Optional[Movimiento]:
        """Deja el stock igual a lo contado, registrando la diferencia como
        entrada o salida. Devuelve None si el stock ya coincidía."""
        producto = self.obtener_producto(producto_id)
        _validar_entero(stock_real, "El stock contado", minimo=0)
        diferencia = stock_real - producto.stock
        if diferencia == 0:
            return None
        nota = (nota or "").strip()
        return self._registrar_movimiento(
            producto_id,
            "entrada" if diferencia > 0 else "salida",
            abs(diferencia),
            f"{NOTA_AJUSTE}: {nota}" if nota else NOTA_AJUSTE,
        )

    def historial(self, producto_id: Optional[int] = None) -> list[Movimiento]:
        return self.repo.listar_movimientos(producto_id)

    # ------------------------------------------------------------------
    # Reportes
    # ------------------------------------------------------------------
    def productos_stock_bajo(self) -> list[Producto]:
        return self.repo.listar_stock_bajo()

    def valor_total_inventario(self) -> float:
        return sum(p.valor_total for p in self.repo.listar_productos())

    def resumen(self) -> Resumen:
        productos = self.repo.listar_productos()
        return Resumen(
            total_productos=len(productos),
            total_unidades=sum(p.stock for p in productos),
            valor_total=sum(p.valor_total for p in productos),
            productos_stock_bajo=sum(p.stock_bajo for p in productos),
        )

    def historial_detallado(
        self, limite: Optional[int] = None, filtro: FiltroMovimientos = SIN_FILTRO
    ) -> list[tuple[Movimiento, Producto]]:
        """Movimientos (del más reciente al más antiguo) junto a su producto."""
        productos = {p.id: p for p in self.repo.listar_productos()}
        movimientos = self.repo.listar_movimientos(
            tipo=filtro.tipo, desde=filtro.desde, hasta=filtro.hasta
        )[:limite]
        return [(m, productos[m.producto_id]) for m in movimientos]

    def ganancias(
        self, desde: Optional[date] = None, hasta: Optional[date] = None
    ) -> tuple[Ganancia, list[Ganancia]]:
        """Devuelve (total, detalle por producto) de las ventas del período."""
        FiltroMovimientos(desde=desde, hasta=hasta)  # valida el orden de las fechas
        detalle = self.repo.ganancias_por_producto(desde, hasta)
        total = Ganancia(
            unidades=sum(g.unidades for g in detalle),
            ventas=sum(g.ventas for g in detalle),
            unidades_sin_costo=sum(g.unidades_sin_costo for g in detalle),
            ventas_con_costo=sum(g.ventas_con_costo for g in detalle),
            costo=sum(g.costo for g in detalle),
        )
        return total, detalle

    # ------------------------------------------------------------------
    # Exportar a CSV (se abre directo en Excel)
    # ------------------------------------------------------------------
    def exportar_inventario_csv(self, ruta: str | Path) -> int:
        """Guarda todos los productos en un CSV. Devuelve cuántas filas escribió."""
        categorias = {c.id: c.nombre for c in self.repo.listar_categorias()}
        productos = self.repo.listar_productos()
        filas = [
            [
                p.sku,
                p.nombre,
                categorias.get(p.categoria_id, ""),
                _numero_csv(p.precio),
                _numero_csv(p.costo),
                p.stock,
                p.stock_minimo,
                _numero_csv(p.valor_total),
                "Stock bajo" if p.stock_bajo else "OK",
            ]
            for p in productos
        ]
        encabezado = ["SKU", "Nombre", "Categoría", "Precio", "Costo", "Stock", "Stock mínimo", "Valor total", "Estado"]
        self._escribir_csv(ruta, encabezado, filas)
        return len(filas)

    def exportar_movimientos_csv(
        self, ruta: str | Path, filtro: FiltroMovimientos = SIN_FILTRO
    ) -> int:
        """Guarda el historial de movimientos en un CSV. Devuelve cuántas filas escribió."""
        filas = [
            [
                m.fecha,
                p.sku,
                p.nombre,
                m.tipo,
                m.cantidad,
                _numero_csv(m.costo_unitario),
                _numero_csv(m.precio_unitario),
                m.nota or "",
            ]
            for m, p in self.historial_detallado(filtro=filtro)
        ]
        encabezado = ["Fecha", "SKU", "Producto", "Tipo", "Cantidad", "Costo unitario", "Precio de venta", "Nota"]
        self._escribir_csv(ruta, encabezado, filas)
        return len(filas)

    @staticmethod
    def _escribir_csv(ruta: str | Path, encabezado: list, filas: list) -> None:
        # utf-8-sig: Excel reconoce los acentos | ";" : separador de Excel en español
        try:
            with open(ruta, "w", newline="", encoding="utf-8-sig") as archivo:
                escritor = csv.writer(archivo, delimiter=";")
                escritor.writerow(encabezado)
                escritor.writerows(filas)
        except OSError as e:
            raise InventarioError(f"No se pudo guardar el archivo: {e.strerror}") from None

    # ------------------------------------------------------------------
    # Importar desde CSV
    # ------------------------------------------------------------------
    def importar_productos_csv(self, ruta: str | Path) -> ResultadoImportacion:
        """Crea los productos de un CSV con el mismo formato que se exporta.

        Los SKU que ya existen se omiten sin cambiarlos. Si alguna fila tiene
        errores no se importa nada, para no dejar el inventario a medias.
        """
        try:
            filas, ignoradas = importador.leer_csv(ruta)
        except OSError as e:
            raise InventarioError(f"No se pudo leer el archivo: {e.strerror}") from None
        except importador.CsvError as e:
            raise InventarioError(str(e)) from None

        existentes = {p.sku for p in self.repo.listar_productos()}
        vistos: dict[str, int] = {}
        nuevos, omitidos, errores = [], [], []
        for fila in filas:
            try:
                producto = self._producto_desde_csv(fila)
                if producto.sku in vistos:
                    raise InventarioError(
                        f"el SKU '{producto.sku}' está repetido (línea {vistos[producto.sku]})"
                    )
            except (ValueError, InventarioError) as e:
                errores.append(f"Línea {fila.linea}: {e}")
                continue
            vistos[producto.sku] = fila.linea
            if producto.sku in existentes:
                omitidos.append(producto.sku)
            else:
                nuevos.append((producto, fila.datos.get("categoria", "")))

        if errores:
            raise ImportacionError(errores)
        self.repo.importar_productos(nuevos)
        return ResultadoImportacion(len(nuevos), omitidos, ignoradas)

    def _producto_desde_csv(self, fila: importador.FilaCsv) -> Producto:
        if fila.sobran_datos:
            raise ValueError("tiene más datos que columnas (¿falta poner comillas a un texto o precio?)")
        datos = fila.datos
        producto = Producto(
            sku=importador.leer_sku(datos.get("sku", "")),
            nombre=datos.get("nombre", ""),
            precio=importador.leer_precio(datos.get("precio", "")),
            costo=importador.leer_precio(datos["costo"], "el costo") if datos.get("costo") else None,
            stock=importador.leer_entero(datos.get("stock", ""), "el stock"),
            stock_minimo=importador.leer_entero(datos.get("stock_minimo", ""), "el stock mínimo"),
        )
        self._normalizar_y_validar(producto)
        return producto

    # ------------------------------------------------------------------
    # Copias de seguridad
    # ------------------------------------------------------------------
    def respaldar(self, ruta: str | Path) -> Path:
        return self._con_respaldo(backup.crear_respaldo, ruta)

    def respaldo_automatico(self) -> Optional[Path]:
        """Copia del día. Devuelve None si ya existe o si no hay datos."""
        return self._con_respaldo(backup.respaldo_automatico, self.carpeta_respaldos)

    def restaurar(self, ruta: str | Path) -> Path:
        """Reemplaza todos los datos. Devuelve la copia de los datos anteriores."""
        return self._con_respaldo(backup.restaurar_respaldo, ruta, self.carpeta_respaldos)

    def _con_respaldo(self, funcion, *args):
        """Ejecuta una función de backup traduciendo sus errores."""
        try:
            return funcion(self.repo.conn, *args)
        except backup.RespaldoError as e:
            raise InventarioError(str(e)) from None
        except (OSError, sqlite3.Error) as e:
            raise InventarioError(f"Falló la copia de seguridad: {e}") from None

    # ------------------------------------------------------------------
    # Ayudantes internos (el _ indica que son de uso interno)
    # ------------------------------------------------------------------
    def _registrar_movimiento(
        self,
        producto_id: int,
        tipo: str,
        cantidad: int,
        nota: str,
        costo: Optional[float] = None,
        precio: Optional[float] = None,
    ) -> Movimiento:
        producto = self.obtener_producto(producto_id)
        _validar_entero(cantidad, "La cantidad", minimo=1)
        if costo is not None:
            _validar_dinero(costo, "El costo")
        if precio is not None:
            _validar_dinero(precio, "El precio de venta")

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
            costo_unitario=producto.costo if costo is None else costo,
            precio_unitario=precio,
        )
        nuevo_costo = self._costo_promedio(producto, cantidad, costo)
        return self.repo.registrar_movimiento(movimiento, nuevo_stock, nuevo_costo)

    @staticmethod
    def _costo_promedio(producto: Producto, cantidad: int, costo: Optional[float]) -> Optional[float]:
        """Promedio ponderado: 10 unidades a $100 más 10 a $200 dan $150 por unidad."""
        if costo is None:
            return producto.costo
        if producto.costo is None:
            return costo
        total = producto.stock * producto.costo + cantidad * costo
        return round(total / (producto.stock + cantidad), 2)

    def _normalizar_y_validar(self, producto: Producto) -> None:
        """Limpia los textos y revisa que los datos tengan sentido."""
        producto.sku = (producto.sku or "").strip().upper()
        producto.nombre = (producto.nombre or "").strip()

        if not producto.sku:
            raise InventarioError("El SKU no puede estar vacío.")
        if not producto.nombre:
            raise InventarioError("El nombre no puede estar vacío.")
        _validar_dinero(producto.precio, "El precio")
        if producto.costo is not None:
            _validar_dinero(producto.costo, "El costo")
        _validar_entero(producto.stock_minimo, "El stock mínimo", minimo=0)

        if producto.categoria_id is not None:
            ids = {c.id for c in self.repo.listar_categorias()}
            if producto.categoria_id not in ids:
                raise InventarioError("La categoría seleccionada no existe.")