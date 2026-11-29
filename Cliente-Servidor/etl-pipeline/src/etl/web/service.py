"""Servicio de aplicación de la interfaz web. NO depende de Flask (se puede probar sin servidor).

Orquesta: guardar el archivo subido -> armar el pipeline con el PipelineBuilder -> ejecutar ->
dejar todos los formatos de salida listos para descargar. Cada ejecución vive en su propia carpeta.
"""
import csv
import json
import re
import shutil
import tempfile
import time
import uuid
import xml.etree.ElementTree as ET
import zipfile
from dataclasses import dataclass
from pathlib import Path

from etl.adapters.factory import ReaderFactory
from etl.adapters.fanout import FanOutReport, FanOutWriter
from etl.core.builder import PipelineBuilder
from etl.core.metrics import RunReport
from etl.filters import FILTER_REGISTRY, build_filter

OUTPUT_FORMATS = (".csv", ".json")     # datos limpios
REPORT_FORMATS = (".json", ".md")      # reporte de calidad
RESULT_STEM, REPORT_STEM, ZIP_NAME = "resultado", "reporte", "resultados.zip"
PREVIEW_ROWS = 20
DEFAULT_FILTERS = [{"type": "trim"}, {"type": "deduplicate"}]

# (nombre de archivo, título, descripción en lenguaje simple)
DOWNLOADS = [
    (ZIP_NAME, "Todo junto", "Los cuatro archivos en un solo ZIP"),
    (f"{RESULT_STEM}.csv", "Datos limpios en CSV", "Para abrir en Excel o cargar en una herramienta de BI"),
    (f"{RESULT_STEM}.json", "Datos limpios en JSON", "Los mismos datos, para programas y APIs"),
    (f"{REPORT_STEM}.md", "Reporte en Markdown", "Resumen legible: pasos, incidencias y perfil de columnas"),
    (f"{REPORT_STEM}.json", "Reporte en JSON", "Las mismas métricas, para procesarlas con código"),
]
_ALLOWED = {name for name, _, _ in DOWNLOADS}
_JOB_ID = re.compile(r"[0-9a-f]{32}")


class JobError(ValueError):
    """Error atribuible al usuario (archivo o configuración inválidos): se muestra tal cual."""


@dataclass
class Job:
    id: str
    dir: Path
    input_path: Path


@dataclass
class JobResult:
    job_id: str
    report: RunReport
    columns: list[str]
    preview: list[list[str]]


def supported_inputs() -> list[str]:
    return ReaderFactory.supported()


def available_filters() -> list[str]:
    return sorted(FILTER_REGISTRY)


def parse_filters(raw: str | None) -> list[dict]:
    """Convierte el texto del formulario en la lista de pasos del pipeline."""
    if not raw or not raw.strip():
        raise JobError("La configuración personalizada está vacía.")
    try:
        data = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise JobError(f"La configuración no es un JSON válido: {exc}") from exc
    steps = data.get("filters") if isinstance(data, dict) else data
    if not isinstance(steps, list) or not steps:
        raise JobError("Escribe una lista de filtros (o un objeto con la clave 'filters').")
    for i, step in enumerate(steps):
        if not isinstance(step, dict) or "type" not in step:
            raise JobError(f"El filtro #{i + 1} debe ser un objeto con la clave 'type'.")
    return steps


class JobService:
    def __init__(self, base_dir: Path | None = None, max_age_s: int = 3600):
        self.base_dir = Path(base_dir or Path(tempfile.gettempdir()) / "etl_web_jobs")
        self.base_dir.mkdir(parents=True, exist_ok=True)
        self.max_age_s = max_age_s

    # ---------- ciclo de vida de una ejecución ----------
    def new_job(self, original_name: str) -> Job:
        ext = Path(original_name).suffix.lower()
        if ext not in supported_inputs():
            raise JobError(f"Formato '{ext or 'sin extensión'}' no soportado. "
                           f"Usa: {', '.join(supported_inputs())}")
        self._purge_old()
        job_id = uuid.uuid4().hex
        job_dir = self.base_dir / job_id
        job_dir.mkdir()
        return Job(job_id, job_dir, job_dir / f"entrada{ext}")

    def discard(self, job: Job) -> None:
        shutil.rmtree(job.dir, ignore_errors=True)

    def run(self, job: Job, steps: list[dict] | None = None) -> JobResult:
        if not job.input_path.exists() or job.input_path.stat().st_size == 0:
            raise JobError("El archivo está vacío.")
        filters = self._build_filters(steps or DEFAULT_FILTERS)
        builder = (PipelineBuilder()
                   .read(str(job.input_path))
                   .write(str(job.dir / RESULT_STEM), FanOutWriter(OUTPUT_FORMATS))
                   .report(str(job.dir / REPORT_STEM), FanOutReport(REPORT_FORMATS)))
        for f in filters:
            builder.add(f)
        try:
            report = builder.build().run()
        except UnicodeDecodeError as exc:
            raise JobError("No se pudo leer el archivo: debe estar codificado en UTF-8.") from exc
        except (ET.ParseError, csv.Error, ValueError, TypeError, KeyError) as exc:
            raise JobError(f"No se pudo procesar el archivo: {exc}") from exc
        self._zip_results(job)
        columns, preview = self._preview(job)
        return JobResult(job.id, report, columns, preview)

    # ---------- descargas ----------
    def download_path(self, job_id: str, name: str) -> Path | None:
        """Ruta segura de un resultado, o None. Valida id y nombre (evita path traversal)."""
        if not _JOB_ID.fullmatch(job_id) or name not in _ALLOWED:
            return None
        path = self.base_dir / job_id / name
        return path if path.is_file() else None

    # ---------- internos ----------
    @staticmethod
    def _build_filters(steps: list[dict]):
        try:
            return [build_filter(s) for s in steps]
        except KeyError as exc:
            raise JobError(f"A un filtro le falta el parámetro obligatorio {exc}.") from exc
        except ValueError as exc:       # p. ej. "Filtro desconocido 'x'. Disponibles: ..."
            raise JobError(str(exc)) from exc
        except TypeError as exc:        # parámetros que el filtro no acepta
            raise JobError(f"Un filtro tiene parámetros incorrectos: {exc}") from exc

    @staticmethod
    def _zip_results(job: Job) -> None:
        with zipfile.ZipFile(job.dir / ZIP_NAME, "w", zipfile.ZIP_DEFLATED) as z:
            for name, _, _ in DOWNLOADS:
                if name != ZIP_NAME:
                    z.write(job.dir / name, arcname=name)

    @staticmethod
    def _preview(job: Job) -> tuple[list[str], list[list[str]]]:
        with open(job.dir / f"{RESULT_STEM}.json", encoding="utf-8") as f:
            rows = json.load(f)
        columns = list(dict.fromkeys(k for r in rows for k in r))
        shown = [["" if r.get(c) is None else str(r.get(c)) for c in columns]
                 for r in rows[:PREVIEW_ROWS]]
        return columns, shown

    def _purge_old(self) -> None:
        limit = time.time() - self.max_age_s
        for d in self.base_dir.iterdir():
            if d.is_dir() and d.stat().st_mtime < limit:
                shutil.rmtree(d, ignore_errors=True)
