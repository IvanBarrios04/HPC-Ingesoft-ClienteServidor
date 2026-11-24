"""Factory (registro por extensión): elimina el if/switch por tipo de archivo."""
from pathlib import Path

from etl.adapters.base import Reader, Writer


class _Factory:
    kind = "adaptador"

    def __init_subclass__(cls):
        cls._registry = {}

    @classmethod
    def register(cls, ext: str):
        def deco(klass):
            cls._registry[ext.lower()] = klass
            return klass
        return deco

    @classmethod
    def create(cls, path: str):
        ext = Path(path).suffix.lower()
        try:
            return cls._registry[ext]()
        except KeyError:
            raise ValueError(f"Sin {cls.kind} para '{ext}'. "
                             f"Soportados: {sorted(cls._registry)}")


class ReaderFactory(_Factory):
    kind = "reader"


class WriterFactory(_Factory):
    kind = "writer"


class ReportFactory(_Factory):
    kind = "report writer"
