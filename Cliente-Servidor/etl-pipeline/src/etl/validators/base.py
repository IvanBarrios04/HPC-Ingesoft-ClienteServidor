"""Chain of Responsibility: cada Validator revisa el registro y, si lo aprueba,
lo pasa al siguiente eslabón. La cadena se corta en el primer error."""
from abc import ABC, abstractmethod

from etl.core.record import Record


class Validator(ABC):
    def __init__(self):
        self._next: "Validator | None" = None

    def set_next(self, nxt: "Validator") -> "Validator":
        self._next = nxt
        return nxt

    def validate(self, record: Record) -> str | None:
        """Devuelve None si el registro es válido, o el mensaje del primer error."""
        error = self._check(record)
        if error or self._next is None:
            return error
        return self._next.validate(record)

    @abstractmethod
    def _check(self, record: Record) -> str | None:
        """Regla propia de este eslabón."""
