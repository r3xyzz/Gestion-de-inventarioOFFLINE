"""Genera dist/GestorInventario.exe con PyInstaller.

Antes: pip install -r requirements-build.txt
"""

from pathlib import Path

import PyInstaller.__main__

RAIZ = Path(__file__).resolve().parent

if __name__ == "__main__":
    PyInstaller.__main__.run(
        [
            str(RAIZ / "main.py"),
            "--name=GestorInventario",
            "--onefile",
            "--windowed",  # sin ventana de consola
            "--collect-data=customtkinter",  # temas y fuentes de la interfaz
            "--noconfirm",
            f"--distpath={RAIZ / 'dist'}",
            f"--workpath={RAIZ / 'build'}",
            f"--specpath={RAIZ / 'build'}",
        ]
    )
