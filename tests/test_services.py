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
        ({"sku": "A", "nombre": "X", "precio": float("nan")}, "precio"),
        ({"sku": "A", "nombre": "X", "precio": float("inf")}, "precio"),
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


@pytest.mark.parametrize("precio", [float("nan"), float("inf")])
def test_actualizar_rechaza_precio_no_finito(service, precio):
    p = service.crear_producto("MRT-001", "Martillo", 4990)
    p.precio = precio

    with pytest.raises(InventarioError, match="precio"):
        service.actualizar_producto(p)

    assert service.obtener_producto(p.id).precio == 4990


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


def test_renombrar_categoria(service):
    cat = service.crear_categoria("Pintura")
    service.crear_categoria("Clavos")

    service.renombrar_categoria(cat.id, " PINTURA ")  # cambiar solo mayúsculas es válido

    assert [c.nombre for c in service.listar_categorias()] == ["Clavos", "PINTURA"]


@pytest.mark.parametrize("nombre, mensaje", [("  ", "vacío"), ("clavos", "Ya existe")])
def test_renombrar_categoria_rechaza_nombres_invalidos(service, nombre, mensaje):
    cat = service.crear_categoria("Pintura")
    service.crear_categoria("Clavos")

    with pytest.raises(InventarioError, match=mensaje):
        service.renombrar_categoria(cat.id, nombre)


def test_renombrar_categoria_inexistente(service):
    with pytest.raises(InventarioError, match="no existe"):
        service.renombrar_categoria(999, "X")


# ---------------------------------------------------------------------------
# Resumen, historial y exportar a CSV
# ---------------------------------------------------------------------------
def test_resumen(service):
    service.crear_producto("A", "Martillo", precio=1000, stock_inicial=3, stock_minimo=5)
    service.crear_producto("B", "Clavos", precio=50, stock_inicial=10, stock_minimo=2)

    r = service.resumen()

    assert r.total_productos == 2
    assert r.total_unidades == 13
    assert r.valor_total == 3500
    assert r.productos_stock_bajo == 1


def test_historial_detallado_incluye_producto_y_respeta_limite(service):
    p = service.crear_producto("A", "Martillo", stock_inicial=3)
    service.registrar_salida(p.id, 1, "venta")

    historial = service.historial_detallado()
    assert [(m.tipo, prod.sku) for m, prod in historial] == [("salida", "A"), ("entrada", "A")]
    assert len(service.historial_detallado(limite=1)) == 1


def leer_csv(ruta):
    import csv

    with open(ruta, encoding="utf-8-sig", newline="") as archivo:
        return list(csv.reader(archivo, delimiter=";"))


def test_exportar_inventario_csv(service, tmp_path):
    cat = service.crear_categoria("Herramientas")
    service.crear_producto("A", "Martillo", precio=1234.5, stock_inicial=2, stock_minimo=5, categoria_id=cat.id)
    service.crear_producto("B", "Clavos", precio=50, stock_inicial=10)
    ruta = tmp_path / "inventario.csv"

    assert service.exportar_inventario_csv(ruta) == 2

    filas = leer_csv(ruta)
    assert filas[0][0] == "SKU"
    assert filas[1] == ["B", "Clavos", "", "50", "10", "0", "500", "OK"]
    assert filas[2] == ["A", "Martillo", "Herramientas", "1234,5", "2", "5", "2469", "Stock bajo"]


def test_exportar_movimientos_csv(service, tmp_path):
    p = service.crear_producto("A", "Martillo", stock_inicial=3)
    service.registrar_salida(p.id, 1, "venta")
    ruta = tmp_path / "movimientos.csv"

    assert service.exportar_movimientos_csv(ruta) == 2

    filas = leer_csv(ruta)
    assert filas[0] == ["Fecha", "SKU", "Producto", "Tipo", "Cantidad", "Nota"]
    assert filas[1][1:] == ["A", "Martillo", "salida", "1", "venta"]


def test_exportar_a_carpeta_inexistente_da_error_claro(service, tmp_path):
    with pytest.raises(InventarioError, match="No se pudo guardar"):
        service.exportar_inventario_csv(tmp_path / "no_existe" / "inventario.csv")
