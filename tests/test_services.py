"""Tests del servicio: comprueban las reglas de negocio del inventario."""

import pytest

from app.services import InventarioError


# ---------------------------------------------------------------------------
# Productos
# ---------------------------------------------------------------------------
def test_crear_producto_limpia_sku_y_nombre(service):
    p = service.crear_producto("  mrt-001 ", "  Martillo  ", 4990)

    assert p.sku == "MRT-001"
    assert p.nombre == "Martillo"


def test_stock_inicial_queda_en_historial(service):
    p = service.crear_producto("MRT-001", "Martillo", 4990, stock_inicial=3)

    assert service.obtener_producto(p.id).stock == 3
    historial = service.historial(p.id)
    assert len(historial) == 1
    assert historial[0].tipo == "entrada"
    assert historial[0].nota == "Stock inicial"


def test_sin_stock_inicial_no_crea_movimiento(service):
    p = service.crear_producto("MRT-001", "Martillo")

    assert service.historial(p.id) == []


def test_no_permite_sku_duplicado(service):
    service.crear_producto("MRT-001", "Martillo")

    with pytest.raises(InventarioError, match="SKU"):
        service.crear_producto("mrt-001", "Otro martillo")


@pytest.mark.parametrize(
    "datos, mensaje",
    [
        ({"sku": "", "nombre": "Martillo"}, "SKU"),
        ({"sku": "A", "nombre": "   "}, "nombre"),
        ({"sku": "A", "nombre": "X", "precio": -1}, "precio"),
        ({"sku": "A", "nombre": "X", "precio": "gratis"}, "precio"),
        ({"sku": "A", "nombre": "X", "stock_minimo": -3}, "stock mínimo"),
        ({"sku": "A", "nombre": "X", "stock_inicial": 2.5}, "stock inicial"),
        ({"sku": "A", "nombre": "X", "categoria_id": 999}, "categoría"),
    ],
)
def test_crear_producto_rechaza_datos_invalidos(service, datos, mensaje):
    with pytest.raises(InventarioError, match=mensaje):
        service.crear_producto(**datos)


def test_actualizar_producto(service):
    p = service.crear_producto("MRT-001", "Martillo", 4990)
    p.nombre = "Martillo grande"
    p.precio = 5990

    actualizado = service.actualizar_producto(p)

    assert actualizado.nombre == "Martillo grande"
    assert actualizado.precio == 5990


def test_actualizar_no_permite_sku_de_otro_producto(service):
    service.crear_producto("MRT-001", "Martillo")
    otro = service.crear_producto("DST-002", "Destornillador")
    otro.sku = "MRT-001"

    with pytest.raises(InventarioError, match="SKU"):
        service.actualizar_producto(otro)


def test_eliminar_producto_inexistente(service):
    with pytest.raises(InventarioError, match="no existe"):
        service.eliminar_producto(999)


# ---------------------------------------------------------------------------
# Movimientos
# ---------------------------------------------------------------------------
def test_entrada_suma_stock(service):
    p = service.crear_producto("MRT-001", "Martillo", stock_inicial=3)

    service.registrar_entrada(p.id, 10, "compra")

    assert service.obtener_producto(p.id).stock == 13


def test_salida_resta_stock(service):
    p = service.crear_producto("MRT-001", "Martillo", stock_inicial=10)

    service.registrar_salida(p.id, 4, "venta")

    assert service.obtener_producto(p.id).stock == 6


def test_salida_puede_dejar_stock_en_cero(service):
    p = service.crear_producto("MRT-001", "Martillo", stock_inicial=5)

    service.registrar_salida(p.id, 5)

    assert service.obtener_producto(p.id).stock == 0


def test_no_permite_sacar_mas_de_lo_que_hay(service):
    p = service.crear_producto("MRT-001", "Martillo", stock_inicial=3)

    with pytest.raises(InventarioError, match="Stock insuficiente"):
        service.registrar_salida(p.id, 100)

    assert service.obtener_producto(p.id).stock == 3


@pytest.mark.parametrize("cantidad", [0, -5, 1.5, "diez"])
def test_cantidad_invalida(service, cantidad):
    p = service.crear_producto("MRT-001", "Martillo", stock_inicial=3)

    with pytest.raises(InventarioError, match="cantidad"):
        service.registrar_entrada(p.id, cantidad)


def test_movimiento_de_producto_inexistente(service):
    with pytest.raises(InventarioError, match="no existe"):
        service.registrar_entrada(999, 1)


def test_nota_vacia_se_guarda_como_none(service):
    p = service.crear_producto("MRT-001", "Martillo")

    mov = service.registrar_entrada(p.id, 1, "   ")

    assert mov.nota is None


# ---------------------------------------------------------------------------
# Categorías y reportes
# ---------------------------------------------------------------------------
def test_no_permite_categoria_duplicada(service):
    service.crear_categoria("Herramientas")

    with pytest.raises(InventarioError, match="Ya existe"):
        service.crear_categoria("  herramientas ")


def test_no_permite_categoria_vacia(service):
    with pytest.raises(InventarioError, match="vacío"):
        service.crear_categoria("   ")


def test_productos_stock_bajo(service):
    service.crear_producto("A", "Poco", stock_inicial=2, stock_minimo=5)
    service.crear_producto("B", "Suficiente", stock_inicial=50, stock_minimo=5)

    assert [p.sku for p in service.productos_stock_bajo()] == ["A"]


def test_valor_total_inventario(service):
    service.crear_producto("A", "Martillo", precio=1000, stock_inicial=3)
    service.crear_producto("B", "Clavos", precio=50, stock_inicial=10)

    assert service.valor_total_inventario() == 3 * 1000 + 10 * 50