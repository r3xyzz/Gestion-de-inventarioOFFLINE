# 📦 Gestor de Inventario Offline

Aplicación de escritorio para gestionar inventario de forma **100% offline**,
hecha con **Python**, **SQLite** y **CustomTkinter**. Todos los datos se guardan
en un archivo local (`inventario.db`), sin servidores ni conexión a internet.

![Pestaña de productos](docs/img/productos.png)

## ✨ Funcionalidades
- [x] Crear, editar y eliminar productos y categorías
- [x] Registro de entradas y salidas de stock con historial
- [x] Historial por producto y ajuste de stock por conteo físico
- [x] Validaciones: SKU único, sin precios negativos, no se puede sacar más stock del que hay
- [x] Alertas de stock bajo (filas en rojo)
- [x] Búsqueda por nombre o SKU y filtro por categoría
- [x] Tablas ordenables con un clic en el encabezado
- [x] Reportes: resumen del inventario, productos con stock bajo y últimos movimientos, con filtro por fecha y tipo
- [x] Importar productos desde CSV
- [x] Copias de seguridad: automática cada día, manual y restauración
- [x] Exportar inventario y movimientos a CSV (se abre directo en Excel)
- [x] 120 tests automatizados con pytest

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

## 💾 Copias de seguridad
- **Automática:** la primera vez que abres la app cada día se guarda una copia en `respaldos/`. Se conservan las últimas 30.
- **Manual:** con el botón **Respaldar** eliges dónde guardarla. Conviene usar otro disco o un pendrive: la carpeta `respaldos/` está en el mismo equipo.
- **Restaurar:** reemplaza todos los datos por los de la copia. Antes guarda los datos actuales en `respaldos/`.

## 📥 Importar productos
Usa un CSV con encabezados en la primera fila, igual al que exporta la app:

```
SKU;Nombre;Categoría;Precio;Stock;Stock mínimo
MRT-001;Martillo;Herramientas;4990;10;3
```
- Solo `SKU` y `Nombre` son obligatorias. Las categorías que no existen se crean.
- Los productos cuyo SKU ya existe se omiten, sin cambiarlos.
- Si alguna fila tiene errores no se importa nada, y la app indica qué líneas corregir.
- Escribe los precios sin separador de miles: `4.990` se rechaza porque puede ser 4990 o 4,99.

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
| `app/importador.py` | Lectura y conversión de los CSV que se importan |
| `app/backup.py` | Crear, rotar y restaurar copias de seguridad |
| `app/ui/` | Ventana principal, pestañas, tablas y formularios |
| `tests/` | Tests del repositorio y del servicio |

### Decisiones de diseño
- **El stock solo cambia con movimientos.** Editar un producto no toca su stock; cada cambio queda registrado como entrada o salida, así siempre hay historial.
- **Transacciones.** Guardar un movimiento y actualizar el stock ocurre en una sola transacción: o se hacen las dos cosas, o ninguna.
- **Doble validación.** El servicio valida los datos con mensajes claros y la base de datos tiene restricciones (`CHECK`, `UNIQUE`, `FOREIGN KEY`) como segunda línea de defensa.

## 📄 Licencia
MIT
