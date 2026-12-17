"""Conexión a SQLite y creación de las tablas del inventario."""

import sqlite3
from pathlib import Path

# El archivo .db se guarda en la raíz del proyecto (al lado de main.py)
DB_PATH = Path(__file__).resolve().parent.parent / "inventario.db"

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
    stock         INTEGER NOT NULL DEFAULT 0 CHECK (stock >= 0),
    stock_minimo  INTEGER NOT NULL DEFAULT 0 CHECK (stock_minimo >= 0)
);

CREATE TABLE IF NOT EXISTS movimientos (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    producto_id  INTEGER NOT NULL REFERENCES productos(id) ON DELETE CASCADE,
    tipo         TEXT    NOT NULL CHECK (tipo IN ('entrada', 'salida')),
    cantidad     INTEGER NOT NULL CHECK (cantidad > 0),
    fecha        TEXT    NOT NULL DEFAULT (datetime('now', 'localtime')),
    nota         TEXT
);

CREATE INDEX IF NOT EXISTS idx_movimientos_producto ON movimientos(producto_id);
"""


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
    """Crea las tablas si todavía no existen. Se puede llamar muchas veces sin problema."""
    conn = get_connection(db_path)
    try:
        conn.executescript(SCHEMA)
        conn.commit()
    finally:
        conn.close()