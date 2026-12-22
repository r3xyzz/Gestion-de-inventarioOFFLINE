"""Tests del repositorio: comprueban que el SQL guarda y lee bien los datos."""

import sqlite3

import pytest

from app.models import Movimiento, Producto


def test_crear_y_obtener_producto(repo):
    creado = repo.crear_producto(Producto(sku="MRT-001", nombre="Martillo", precio=4990, stock=3))

    assert creado.id is not None
    leido = repo.obtener_producto(creado.id)
    assert leido.nombre == "Martillo"
    assert leido.stock == 3


def test_obtener_producto_inexistente_devuelve_none(repo):
    assert repo.obtener_producto(999) is None


def test_sku_duplicado_lanza_error(repo):
    repo.crear_producto(Producto(sku="MRT-001", nombre="Martillo"))

    with pytest.raises(sqlite3.IntegrityError):
        repo.crear_producto(Producto(sku="MRT-001", nombre="Otro"))


def test_buscar_por_nombre_o_sku(repo):
    repo.crear_producto(Producto(sku="MRT-001", nombre="Martillo"))
    repo.crear_producto(Producto(sku="DST-002", nombre="Destornillador"))

    assert [p.sku for p in repo.listar_productos("martillo")] == ["MRT-001"]
    assert [p.sku for p in repo.listar_productos("dst")] == ["DST-002"]
    assert len(repo.listar_productos()) == 2


def test_filtrar_por_categoria(repo):
    cat = repo.crear_categoria("Herramientas")
    repo.crear_producto(Producto(sku="MRT-001", nombre="Martillo", categoria_id=cat.id))
    repo.crear_producto(Producto(sku="CLV-003", nombre="Clavos"))

    resultado = repo.listar_productos(categoria_id=cat.id)
    assert [p.sku for p in resultado] == ["MRT-001"]


def test_listar_stock_bajo(repo):
    repo.crear_producto(Producto(sku="A", nombre="Poco", stock=2, stock_minimo=5))
    repo.crear_producto(Producto(sku="B", nombre="Suficiente", stock=50, stock_minimo=5))

    assert [p.sku for p in repo.listar_stock_bajo()] == ["A"]


def test_actualizar_producto_no_modifica_stock(repo):
    p = repo.crear_producto(Producto(sku="MRT-001", nombre="Martillo", stock=3))
    p.nombre = "Martillo grande"
    p.stock = 999

    assert repo.actualizar_producto(p) is True
    leido = repo.obtener_producto(p.id)
    assert leido.nombre == "Martillo grande"
    assert leido.stock == 3


def test_eliminar_producto(repo):
    p = repo.crear_producto(Producto(sku="MRT-001", nombre="Martillo"))

    assert repo.eliminar_producto(p.id) is True
    assert repo.obtener_producto(p.id) is None
    assert repo.eliminar_producto(p.id) is False


def test_eliminar_categoria_deja_productos_sin_categoria(repo):
    cat = repo.crear_categoria("Herramientas")
    p = repo.crear_producto(Producto(sku="MRT-001", nombre="Martillo", categoria_id=cat.id))

    repo.eliminar_categoria(cat.id)

    assert repo.obtener_producto(p.id).categoria_id is None


def test_registrar_movimiento_actualiza_stock(repo):
    p = repo.crear_producto(Producto(sku="MRT-001", nombre="Martillo", stock=3))

    mov = repo.registrar_movimiento(Movimiento(p.id, "entrada", 10, "compra"), nuevo_stock=13, nuevo_costo=None)

    assert mov.id is not None
    assert mov.fecha is not None
    assert repo.obtener_producto(p.id).stock == 13
    assert len(repo.listar_movimientos(p.id)) == 1


def test_movimiento_invalido_no_deja_cambios(repo):
    """Si el stock quedaría negativo, la transacción se deshace completa."""
    p = repo.crear_producto(Producto(sku="MRT-001", nombre="Martillo", stock=3))

    with pytest.raises(sqlite3.IntegrityError):
        repo.registrar_movimiento(Movimiento(p.id, "salida", 5), nuevo_stock=-2, nuevo_costo=None)

    assert repo.obtener_producto(p.id).stock == 3
    assert repo.listar_movimientos() == []


def test_eliminar_producto_borra_sus_movimientos(repo):
    p = repo.crear_producto(Producto(sku="MRT-001", nombre="Martillo"))
    repo.registrar_movimiento(Movimiento(p.id, "entrada", 5), nuevo_stock=5, nuevo_costo=None)

    repo.eliminar_producto(p.id)

    assert repo.listar_movimientos() == []