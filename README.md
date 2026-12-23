# 📦 Gestor de Inventario Offline

Aplicación de escritorio para gestionar inventario de forma **100% offline**,
hecha con **Python**, **SQLite** y **CustomTkinter**. Todos los datos se guardan
en un archivo local (`GestorInventario/inventario.db`, en tu carpeta de usuario), sin servidores ni conexión a internet.

![Pantalla de productos](docs/img/productos.png)

## ✨ Funcionalidades
- [x] Crear, editar y eliminar productos y categorías
- [x] Registro de entradas y salidas de stock con historial
- [x] Historial por producto y ajuste de stock por conteo físico
- [x] Validaciones: SKU único, sin precios negativos, no se puede sacar más stock del que hay
- [x] Alertas de stock bajo (filas en rojo)
- [x] Búsqueda por nombre o SKU y filtro por categoría
- [x] Costo promedio y ganancias por período y por producto
- [x] Se puede generar un `.exe` que no necesita Python
- [x] Tablas ordenables con un clic en el encabezado
- [x] Reportes: resumen del inventario, productos con stock bajo y últimos movimientos, con filtro por fecha y tipo
- [x] Importar productos desde CSV
- [x] Copias de seguridad: automática cada día, manual y restauración
- [x] Exportar inventario y movimientos a CSV (se abre directo en Excel)
- [x] 145 tests automatizados con pytest

![Pantalla de reportes](docs/img/reportes.png)

![Pantalla de ganancias](docs/img/ganancias.png)

## 🛠️ Tecnologías
- Python 3
- SQLite (`sqlite3`, incluido en Python)
- CustomTkinter (interfaz gráfica)
- Pytest (tests)

## ⬇️ Descargar
[**Descargar GestorInventario.exe**](https://github.com/r3xyzz/Gestion-de-inventarioOFFLINE/releases/latest/download/GestorInventario.exe) (Windows, no necesita Python).

Windows puede mostrar una advertencia la primera vez, porque el programa no está firmado.

## 🚀 Instalación desde el código
```bash
git clone https://github.com/r3xyzz/Gestion-de-inventarioOFFLINE.git
cd Gestion-de-inventarioOFFLINE
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
python main.py
```

## 💾 Copias de seguridad
- **Automática:** la primera vez que abres la app cada día se guarda una copia en `GestorInventario/respaldos/`. Se conservan las últimas 30.
- **Manual:** con el botón **Respaldar datos** eliges dónde guardarla. Conviene usar otro disco o un pendrive: la carpeta `respaldos/` está en el mismo equipo.
- **Restaurar copia:** reemplaza todos los datos por los de la copia. Antes guarda los datos actuales en `respaldos/`.

## 📥 Importar productos
Usa un CSV con encabezados en la primera fila, igual al que exporta la app:

```
SKU;Nombre;Categoría;Precio;Costo;Stock;Stock mínimo
MRT-001;Martillo;Herramientas;4990;2500;10;3
```
- Solo `SKU` y `Nombre` son obligatorias. Las categorías que no existen se crean.
- Los productos cuyo SKU ya existe se omiten, sin cambiarlos.
- Si alguna fila tiene errores no se importa nada, y la app indica qué líneas corregir.
- Escribe los precios sin separador de miles: `4.990` se rechaza porque puede ser 4990 o 4,99.

## 💰 Costos y ganancias
- **Entradas:** al indicar el costo por unidad se actualiza el costo promedio del producto. Por ejemplo, 10 unidades a $100 más 10 a $200 quedan en $150.
- **Salidas:** con precio de venta cuentan como venta; sin precio son una merma o uso interno y no afectan la ganancia.
- Cada venta guarda el costo de ese momento, así que los cambios de costo posteriores no alteran las ganancias pasadas.
- Las salidas registradas antes de esta función no tienen precio y no aparecen en Ganancias.
- Eliminar un producto borra también sus ventas de los reportes.

## 📦 Generar el .exe
```bash
pip install -r requirements-build.txt
python construir_exe.py
```
Se crea `dist/GestorInventario.exe`: un solo archivo que se puede copiar a otro PC con Windows. Cada PC tiene su propio inventario.

Para publicar una versión nueva, sube un tag: GitHub corre los tests, genera el `.exe` y lo agrega a Releases.
```bash
git tag v1.0.0
git push origin v1.0.0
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
| `app/importador.py` | Lectura y conversión de los CSV que se importan |
| `app/backup.py` | Crear, rotar y restaurar copias de seguridad |
| `construir_exe.py` | Genera el `.exe` con PyInstaller |
| `app/ui/` | Ventana principal, pantallas, tablas y formularios |
| `app/ui/tema.py` | Colores, fuente y estilos de toda la interfaz |
| `tests/` | Tests del repositorio y del servicio |

### Decisiones de diseño
- **El stock solo cambia con movimientos.** Editar un producto no toca su stock; cada cambio queda registrado como entrada o salida, así siempre hay historial.
- **Transacciones.** Guardar un movimiento y actualizar el stock ocurre en una sola transacción: o se hacen las dos cosas, o ninguna.
- **Doble validación.** El servicio valida los datos con mensajes claros y la base de datos tiene restricciones (`CHECK`, `UNIQUE`, `FOREIGN KEY`) como segunda línea de defensa.

## 📄 Licencia
MIT
