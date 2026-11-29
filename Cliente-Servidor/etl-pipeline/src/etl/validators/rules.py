import re

from etl.core.record import Record, is_null
from etl.validators.base import Validator


class RequiredValidator(Validator):
    def __init__(self, columns: list[str]):
        super().__init__()
        self.columns = columns

    def _check(self, record: Record):
        missing = [c for c in self.columns if is_null(record.fields.get(c))]
        return f"obligatorio vacío: {missing}" if missing else None


class RangeValidator(Validator):
    """Valida min <= valor <= max. Los nulos no se evalúan (para eso está `required`)."""
    def __init__(self, column: str, min: float | None = None, max: float | None = None):
        super().__init__()
        self.column, self.min, self.max = column, min, max

    def _check(self, record: Record):
        v = record.fields.get(self.column)
        if is_null(v):
            return None
        if (self.min is not None and v < self.min) or (self.max is not None and v > self.max):
            return f"{self.column}: {v} fuera de rango [{self.min}, {self.max}]"
        return None


class PatternValidator(Validator):
    def __init__(self, column: str, regex: str):
        super().__init__()
        self.column, self._re = column, re.compile(regex)

    def _check(self, record: Record):
        v = record.fields.get(self.column)
        if is_null(v) or self._re.fullmatch(str(v)):
            return None
        return f"{self.column}: '{v}' no cumple el patrón"
