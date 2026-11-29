"""Puertos (arquitectura hexagonal ligera): abstracciones de E/S que pertenecen al NÚCLEO.
Los adaptadores de `etl.adapters` dependen de ellos, nunca al revés (DIP)."""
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
