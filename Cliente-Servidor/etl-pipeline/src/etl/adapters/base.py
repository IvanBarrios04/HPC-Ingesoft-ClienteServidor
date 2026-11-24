"""Puertos (estilo hexagonal interno): abstracciones de entrada y salida."""
from abc import ABC, abstractmethod

from etl.core.metrics import RunReport
from etl.core.record import Record


class Reader(ABC):
    @abstractmethod
    def read(self, path: str) -> list[Record]: ...


class Writer(ABC):
    @abstractmethod
    def write(self, records: list[Record], path: str) -> None: ...


class ReportWriter(ABC):
    @abstractmethod
    def write(self, report: RunReport, path: str) -> None: ...
