"""Carga y validación de configuración (JSON o YAML) sin if/switch por formato."""
import json
from pathlib import Path


def _load_json(path: str) -> dict:
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def _load_yaml(path: str) -> dict:
    try:
        import yaml
    except ImportError as exc:
        raise RuntimeError("Para usar YAML instala PyYAML: pip install pyyaml") from exc
    with open(path, encoding="utf-8") as f:
        return yaml.safe_load(f)


_LOADERS = {".json": _load_json, ".yaml": _load_yaml, ".yml": _load_yaml}


def validate_config(cfg: dict) -> dict:
    missing = [k for k in ("input", "output", "filters") if k not in cfg]
    if missing:
        raise ValueError(f"Configuración incompleta, faltan: {missing}")
    if not isinstance(cfg["filters"], list):
        raise ValueError("'filters' debe ser una lista")
    for i, step in enumerate(cfg["filters"]):
        if "type" not in step:
            raise ValueError(f"filters[{i}] no tiene 'type'")
    return cfg


def load_config(path: str) -> dict:
    ext = Path(path).suffix.lower()
    try:
        loader = _LOADERS[ext]
    except KeyError:
        raise ValueError(f"Formato de configuración no soportado: '{ext}'")
    return validate_config(loader(path))
