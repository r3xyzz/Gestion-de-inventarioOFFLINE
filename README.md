# 📦 Gestor de Inventario Offline

Aplicación de escritorio para gestionar inventario de forma **100% offline**,
hecha con **Python**, **SQLite** y **CustomTkinter**. Todos los datos se guardan
en un archivo local (`inventario.db`), sin servidores ni conexión a internet.

![Pestaña de productos](docs/img/productos.png)

## ✨ Funcionalidades
- [x] Crear, editar y eliminar productos y categorías
- [x] Registro de entradas y salidas de stock con historial
- [x] Validaciones: SKU único, sin precios negativos, no se puede sacar más stock del que hay
- [x] Alertas de stock bajo (filas en rojo)
- [x] Búsqueda por nombre o SKU y filtro por categoría
- [x] Reportes: resumen del inventario, productos con stock bajo y últimos movimientos
- [x] Exportar inventario y movimientos a CSV (se abre directo en Excel)
- [x] 45 tests automatizados con pytest

![Pestaña de reportes](docs/img/reportes.png)

## 🛠️ Tecnologías
- Python 3
- SQLite (`sqlite3`, incluido en Python)
- CustomTkinter (interfaz gráfica)
- Pytest (tests)

## 🚀 Instalación
```bash
git clone https://github.com/r3xyzz/Gestion-de-inventarioOFFLINE.git
cd Gestion-de-inventarioOFFLINE
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
python main.py
```

## 🧪 Tests
```bash
pytest -v
```
Cada test usa una base de datos temporal, así que no toca tus datos reales.

## 🏗️ Arquitectura
El código está separado en capas; cada una solo habla con la de abajo:

```
Interfaz (app/ui)  →  Servicio (reglas de negocio)  →  Repositorio (SQL)  →  SQLite
```

| Archivo | Responsabilidad |
|---|---|
| `app/database.py` | Conexión y creación de tablas (con restricciones `CHECK` y claves foráneas) |
| `app/models.py` | Clases `Producto`, `Categoria` y `Movimiento` (dataclasses) |
| `app/repository.py` | Todas las consultas SQL, con parámetros para evitar inyección SQL |
| `app/services.py` | Reglas de negocio, validaciones y exportación a CSV |
| `app/ui/` | Ventana principal, pestañas, tablas y formularios |
| `tests/` | Tests del repositorio y del servicio |

### Decisiones de diseño
- **El stock solo cambia con movimientos.** Editar un producto no toca su stock; cada cambio queda registrado como entrada o salida, así siempre hay historial.
- **Transacciones.** Guardar un movimiento y actualizar el stock ocurre en una sola transacción: o se hacen las dos cosas, o ninguna.
- **Doble validación.** El servicio valida los datos con mensajes claros y la base de datos tiene restricciones (`CHECK`, `UNIQUE`, `FOREIGN KEY`) como segunda línea de defensa.

## 📄 Licencia
MIT
