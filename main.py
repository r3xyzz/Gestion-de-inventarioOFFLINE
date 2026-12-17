"""Punto de entrada de la aplicación."""

from app.database import DB_PATH, get_connection, init_db


def main():
    init_db()

    # Comprobación temporal: lista las tablas creadas
    conn = get_connection()
    filas = conn.execute(
        "SELECT name FROM sqlite_master "
        "WHERE type = 'table' AND name NOT LIKE 'sqlite_%' ORDER BY name"
    ).fetchall()
    conn.close()

    print(f"Base de datos lista en: {DB_PATH}")
    print("Tablas:", ", ".join(fila["name"] for fila in filas))


if __name__ == "__main__":
    main()