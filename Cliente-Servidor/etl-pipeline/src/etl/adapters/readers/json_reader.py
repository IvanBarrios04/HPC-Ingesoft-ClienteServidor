import json

from etl.adapters.base import Reader
from etl.adapters.factory import ReaderFactory
from etl.core.record import Record


@ReaderFactory.register(".json")
class JsonReader(Reader):
    def read(self, path):
        with open(path, encoding="utf-8") as f:
            return [Record(dict(item)) for item in json.load(f)]
