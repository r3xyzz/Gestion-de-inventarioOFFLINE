"""Tests de la migración de bases creadas con versiones anteriores."""

import sqlite3

import pytest

from app.backup import traer_base_antigua
from app.database import get_connection, init_db
from app.repository import InventarioRepository
from app.services import InventarioService

ESQUEMA_ANTIGUO = """
CREATE TABLE categorias (id INTEGER PRIMARY KEY AUTOINCREMENT, nombre TEXT NOT NULL UNIQUE);
CREATE TABLE productos (
    id INTEGER PRIMARY KEY AUTOINCREMENT, sku TEXT NOT NULL UNIQUE, nombre TEXT NOT NULL,
    categoria_id INTEGER REFERENCES categorias(id) ON DELETE SET NULL,
    precio REAL NOT NULL DEFAULT 0 CHECK (precio >= 0),
    stock INTEGER NOT NULL DEFAULT 0 CHECK (stock >= 0),
    stock_minimo INTEGER NOT NULL DEFAULT 0 CHECK (stock_minimo >= 0)
);
CREATE TABLE movimientos (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    producto_id INTEGER NOT NULL REFERENCES productos(id) ON DELETE CASCADE,
    tipo TEXT NOT NULL CHECK (tipo IN ('entrada', 'salida')),
    cantidad INTEGER NOT NULL CHECK (cantidad > 0),
    fecha TEXT NOT NULL DEFAULT (datetime('now', 'localtime')), nota TEXT
);
INSERT INTO productos (sku, nombre, precio, stock) VALUES ('A', 'Martillo', 100, 3);
INSERT INTO movimientos (producto_id, tipo, cantidad) VALUES (1, 'entrada', 5), (1, 'salida', 2);
"""


@pytest.fixture
def base_antigua(tmp_path):
    ruta = tmp_path / "antigua.db"
    c = sqlite3.connect(ruta)
    c.executescript(ESQUEMA_ANTIGUO)
    c.close()
    return ruta


def comprobar_datos(service):
    [p] = service.buscar_productos()
    assert (p.sku, p.stock, p.costo) == ("A", 3, None)
    assert len(service.historial()) == 2
    assert service.ganancias()[1] == []  # las salidas antiguas no tienen precio


def test_migra_una_base_antigua_sin_perder_datos(base_antigua, tmp_path):
    init_db(base_antigua)
    init_db(base_antigua)  # repetirlo no falla
    conn = get_connection(base_antigua)
    try:
        service = InventarioService(InventarioRepository(conn), tmp_path)
        comprobar_datos(service)
        service.registrar_salida(1, 1, precio=100)
        assert service.ganancias()[0].ventas == 100
    finally:
        conn.close()


def test_restaura_un_respaldo_antiguo(service, base_antigua):
    original = base_antigua.read_bytes()

    service.restaurar(base_antigua)

    comprobar_datos(service)
    assert base_antigua.read_bytes() == original


def test_trae_la_base_antigua_solo_una_vez(base_antigua, tmp_path):
    destino = tmp_path / "nueva" / "inventario.db"
    original = base_antigua.read_bytes()

    assert traer_base_antigua(base_antigua, destino)
    assert destino.exists() and base_antigua.read_bytes() == original
    assert not traer_base_antigua(base_antigua, destino)
    assert not traer_base_antigua(tmp_path / "nada.db", tmp_path / "otra.db")
    assert not (tmp_path / "otra.db").exists()
