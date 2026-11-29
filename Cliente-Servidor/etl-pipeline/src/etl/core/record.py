"""Contrato de datos: lo ÚNICO que viaja entre filtros (tuberías).

Record es INMUTABLE: un filtro nunca modifica el registro que recibe, produce uno nuevo
con `evolve()`. Así los filtros no se afectan entre sí (pureza de Pipes and Filters).
"""
from dataclasses import dataclass, field, replace
from typing import Any

NULL_TOKENS = {"", "na", "n/a", "null", "none", "nan"}


def is_null(value: Any) -> bool:
    return value is None or str(value).strip().lower() in NULL_TOKENS


@dataclass(frozen=True)
class Record:
    fields: dict[str, Any]
    issues: tuple[str, ...] = field(default_factory=tuple)  # trazabilidad de limpieza

    def evolve(self, changes: dict[str, Any] | None = None,
               issue: str | None = None) -> "Record":
        """Devuelve una COPIA con campos cambiados y/o una incidencia añadida."""
        return replace(self,
                       fields={**self.fields, **(changes or {})},
                       issues=self.issues + ((issue,) if issue else ()))
