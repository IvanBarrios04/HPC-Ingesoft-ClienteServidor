"""Filtros simples. Un filtro = una responsabilidad (SRP)."""
import statistics
from datetime import datetime

from etl.core.filter import Filter
from etl.core.record import is_null


class TextTrimFilter(Filter):
    def process(self, records):
        for r in records:
            r.fields = {k: v.strip() if isinstance(v, str) else v
                        for k, v in r.fields.items()}
        return records


class CaseNormalizationFilter(Filter):
    MODES = {"lower": str.lower, "upper": str.upper, "title": str.title}

    def __init__(self, columns: list[str], mode: str = "title"):
        if mode not in self.MODES:
            raise ValueError(f"mode inválido '{mode}'. Opciones: {sorted(self.MODES)}")
        self.columns, self.mode = columns, mode

    def process(self, records):
        convert = self.MODES[self.mode]
        for r in records:
            for c in self.columns:
                if isinstance(r.fields.get(c), str):
                    r.fields[c] = convert(r.fields[c])
        return records


class NumericCastFilter(Filter):
    def __init__(self, columns: list[str]):
        self.columns = columns

    def process(self, records):
        for r in records:
            for c in self.columns:
                v = r.fields.get(c)
                try:
                    r.fields[c] = None if is_null(v) else float(v)
                except ValueError:
                    r.fields[c] = None
                    r.issues.append(f"{c}: valor no numérico '{v}'")
        return records


class NullImputationFilter(Filter):
    METHODS = {"mean": statistics.mean, "median": statistics.median,
               "mode": statistics.mode}

    def __init__(self, column: str, method: str = "median"):
        if method not in self.METHODS:
            raise ValueError(f"method inválido '{method}'. Opciones: {sorted(self.METHODS)}")
        self.column, self.method = column, method

    def process(self, records):
        known = [r.fields[self.column] for r in records
                 if not is_null(r.fields.get(self.column))]
        if not known:
            return records
        fill = self.METHODS[self.method](known)
        for r in records:
            if is_null(r.fields.get(self.column)):
                r.fields[self.column] = fill
                r.issues.append(f"{self.column}: imputado ({self.method})")
        return records


class DateNormalizationFilter(Filter):
    INPUT_FORMATS = ["%Y-%m-%d", "%d/%m/%Y", "%B %d, %Y"]

    def __init__(self, column: str, out_format: str = "%Y-%m-%d"):
        self.column, self.out_format = column, out_format

    def _parse(self, text):
        for fmt in self.INPUT_FORMATS:
            try:
                return datetime.strptime(text, fmt)
            except ValueError:
                continue
        return None

    def process(self, records):
        for r in records:
            raw = r.fields.get(self.column)
            parsed = None if is_null(raw) else self._parse(str(raw))
            if parsed is None:
                r.issues.append(f"{self.column}: fecha inválida '{raw}'")
                r.fields[self.column] = None
            else:
                r.fields[self.column] = parsed.strftime(self.out_format)
        return records


class DropNullsFilter(Filter):
    """Descarta registros con nulos en columnas obligatorias."""
    def __init__(self, columns: list[str]):
        self.columns = columns

    def process(self, records):
        return [r for r in records
                if not any(is_null(r.fields.get(c)) for c in self.columns)]


class DuplicateRemovalFilter(Filter):
    def __init__(self, keys: list[str] | None = None):
        self.keys = keys

    def process(self, records):
        seen, out = set(), []
        for r in records:
            cols = self.keys or sorted(r.fields)
            sig = tuple(str(r.fields.get(c)) for c in cols)
            if sig not in seen:
                seen.add(sig)
                out.append(r)
        return out
