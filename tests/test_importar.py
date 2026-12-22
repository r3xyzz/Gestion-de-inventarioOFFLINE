"""Tests de la importación de productos desde CSV."""

import sqlite3

import pytest

from app.importador import leer_precio
from app.models import Producto
from app.services import ImportacionError, InventarioError


@pytest.fixture
def importar(service, tmp_path):
    def _importar(texto, codificacion="utf-8"):
        ruta = tmp_path / "productos.csv"
        ruta.write_bytes(texto.encode(codificacion))
        return service.importar_productos_csv(ruta)

    return _importar


def test_importa_lo_que_exporta(service, repo, tmp_path):
    cat = service.crear_categoria("Jardín")
    service.crear_producto("A", 'Pala "grande"; roja', 1234.5, 4, 2, cat.id)
    service.crear_producto("B", "Clavos", 50)
    ruta = tmp_path / "inv.csv"
    service.exportar_inventario_csv(ruta)
    antes = [(p.sku, p.nombre, p.precio, p.stock, p.stock_minimo) for p in service.buscar_productos()]
    for p in service.buscar_productos():
        service.eliminar_producto(p.id)
    service.eliminar_categoria(cat.id)

    r = service.importar_productos_csv(ruta)

    assert (r.creados, r.omitidos, r.columnas_ignoradas) == (2, [], [])
    assert antes == [(p.sku, p.nombre, p.precio, p.stock, p.stock_minimo) for p in service.buscar_productos()]
    assert [c.nombre for c in service.listar_categorias()] == ["Jardín"]
    assert [(m.tipo, m.cantidad) for m in service.historial()] == [("entrada", 4)]


@pytest.mark.parametrize("separador", [";", ",", "\t"])
@pytest.mark.parametrize("codificacion", ["utf-8", "utf-8-sig", "cp1252"])
def test_separadores_y_codificaciones(service, importar, separador, codificacion):
    importar(separador.join(["sku", "NOMBRE", "Categoría"]) + "\r\n" + separador.join(["a", "Piña", "Té"]), codificacion)

    assert [(p.sku, p.nombre) for p in service.buscar_productos()] == [("A", "Piña")]


def test_omite_los_sku_existentes_sin_cambiarlos(service, importar):
    service.crear_producto("A", "Martillo", 100, stock_inicial=3)

    r = importar("SKU;Nombre;Precio;Stock;Color\na;Otro;999;50;rojo\nB;Clavos;5;1;gris\n")

    assert (r.creados, r.omitidos, r.columnas_ignoradas) == (1, ["A"], ["Color"])
    p = service.repo.obtener_por_sku("A")
    assert (p.nombre, p.precio, p.stock) == ("Martillo", 100, 3)


def test_categorias_sin_distinguir_mayusculas(service, importar):
    service.crear_categoria("Pinturas")

    importar("SKU;Nombre;Categoría\nA;X;PINTURAS\nB;Y;Nueva\nC;Z;nueva\n")

    assert [c.nombre for c in service.listar_categorias()] == ["Nueva", "Pinturas"]


def test_con_errores_no_importa_nada(service, importar):
    with pytest.raises(ImportacionError) as info:
        importar(
            "SKU;Nombre;Categoría;Precio;Stock\n"
            "OK;Bueno;Nueva;10;1\n"
            ";Sin sku;;1;1\n"
            "C;Precio;;4.990;1\n"
            "D;Stock;;1;1,5\n"
            "ok;Repetido;;1;1\n"
            "7,80123E+12;Excel;;1;1\n"
            "F;Sobra;;1;1;extra\n"
        )

    assert [e.split(":")[0] for e in info.value.errores] == [f"Línea {n}" for n in range(3, 9)]
    assert service.buscar_productos() == []
    assert service.listar_categorias() == []


def test_error_en_la_base_deshace_todo(service, repo):
    filas = [(Producto("A", "Uno"), "Nueva"), (Producto("A", "Dos"), "")]

    with pytest.raises(sqlite3.IntegrityError):
        repo.importar_productos(filas)
    assert service.buscar_productos() == []
    assert service.listar_categorias() == []


@pytest.mark.parametrize("texto", ["", "Fecha;SKU;Producto\n1;A;X\n", "SKU;Nombre;sku\nA;X;B\n"])
def test_rechaza_encabezados_invalidos(importar, texto):
    with pytest.raises(InventarioError, match="columnas"):
        importar(texto)


def test_archivo_inexistente(service, tmp_path):
    with pytest.raises(InventarioError, match="No se pudo leer"):
        service.importar_productos_csv(tmp_path / "nada.csv")


@pytest.mark.parametrize(
    "texto, valor",
    [("", 0), ("4990", 4990), ("1234,5", 1234.5), ("1234.5", 1234.5), ("$1.234,50", 1234.5),
     ("1,234.50", 1234.5), ("1.234.567", 1234567), ("0,125", 0.125)],
)
def test_leer_precio(texto, valor):
    assert leer_precio(texto) == valor


@pytest.mark.parametrize("texto", ["4.990", "4,990", "-5", "gratis", "nan", "1.2.3"])
def test_leer_precio_rechaza(texto):
    with pytest.raises(ValueError):
        leer_precio(texto)
