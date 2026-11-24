"""Contrato de datos: lo ÚNICO que viaja entre filtros (tuberías)."""
from dataclasses import dataclass, field
from typing import Any

NULL_TOKENS = {"", "na", "n/a", "null", "none", "nan"}


def is_null(value: Any) -> bool:
    return value is None or str(value).strip().lower() in NULL_TOKENS


@dataclass
class Record:
    fields: dict[str, Any]
    issues: list[str] = field(default_factory=list)  # trazabilidad de limpieza
