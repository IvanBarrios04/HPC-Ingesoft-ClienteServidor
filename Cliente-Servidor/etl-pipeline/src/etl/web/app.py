"""Adaptador primario (web): traduce HTTP <-> servicio. Sin lógica de limpieza aquí."""
import json
from pathlib import Path

from flask import Flask, abort, render_template, request, send_from_directory

from etl.web.service import (DEFAULT_FILTERS, DOWNLOADS, JobError, JobService, available_filters,
                             parse_filters, supported_inputs)

ROOT = Path(__file__).resolve().parents[3]
MAX_UPLOAD_MB = 10


def _example_filters(config_path: Path) -> list[dict]:
    """Ejemplo editable para la configuración personalizada (el de config/, si existe)."""
    try:
        return json.loads(config_path.read_text(encoding="utf-8"))["filters"]
    except (OSError, KeyError, ValueError):
        return DEFAULT_FILTERS


def create_app(jobs_dir: str | Path | None = None, data_dir: str | Path | None = None) -> Flask:
    app = Flask(__name__)
    app.config["MAX_CONTENT_LENGTH"] = MAX_UPLOAD_MB * 1024 * 1024
    service = JobService(Path(jobs_dir) if jobs_dir else None)
    data_dir = Path(data_dir) if data_dir else ROOT / "data"
    example = json.dumps(_example_filters(ROOT / "config" / "pipeline.example.json"),
                         indent=2, ensure_ascii=False)

    def page(status=200, **ctx):
        ctx.setdefault("mode", "auto")
        ctx.setdefault("config_text", example)
        ctx.setdefault("example", example)
        return render_template(
            "index.html", formats=supported_inputs(), filters=available_filters(),
            samples=sorted(p.name for p in data_dir.glob("sample_dirty.*")),
            max_mb=MAX_UPLOAD_MB, **ctx), status

    @app.get("/")
    def index():
        return page()

    @app.post("/process")
    def process():
        mode = request.form.get("mode", "auto")
        config_text = request.form.get("config", example)
        upload, job = request.files.get("file"), None
        try:
            if not upload or not upload.filename:
                raise JobError("Selecciona un archivo para procesar.")
            steps = parse_filters(config_text) if mode == "custom" else None
            job = service.new_job(upload.filename)
            upload.save(job.input_path)
            result = service.run(job, steps)
        except JobError as exc:
            if job:
                service.discard(job)
            return page(400, error=str(exc), mode=mode, config_text=config_text)
        return render_template("result.html", result=result, filename=upload.filename,
                               downloads=DOWNLOADS)

    @app.get("/jobs/<job_id>/<name>")
    def download(job_id, name):
        path = service.download_path(job_id, name)
        if path is None:
            abort(404)
        return send_from_directory(path.parent, path.name, as_attachment=True)

    @app.get("/samples/<name>")
    def sample(name):
        if name not in {p.name for p in data_dir.glob("sample_dirty.*")}:
            abort(404)
        return send_from_directory(data_dir, name, as_attachment=True)

    @app.errorhandler(413)
    def too_large(_):
        return page(413, error=f"El archivo supera el límite de {MAX_UPLOAD_MB} MB.")

    return app
