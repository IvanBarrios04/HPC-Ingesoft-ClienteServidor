import csv

from etl.adapters.base import Reader
from etl.adapters.factory import ReaderFactory
from etl.core.record import Record


@ReaderFactory.register(".csv")
class CsvReader(Reader):
    def read(self, path):
        with open(path, newline="", encoding="utf-8") as f:
            return [Record(dict(row)) for row in csv.DictReader(f)]
