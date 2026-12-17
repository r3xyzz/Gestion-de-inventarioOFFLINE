# 📦 Gestor de Inventario Offline

Aplicación de escritorio para gestionar inventario de forma 100% offline,
usando **Python**, **SQLite** y **CustomTkinter**.

## ✨ Funcionalidades (en desarrollo)
- [ ] CRUD de productos y categorías
- [ ] Registro de entradas y salidas de stock
- [ ] Alertas de stock bajo
- [ ] Búsqueda y filtros
- [ ] Exportar inventario a CSV

## 🛠️ Tecnologías
- Python 3
- SQLite (`sqlite3`)
- CustomTkinter
- Pytest

## 🚀 Instalación
```bash
git clone https://github.com/r3xyzz/Gestion-de-inventarioOFFLINE.git
cd Gestion-de-inventarioOFFLINE
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
python main.py
```

## 📁 Estructura
- `app/database.py` – conexión y tablas SQLite
- `app/repository.py` – operaciones CRUD
- `app/services.py` – reglas de negocio
- `app/ui/` – interfaz gráfica
- `tests/` – pruebas automatizadas