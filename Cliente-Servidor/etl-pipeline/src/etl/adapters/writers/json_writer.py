import json

from etl.adapters.base import Writer
from etl.adapters.factory import WriterFactory


@WriterFactory.register(".json")
class JsonWriter(Writer):
    def write(self, records, path):
        with open(path, "w", encoding="utf-8") as f:
            json.dump([r.fields for r in records], f, indent=2, ensure_ascii=False)
