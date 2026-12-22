"""Tests de las copias de seguridad."""

import sqlite3
from datetime import date

import pytest

from app import backup
from app.services import InventarioError


def skus(service):
    return [p.sku for p in service.buscar_productos()]


def test_respaldar_y_restaurar(service, tmp_path):
    p = service.crear_producto("A", "Martillo", 100, stock_inicial=3)
    ruta = service.respaldar(tmp_path / "copia.db")
    service.eliminar_producto(p.id)
    service.crear_producto("B", "Clavos")

    previa = service.restaurar(ruta)

    assert skus(service) == ["A"]
    assert len(service.historial()) == 1
    # Los datos reemplazados se pueden recuperar
    service.restaurar(previa)
    assert skus(service) == ["B"]


def test_datos_restaurados_quedan_en_disco(service, tmp_path):
    service.crear_producto("A", "Martillo")
    ruta = service.respaldar(tmp_path / "copia.db")
    service.crear_producto("B", "Clavos")
    service.restaurar(ruta)

    otra = sqlite3.connect(tmp_path / "test.db")
    try:
        assert otra.execute("SELECT sku FROM productos").fetchall() == [("A",)]
    finally:
        otra.close()


def crear_texto(ruta):
    ruta.write_text("esto no es una base de datos" * 100)


def crear_vacio(ruta):
    ruta.touch()


def crear_otra_base(ruta):
    c = sqlite3.connect(ruta)
    c.execute("CREATE TABLE productos (id INTEGER)")
    c.close()


@pytest.mark.parametrize("crear", [crear_texto, crear_vacio, crear_otra_base])
def test_restaurar_rechaza_archivos_invalidos(service, tmp_path, crear):
    service.crear_producto("A", "Martillo")
    ruta = tmp_path / "malo.db"
    crear(ruta)

    with pytest.raises(InventarioError, match="válido"):
        service.restaurar(ruta)
    assert skus(service) == ["A"]


def test_restaurar_archivo_inexistente(service, tmp_path):
    with pytest.raises(InventarioError, match="no existe"):
        service.restaurar(tmp_path / "nada.db")
    assert not (tmp_path / "nada.db").exists()


def test_no_usa_la_base_activa_como_respaldo(service, tmp_path):
    with pytest.raises(InventarioError):
        service.respaldar(tmp_path / "test.db")
    with pytest.raises(InventarioError):
        service.restaurar(tmp_path / "test.db")


def test_respaldo_fallido_no_deja_temporales(service, tmp_path):
    destino = tmp_path / "carpeta.db"
    destino.mkdir()  # no se puede reemplazar una carpeta por un archivo

    with pytest.raises(InventarioError):
        service.respaldar(destino)
    assert not list(tmp_path.glob("*.tmp"))


def test_automatico_uno_por_dia(service):
    service.crear_producto("A", "Martillo")

    ruta = service.respaldo_automatico()

    assert ruta.name == f"auto_{date.today():%Y-%m-%d}.db"
    assert service.respaldo_automatico() is None


def test_automatico_no_respalda_base_vacia(service):
    assert service.respaldo_automatico() is None
    assert not service.carpeta_respaldos.exists()


def test_automatico_borra_solo_los_automaticos_mas_viejos(service, monkeypatch):
    monkeypatch.setattr(backup, "MAX_AUTOMATICOS", 2)
    service.crear_producto("A", "Martillo")
    carpeta = service.carpeta_respaldos
    carpeta.mkdir()
    for nombre in ("auto_2020-01-01.db", "auto_2020-01-02.db", "mi_copia.db"):
        (carpeta / nombre).touch()

    nuevo = service.respaldo_automatico()

    assert {r.name for r in carpeta.iterdir()} == {"auto_2020-01-02.db", "mi_copia.db", nuevo.name}
