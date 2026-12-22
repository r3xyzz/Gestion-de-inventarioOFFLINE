"""Fixtures compartidas: pytest las inyecta en cualquier test que las pida por nombre."""

import pytest

from app.database import get_connection, init_db
from app.repository import InventarioRepository
from app.services import InventarioService


@pytest.fixture
def conn(tmp_path):
    """Una base de datos nueva y vacía para cada test (se borra sola al terminar)."""
    db_path = tmp_path / "test.db"
    init_db(db_path)
    connection = get_connection(db_path)
    yield connection
    connection.close()


@pytest.fixture
def repo(conn):
    return InventarioRepository(conn)


@pytest.fixture
def service(repo, tmp_path):
    return InventarioService(repo, carpeta_respaldos=tmp_path / "respaldos")