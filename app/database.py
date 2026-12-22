"""Conexión a SQLite y creación de las tablas del inventario."""

import sqlite3
from pathlib import Path

# Los datos viven en la carpeta del usuario, así son los mismos si la app se abre
# desde el código o desde el .exe. No se usa Documentos porque OneDrive suele
# sincronizarla, y eso puede dañar una base SQLite abierta.
CARPETA_DATOS = Path.home() / "GestorInventario"
DB_PATH = CARPETA_DATOS / "inventario.db"

# Antes el archivo se guardaba al lado de main.py
DB_PATH_ANTIGUA = Path(__file__).resolve().parent.parent / "inventario.db"

SCHEMA = """
CREATE TABLE IF NOT EXISTS categorias (
    id      INTEGER PRIMARY KEY AUTOINCREMENT,
    nombre  TEXT NOT NULL UNIQUE
);

CREATE TABLE IF NOT EXISTS productos (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    sku           TEXT NOT NULL UNIQUE,
    nombre        TEXT NOT NULL,
    categoria_id  INTEGER REFERENCES categorias(id) ON DELETE SET NULL,
    precio        REAL    NOT NULL DEFAULT 0 CHECK (precio >= 0),
    costo         REAL    CHECK (costo >= 0),
    stock         INTEGER NOT NULL DEFAULT 0 CHECK (stock >= 0),
    stock_minimo  INTEGER NOT NULL DEFAULT 0 CHECK (stock_minimo >= 0)
);

CREATE TABLE IF NOT EXISTS movimientos (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    producto_id  INTEGER NOT NULL REFERENCES productos(id) ON DELETE CASCADE,
    tipo         TEXT    NOT NULL CHECK (tipo IN ('entrada', 'salida')),
    cantidad     INTEGER NOT NULL CHECK (cantidad > 0),
    fecha        TEXT    NOT NULL DEFAULT (datetime('now', 'localtime')),
    nota         TEXT,
    costo_unitario   REAL CHECK (costo_unitario >= 0),
    precio_unitario  REAL CHECK (precio_unitario >= 0)
);

CREATE INDEX IF NOT EXISTS idx_movimientos_producto ON movimientos(producto_id);
"""

# Columnas que no existían en versiones anteriores: (tabla, columna, definición)
COLUMNAS_NUEVAS = [
    ("productos", "costo", "REAL CHECK (costo >= 0)"),
    ("movimientos", "costo_unitario", "REAL CHECK (costo_unitario >= 0)"),
    ("movimientos", "precio_unitario", "REAL CHECK (precio_unitario >= 0)"),
]


def migrar(conn):
    """Agrega las columnas que falten en una base antigua. No borra ni cambia datos."""
    for tabla, columna, definicion in COLUMNAS_NUEVAS:
        existentes = {fila[1] for fila in conn.execute(f"PRAGMA table_info({tabla})")}
        if columna not in existentes:
            conn.execute(f"ALTER TABLE {tabla} ADD COLUMN {columna} {definicion}")
    conn.commit()


def get_connection(db_path=DB_PATH):
    """Abre una conexión a la base de datos.

    - row_factory permite leer columnas por nombre: fila["nombre"]
    - foreign_keys = ON activa las relaciones entre tablas
      (SQLite las trae apagadas por defecto).
    """
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db(db_path=DB_PATH):
    """Crea o actualiza las tablas. Se puede llamar muchas veces sin problema."""
    Path(db_path).parent.mkdir(parents=True, exist_ok=True)
    conn = get_connection(db_path)
    try:
        conn.executescript(SCHEMA)
        migrar(conn)
    finally:
        conn.close()