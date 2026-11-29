"""CLI del motor ETL.  Uso:  python main.py config/pipeline.example.json"""
import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent / "src"))
from etl.core.builder import PipelineBuilder  # noqa: E402
from etl.core.config import load_config  # noqa: E402
from etl.filters import FILTER_REGISTRY  # noqa: E402


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Motor ETL (Pipes and Filters)")
    ap.add_argument("config", nargs="?", help="archivo .json / .yaml del pipeline")
    ap.add_argument("--report", help="ruta del reporte (.json o .md); sobreescribe la config")
    ap.add_argument("--list-filters", action="store_true", help="lista los filtros disponibles")
    args = ap.parse_args(argv)

    if args.list_filters:
        print("\n".join(sorted(FILTER_REGISTRY)))
        return 0
    if not args.config:
        ap.error("falta el archivo de configuración")
    try:
        cfg = load_config(args.config)
        if args.report:
            cfg["report"] = args.report
        result = PipelineBuilder.from_dict(cfg).run()
    except (ValueError, FileNotFoundError, RuntimeError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1

    print(f"{result.source} -> {result.target}")
    for s in result.steps:
        print(f"  {s.filter_name:28} {s.records_in:>4} -> {s.records_out:>4}")
    print(f"Filas: {result.rows_in} -> {result.rows_out} en {result.duration_s}s")
    if cfg.get("report"):
        print(f"Reporte: {cfg['report']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
