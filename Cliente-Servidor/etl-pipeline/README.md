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

## Interfaz web

```bash
pip install -r requirements.txt     # instala Flask (y PyYAML)
python serve.py                     # abre http://127.0.0.1:5000
```

1. Sube un `.csv`, `.json` o `.xml` desde tu equipo (hay archivos de ejemplo descargables en la página).
2. Elige limpieza **básica** (trim + duplicados) o **personalizada** (lista de filtros en JSON).
3. Descarga los resultados: datos limpios en **CSV** y **JSON**, reporte en **JSON** y **Markdown**, o todo en un **ZIP**.

El diseño es responsive y respeta el modo claro u oscuro de tu sistema. Las fuentes (Bricolage Grotesque e IBM Plex Sans, licencia OFL) vienen incluidas en `src/etl/web/static/fonts/`, así que funciona sin internet.

La interfaz solo escucha en tu equipo (`127.0.0.1`). Los resultados se guardan en una carpeta temporal y se borran tras una hora.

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
| `validate` | Valida con cadena de reglas (Chain of Responsibility) | `rules` (required/range/pattern), `drop` |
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
src/etl/core/        Record (inmutable), Filter, puertos, Pipeline (motor), PipelineBuilder, config, métricas
src/etl/validators/  Chain of Responsibility: validadores encadenables
src/etl/filters/     Filtros concretos, Composite y FILTER_REGISTRY
src/etl/strategies/  Estrategias de outliers (Strategy)
src/etl/adapters/    Factory + implementaciones de los puertos (lectores, escritores, reportes, FanOut)
src/etl/web/         Interfaz web (adaptador primario): app Flask, servicio y plantillas
serve.py             Arranca la interfaz web
config/              Pipelines declarativos (JSON / YAML)
docs/                architecture.md (UML), ai_log.md (bitácora de IA)
tests/               Filtros, adaptadores, end-to-end y reglas de arquitectura
```

## Agregar cosas sin tocar el motor
- **Filtro:** clase que herede de `Filter` + una línea en `FILTER_REGISTRY`.
- **Formato de entrada/salida/reporte:** clase con `@ReaderFactory.register(".ext")` (o Writer/Report).
- **Algoritmo de outliers:** clase que herede de `OutlierStrategy` + una línea en `STRATEGIES`.

Ver `docs/architecture.md` para el UML y la justificación de patrones.
