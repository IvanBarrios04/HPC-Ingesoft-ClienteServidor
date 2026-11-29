from etl.core.filter import Filter
from etl.filters.basic import (CaseNormalizationFilter, DateNormalizationFilter,
                               DropNullsFilter, DuplicateRemovalFilter,
                               NullImputationFilter, NumericCastFilter, TextTrimFilter)
from etl.filters.composite import CompositeFilter
from etl.filters.outlier_filter import OutlierFilter
from etl.filters.validation import ValidationFilter

# Registro: agregar un filtro nuevo = una línea aquí (el motor no se toca).
FILTER_REGISTRY: dict[str, type[Filter]] = {
    "trim": TextTrimFilter,
    "case": CaseNormalizationFilter,
    "numeric_cast": NumericCastFilter,
    "impute_nulls": NullImputationFilter,
    "normalize_date": DateNormalizationFilter,
    "drop_nulls": DropNullsFilter,
    "deduplicate": DuplicateRemovalFilter,
    "outliers": OutlierFilter,
    "validate": ValidationFilter,
    "group": CompositeFilter,
}


def build_filter(step: dict) -> Filter:
    kind = step["type"]
    if kind not in FILTER_REGISTRY:
        raise ValueError(f"Filtro desconocido '{kind}'. Disponibles: {sorted(FILTER_REGISTRY)}")
    return FILTER_REGISTRY[kind].from_config(step.get("params", {}))
