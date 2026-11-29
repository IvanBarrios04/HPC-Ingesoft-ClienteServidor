"""Interfaz web del motor ETL.  Uso:  python serve.py   ->  http://127.0.0.1:5000"""
import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent / "src"))


def main() -> int:
    ap = argparse.ArgumentParser(description="Interfaz web del motor ETL")
    ap.add_argument("--host", default="127.0.0.1", help="por defecto solo accesible desde este equipo")
    ap.add_argument("--port", type=int, default=5000)
    args = ap.parse_args()
    try:
        from etl.web.app import create_app
    except ImportError as exc:
        print(f"Falta una dependencia ({exc}). Ejecuta: pip install -r requirements.txt",
              file=sys.stderr)
        return 1
    print(f"Abre http://{args.host}:{args.port}  (Ctrl+C para detener)")
    create_app().run(host=args.host, port=args.port, debug=False)
    return 0


if __name__ == "__main__":
    sys.exit(main())
