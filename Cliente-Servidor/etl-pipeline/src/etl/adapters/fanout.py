"""Escritores 'abanico': implementan el MISMO puerto (Writer / ReportWriter) pero delegan en
varios escritores concretos, uno por extensión. El motor sigue viendo un único Writer (LSP)."""
from pathlib import Path

from etl.adapters.factory import ReportFactory, WriterFactory
from etl.core.ports import ReportWriter, Writer


class _FanOut:
    factory = None  # la define cada subclase

    def __init__(self, extensions: list[str] | tuple[str, ...]):
        # La factoría elige el escritor por extensión: aquí tampoco hay if/switch.
        self._targets = [(ext, self.factory.create(f"salida{ext}")) for ext in extensions]

    def _each(self, path: str):
        for ext, writer in self._targets:
            yield writer, str(Path(path).with_suffix(ext))


class FanOutWriter(_FanOut, Writer):
    factory = WriterFactory

    def write(self, records, path):
        for writer, target in self._each(path):
            writer.write(records, target)


class FanOutReport(_FanOut, ReportWriter):
    factory = ReportFactory

    def write(self, report, path):
        for writer, target in self._each(path):
            writer.write(report, target)
