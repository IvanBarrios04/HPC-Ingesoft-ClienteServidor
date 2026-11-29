"""Composite: un grupo de filtros que a su vez es un Filter (sub-pipeline reutilizable)."""
from etl.core.filter import Filter


class CompositeFilter(Filter):
    def __init__(self, filters: list[Filter], name: str = "group"):
        self.filters, self.name = filters, name

    @property
    def label(self) -> str:
        return f"Group[{self.name}]"

    def process(self, records):
        for f in self.filters:
            records = f.process(records)
        return records

    @classmethod
    def from_config(cls, params):
        from etl.filters import build_filter  # import diferido: evita ciclo
        return cls([build_filter(s) for s in params["filters"]],
                   params.get("name", "group"))
