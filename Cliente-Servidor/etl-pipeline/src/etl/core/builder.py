"""Builder: construye el Pipeline paso a paso (código o archivo de configuración)."""
from etl.adapters import readers, reports, writers  # noqa: F401  (registran formatos)
from etl.adapters.factory import ReaderFactory, ReportFactory, WriterFactory
from etl.core.config import load_config
from etl.core.filter import Filter
from etl.core.pipeline import Pipeline
from etl.filters import build_filter


class PipelineBuilder:
    def __init__(self):
        self._source = self._target = self._report = None
        self._filters: list[Filter] = []

    def read(self, path):
        self._source = path
        return self

    def add(self, f: Filter):
        self._filters.append(f)
        return self

    def write(self, path):
        self._target = path
        return self

    def report(self, path):
        self._report = path
        return self

    def build(self) -> Pipeline:
        if not (self._source and self._target):
            raise ValueError("Falta definir entrada (read) y salida (write)")
        report_writer = ReportFactory.create(self._report) if self._report else None
        return Pipeline(ReaderFactory.create(self._source), self._source,
                        list(self._filters),
                        WriterFactory.create(self._target), self._target,
                        report_writer, self._report)

    @classmethod
    def from_dict(cls, cfg: dict) -> Pipeline:
        b = cls().read(cfg["input"]).write(cfg["output"])
        if cfg.get("report"):
            b.report(cfg["report"])
        for step in cfg["filters"]:
            b.add(build_filter(step))
        return b.build()

    @classmethod
    def from_config(cls, path: str) -> Pipeline:
        return cls.from_dict(load_config(path))
