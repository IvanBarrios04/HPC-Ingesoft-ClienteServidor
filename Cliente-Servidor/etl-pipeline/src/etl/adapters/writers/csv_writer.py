import csv

from etl.adapters.base import Writer
from etl.adapters.factory import WriterFactory


@WriterFactory.register(".csv")
class CsvWriter(Writer):
    def write(self, records, path):
        cols = list(dict.fromkeys(k for r in records for k in r.fields))
        with open(path, "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=cols)
            w.writeheader()
            w.writerows(r.fields for r in records)
