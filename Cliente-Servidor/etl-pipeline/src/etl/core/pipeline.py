"""Motor del Pipes & Filters. NO conoce filtros concretos ni formatos (DIP)."""
import time

from etl.adapters.base import Reader, ReportWriter, Writer
from etl.core.filter import Filter
from etl.core.metrics import RunReport, StepReport, profile_columns, summarize_issues


class Pipeline:
    def __init__(self, reader: Reader, source: str,
                 filters: list[Filter], writer: Writer, target: str,
                 report_writer: ReportWriter | None = None,
                 report_target: str | None = None):
        self._reader, self._source = reader, source
        self._filters = filters
        self._writer, self._target = writer, target
        self._report_writer, self._report_target = report_writer, report_target

    def run(self) -> RunReport:
        started = time.perf_counter()
        records = self._reader.read(self._source)
        rows_in, steps = len(records), []
        for f in self._filters:
            before = len(records)
            records = f.process(records)
            steps.append(StepReport(f.label, before, len(records)))
        self._writer.write(records, self._target)
        report = RunReport(
            source=self._source, target=self._target,
            rows_in=rows_in, rows_out=len(records),
            duration_s=round(time.perf_counter() - started, 4),
            steps=steps, issues=summarize_issues(records),
            columns=profile_columns(records))
        if self._report_writer and self._report_target:
            self._report_writer.write(report, self._report_target)
        return report
