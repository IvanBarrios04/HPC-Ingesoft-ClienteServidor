import json

from etl.adapters.base import ReportWriter
from etl.adapters.factory import ReportFactory


@ReportFactory.register(".json")
class JsonReport(ReportWriter):
    def write(self, report, path):
        with open(path, "w", encoding="utf-8") as f:
            json.dump(report.to_dict(), f, indent=2, ensure_ascii=False)
