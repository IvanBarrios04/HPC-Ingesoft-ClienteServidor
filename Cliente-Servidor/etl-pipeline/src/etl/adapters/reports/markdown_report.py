from etl.adapters.base import ReportWriter
from etl.adapters.factory import ReportFactory


@ReportFactory.register(".md")
class MarkdownReport(ReportWriter):
    def write(self, report, path):
        lines = [
            "# Reporte de ejecución ETL", "",
            f"- **Origen:** `{report.source}`",
            f"- **Destino:** `{report.target}`",
            f"- **Filas:** {report.rows_in} → {report.rows_out}",
            f"- **Duración:** {report.duration_s} s", "",
            "## Pasos", "",
            "| Filtro | Entrada | Salida | Eliminados |", "|---|---:|---:|---:|",
        ]
        lines += [f"| {s.filter_name} | {s.records_in} | {s.records_out} | {s.removed} |"
                  for s in report.steps]
        lines += ["", "## Incidencias", ""]
        lines += ([f"- {msg}: {n}" for msg, n in report.issues.items()]
                  or ["- Ninguna"])
        lines += ["", "## Perfil de columnas", "",
                  "| Columna | Nulos | Distintos | Mín | Máx | Media |",
                  "|---|---:|---:|---:|---:|---:|"]
        for col, p in report.columns.items():
            lines.append(f"| {col} | {p['nulls']} | {p['distinct']} | "
                         f"{p.get('min', '')} | {p.get('max', '')} | {p.get('mean', '')} |")
        with open(path, "w", encoding="utf-8") as f:
            f.write("\n".join(lines) + "\n")
