"""Modelo del informe de ejecución (datos listos para BI)."""
import re
from collections import Counter
from dataclasses import asdict, dataclass, field
from typing import Any

from etl.core.record import Record, is_null


@dataclass
class StepReport:
    filter_name: str
    records_in: int
    records_out: int

    @property
    def removed(self) -> int:
        return self.records_in - self.records_out


@dataclass
class RunReport:
    source: str
    target: str
    rows_in: int
    rows_out: int
    duration_s: float
    steps: list[StepReport] = field(default_factory=list)
    issues: dict[str, int] = field(default_factory=dict)
    columns: dict[str, dict[str, Any]] = field(default_factory=dict)

    def to_dict(self) -> dict:
        data = asdict(self)
        for s, step in zip(data["steps"], self.steps):
            s["removed"] = step.removed
        return data


def summarize_issues(records: list[Record]) -> dict[str, int]:
    normalize = lambda msg: re.sub(r"'[^']*'", "'…'", msg)
    return dict(Counter(normalize(i) for r in records for i in r.issues))


def profile_columns(records: list[Record]) -> dict[str, dict[str, Any]]:
    columns = dict.fromkeys(k for r in records for k in r.fields)
    profile = {}
    for col in columns:
        values = [r.fields.get(col) for r in records]
        non_null = [v for v in values if not is_null(v)]
        info: dict[str, Any] = {"nulls": len(values) - len(non_null),
                                "distinct": len({str(v) for v in non_null})}
        numeric = [v for v in non_null
                   if isinstance(v, (int, float)) and not isinstance(v, bool)]
        if non_null and len(numeric) == len(non_null):
            info.update(min=min(numeric), max=max(numeric),
                        mean=round(sum(numeric) / len(numeric), 4))
        profile[col] = info
    return profile
