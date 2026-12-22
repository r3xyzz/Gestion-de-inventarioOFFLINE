"""Tests de costos, ventas y ganancias."""

from datetime import date

import pytest

from app.services import InventarioError


def test_costo_promedio_ponderado(service):
    p = service.crear_producto("A", "Martillo", stock_inicial=10, costo=100)

    service.registrar_entrada(p.id, 10, costo=200)
    assert service.obtener_producto(p.id).costo == 150

    service.registrar_entrada(p.id, 5)  # sin costo: se mantiene
    assert service.obtener_producto(p.id).costo == 150


def test_primer_costo_conocido_no_se_promedia(service):
    """Un producto sin costo no vale 0: promediarlo daría un costo falso."""
    p = service.crear_producto("A", "Martillo", stock_inicial=10)
    assert p.costo is None

    service.registrar_entrada(p.id, 10, costo=200)

    assert service.obtener_producto(p.id).costo == 200


def test_las_salidas_y_ajustes_no_cambian_el_costo(service):
    p = service.crear_producto("A", "Martillo", stock_inicial=10, costo=100)

    service.registrar_salida(p.id, 2, precio=300)
    service.ajustar_stock(p.id, 20)

    assert service.obtener_producto(p.id).costo == 100


def test_ganancias(service):
    a = service.crear_producto("A", "Martillo", stock_inicial=10, costo=100)
    b = service.crear_producto("B", "Clavos", stock_inicial=10, costo=50)
    service.registrar_salida(a.id, 3, precio=250)
    service.registrar_salida(b.id, 1, precio=40)  # venta con pérdida

    total, detalle = service.ganancias()

    assert [(g.sku, g.ventas, g.costo, g.ganancia) for g in detalle] == [
        ("A", 750, 300, 450),
        ("B", 40, 50, -10),
    ]
    assert (total.unidades, total.ventas, total.ganancia) == (4, 790, 440)
    assert detalle[0].margen == 60


def test_las_ventas_conservan_el_costo_del_momento(service):
    p = service.crear_producto("A", "Martillo", stock_inicial=10, costo=100)
    service.registrar_salida(p.id, 1, precio=250)

    service.registrar_entrada(p.id, 10, costo=900)

    assert service.ganancias()[0].ganancia == 150


def test_mermas_y_ajustes_no_son_ventas(service):
    p = service.crear_producto("A", "Martillo", 500, stock_inicial=10, costo=100)
    service.registrar_salida(p.id, 1, "se rompió")
    service.ajustar_stock(p.id, 5)

    total, detalle = service.ganancias()

    assert detalle == []
    assert (total.ventas, total.ganancia, total.margen) == (0, None, None)


def test_venta_sin_costo_no_infla_la_ganancia(service):
    p = service.crear_producto("A", "Martillo", stock_inicial=10)
    service.registrar_salida(p.id, 2, precio=100)
    assert service.ganancias()[0].ganancia is None

    service.registrar_entrada(p.id, 1, costo=60)
    service.registrar_salida(p.id, 1, precio=100)
    total, _ = service.ganancias()

    assert (total.ventas, total.unidades_sin_costo) == (300, 2)
    assert (total.ganancia, total.margen) == (40, 40)


@pytest.mark.parametrize(
    "desde, hasta, unidades",
    [(None, None, 3), (date(2026, 1, 31), None, 3), (date(2026, 2, 1), None, 2), (None, date(2026, 1, 31), 1)],
)
def test_ganancias_por_periodo(service, conn, desde, hasta, unidades):
    p = service.crear_producto("A", "Martillo", stock_inicial=10, costo=1)
    for cantidad, fecha in [(1, "2026-01-31 23:59:59"), (2, "2026-02-01 00:00:00")]:
        m = service.registrar_salida(p.id, cantidad, precio=5)
        conn.execute("UPDATE movimientos SET fecha = ? WHERE id = ?", (fecha, m.id))
    conn.commit()

    assert service.ganancias(desde, hasta)[0].unidades == unidades


def test_ganancias_rechaza_fechas_al_reves(service):
    with pytest.raises(InventarioError, match="desde"):
        service.ganancias(date(2026, 2, 1), date(2026, 1, 1))


@pytest.mark.parametrize("valor", [-1, float("nan"), "x"])
def test_rechaza_costos_y_precios_invalidos(service, valor):
    p = service.crear_producto("A", "Martillo", stock_inicial=5)

    with pytest.raises(InventarioError, match="costo"):
        service.registrar_entrada(p.id, 1, costo=valor)
    with pytest.raises(InventarioError, match="precio"):
        service.registrar_salida(p.id, 1, precio=valor)
    assert service.obtener_producto(p.id).stock == 5


def test_el_costo_se_exporta_e_importa(service, tmp_path):
    p = service.crear_producto("A", "Martillo", 990, 4, costo=333.33)
    service.crear_producto("B", "Clavos")
    ruta = tmp_path / "inv.csv"
    service.exportar_inventario_csv(ruta)
    for producto in service.buscar_productos():
        service.eliminar_producto(producto.id)

    service.importar_productos_csv(ruta)

    assert [(p.sku, p.costo) for p in service.buscar_productos()] == [("B", None), ("A", 333.33)]
    assert service.historial()[0].costo_unitario == 333.33
