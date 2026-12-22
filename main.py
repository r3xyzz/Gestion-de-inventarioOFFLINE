"""Punto de entrada: prepara la base de datos y abre la ventana."""

import customtkinter as ctk

from app.backup import traer_base_antigua
from app.database import DB_PATH, DB_PATH_ANTIGUA, get_connection, init_db
from app.repository import InventarioRepository
from app.services import InventarioService
from app.ui.main_window import MainWindow


def main():
    traer_base_antigua(DB_PATH_ANTIGUA, DB_PATH)
    init_db()
    conn = get_connection()
    service = InventarioService(InventarioRepository(conn))

    ctk.set_appearance_mode("dark")
    ctk.set_default_color_theme("blue")

    app = MainWindow(service)
    app.after(300, app.respaldo_automatico)  # con la ventana ya visible, por si hay que avisar
    try:
        app.mainloop()
    finally:
        conn.close()


if __name__ == "__main__":
    main()
