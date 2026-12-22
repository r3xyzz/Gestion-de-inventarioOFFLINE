"""Modelos de datos: cada clase representa una fila de una tabla de la base de datos."""

from dataclasses import dataclass
from typing import Optional

TIPOS_MOVIMIENTO = ("entrada", "salida")


class Guardable:
    """Lo comparten los modelos cuyo id lo asigna la base de datos al guardarlos."""

    id: Optional[int]

    @property
    def id_guardado(self) -> int:
        """El id, garantizando que existe: falla si el objeto aún no se guardó."""
        if self.id is None:
            raise ValueError("El objeto no tiene id: guárdalo primero.")
        return self.id


@dataclass
class Categoria(Guardable):
    nombre: str
    id: Optional[int] = None

    @classmethod
    def from_row(cls, row):
        """Crea una Categoria a partir de una fila de SQLite."""
        return cls(**dict(row))


@dataclass
class Producto(Guardable):
    sku: str
    nombre: str
    precio: float = 0.0
    stock: int = 0
    stock_minimo: int = 0
    categoria_id: Optional[int] = None
    id: Optional[int] = None

    @property
    def stock_bajo(self) -> bool:
        """True si el stock llegó al mínimo o está por debajo."""
        return self.stock <= self.stock_minimo

    @property
    def valor_total(self) -> float:
        """Cuánto vale todo el stock de este producto."""
        return self.precio * self.stock

    @classmethod
    def from_row(cls, row):
        """Crea un Producto a partir de una fila de SQLite."""
        return cls(**dict(row))


@dataclass
class Movimiento:
    producto_id: int
    tipo: str
    cantidad: int
    nota: Optional[str] = None
    fecha: Optional[str] = None
    id: Optional[int] = None

    @property
    def fecha_corta(self) -> str:
        """Fecha sin segundos, para mostrar en las tablas."""
        return (self.fecha or "")[:16]

    def __post_init__(self):
        """Valida los datos apenas se crea el objeto."""
        if self.tipo not in TIPOS_MOVIMIENTO:
            raise ValueError(f"Tipo inválido: {self.tipo!r}. Usa 'entrada' o 'salida'.")
        if self.cantidad <= 0:
            raise ValueError("La cantidad debe ser mayor que 0.")

    @classmethod
    def from_row(cls, row):
        """Crea un Movimiento a partir de una fila de SQLite."""
        return cls(**dict(row))