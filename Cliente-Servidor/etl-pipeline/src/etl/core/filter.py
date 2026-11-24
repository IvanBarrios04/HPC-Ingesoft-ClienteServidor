"""Abstracción Filter (OCP/LSP): todo filtro recibe y devuelve list[Record]."""
from abc import ABC, abstractmethod
from typing import Any

from etl.core.record import Record


class Filter(ABC):
    @property
    def label(self) -> str:
        return type(self).__name__

    @abstractmethod
    def process(self, records: list[Record]) -> list[Record]:
        ...

    @classmethod
    def from_config(cls, params: dict[str, Any]) -> "Filter":
        return cls(**params)
