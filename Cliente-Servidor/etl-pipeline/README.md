# ETL Pipeline (Pipes and Filters)

Motor ETL con filtros de limpieza desacoplados. Proyecto Final 1 – IS294.

## Uso
```bash
pip install -r requirements.txt            # solo si usas configuraciones .yaml
python main.py config/pipeline.example.json
python main.py config/pipeline.xml_to_csv.yaml --report data/mi_reporte.md
python main.py --list-filters
python -m unittest discover -s tests
```

Entradas: `.csv`, `.json`, `.xml`. Salidas: `.csv`, `.json`. Reporte: `.json` o `.md`.

## Filtros disponibles
| type | Qué hace | params |
|---|---|---|
| `trim` | Quita espacios sobrantes | – |
| `case` | lower / upper / title | `columns`, `mode` |
| `numeric_cast` | Convierte a número (inválido → nulo + incidencia) | `columns` |
| `impute_nulls` | Imputa nulos | `column`, `method` (mean/median/mode) |
| `normalize_date` | Unifica formatos de fecha | `column`, `out_format` |
| `drop_nulls` | Descarta registros sin columnas obligatorias | `columns` |
| `deduplicate` | Elimina duplicados | `keys` (opcional) |
| `outliers` | Elimina atípicos (Strategy) | `column`, `strategy` (zscore/iqr), `threshold`/`k` |
| `group` | Sub-pipeline (Composite) | `name`, `filters` |

## Uso programático (Builder)
```python
pipeline = (PipelineBuilder()
    .read("data/sample_dirty.csv")
    .add(TextTrimFilter())
    .add(NumericCastFilter(["age"]))
    .add(NullImputationFilter("age", "median"))
    .write("data/clean.json")
    .report("data/report.md")
    .build())
result = pipeline.run()
```

## Estructura
```
src/etl/core/        Record, Filter, Pipeline (motor), PipelineBuilder, config, métricas
src/etl/filters/     Filtros concretos, Composite y FILTER_REGISTRY
src/etl/strategies/  Estrategias de outliers (Strategy)
src/etl/adapters/    Puertos Reader/Writer/ReportWriter + Factory + implementaciones
config/              Pipelines declarativos (JSON / YAML)
docs/                architecture.md (UML), ai_log.md (bitácora de IA)
tests/               Filtros, adaptadores, end-to-end y reglas de arquitectura
```

## Agregar cosas sin tocar el motor
- **Filtro:** clase que herede de `Filter` + una línea en `FILTER_REGISTRY`.
- **Formato de entrada/salida/reporte:** clase con `@ReaderFactory.register(".ext")` (o Writer/Report).
- **Algoritmo de outliers:** clase que herede de `OutlierStrategy` + una línea en `STRATEGIES`.

Ver `docs/architecture.md` para el UML y la justificación de patrones.
