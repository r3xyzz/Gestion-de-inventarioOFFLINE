"""Tests de las funciones de la interfaz que no necesitan abrir una ventana."""

from datetime import date

import pytest

from app.services import InventarioError
from app.ui.dialogs import a_decimal_opcional, numero_a_texto
from app.ui.profits_view import inicio_periodo
from app.ui.reports_view import a_fecha
from app.ui.tabla import _clave_numero, _clave_texto, formatear_precio


@pytest.mark.parametrize("texto", ["2026-01-31", "31-01-2026", " 31/01/2026 "])
def test_a_fecha(texto):
    assert a_fecha(texto) == date(2026, 1, 31)


def test_a_fecha_vacia():
    assert a_fecha("  ") is None


@pytest.mark.parametrize("texto", ["2026-02-30", "ayer", "31-01-26"])
def test_a_fecha_rechaza(texto):
    with pytest.raises(InventarioError, match="no es válida"):
        a_fecha(texto)


def test_los_precios_se_ordenan_como_numeros():
    precios = [10000, 9.5, 1234.5, 200]
    textos = sorted((formatear_precio(p) for p in precios), key=_clave_numero)
    assert textos == [formatear_precio(p) for p in sorted(precios)]


def test_los_textos_se_ordenan_sin_acentos_ni_mayusculas():
    assert sorted(["Zinc", "árbol", "Banco"], key=_clave_texto) == ["árbol", "Banco", "Zinc"]


@pytest.mark.parametrize(
    "periodo, inicio",
    [("Hoy", date(2026, 5, 31)), ("Este mes", date(2026, 5, 1)), ("Este año", date(2026, 1, 1)), ("Todo", None)],
)
def test_inicio_periodo(periodo, inicio):
    assert inicio_periodo(periodo, date(2026, 5, 31)) == inicio


def test_campos_de_dinero():
    assert a_decimal_opcional(" ", "El costo") is None
    assert a_decimal_opcional("0", "El costo") == 0
    assert (numero_a_texto(None), numero_a_texto(4990.0), numero_a_texto(9.5)) == ("", "4990", "9.5")
    with pytest.raises(InventarioError, match="El costo '4.990' es ambiguo"):
        a_decimal_opcional("4.990", "El costo")
