# Arquitectura y UML

**Estilo principal:** Pipes and Filters. Los filtros solo se comunican a través del contrato `Record`
(`list[Record] -> list[Record]`). Los puertos `Reader` / `Writer` / `ReportWriter` aíslan la E/S
(detalle interno, no un segundo estilo).

## Flujo de datos

```
archivo sucio → Reader (Factory) → [Filtro 1] → [Filtro 2] → ... → [Filtro N] → Writer (Factory)
                                                                          └→ RunReport → ReportWriter (JSON/MD)
```

## Diagrama de clases (Mermaid)

```mermaid
classDiagram
    direction LR

    class Record {
        +dict fields
        +list issues
    }

    class Pipeline {
        -Reader reader
        -list~Filter~ filters
        -Writer writer
        -ReportWriter reportWriter
        +run() RunReport
    }
    class PipelineBuilder {
        +read(path) PipelineBuilder
        +add(filter) PipelineBuilder
        +write(path) PipelineBuilder
        +report(path) PipelineBuilder
        +build() Pipeline
        +from_dict(cfg)$ Pipeline
        +from_config(path)$ Pipeline
    }
    class RunReport {
        +int rows_in
        +int rows_out
        +list~StepReport~ steps
        +dict issues
        +dict columns
    }

    class Filter {
        <<abstract>>
        +label str
        +process(records) list~Record~
        +from_config(params)$ Filter
    }
    class TextTrimFilter
    class CaseNormalizationFilter
    class NumericCastFilter
    class NullImputationFilter
    class DateNormalizationFilter
    class DropNullsFilter
    class DuplicateRemovalFilter
    class OutlierFilter {
        -OutlierStrategy strategy
    }
    class CompositeFilter {
        -list~Filter~ filters
    }

    class OutlierStrategy {
        <<abstract>>
        +find_outliers(values) set~int~
    }
    class ZScoreStrategy
    class IQRStrategy

    class Reader {
        <<abstract>>
        +read(path) list~Record~
    }
    class CsvReader
    class JsonReader
    class XmlReader
    class Writer {
        <<abstract>>
        +write(records, path)
    }
    class CsvWriter
    class JsonWriter
    class ReportWriter {
        <<abstract>>
        +write(report, path)
    }
    class JsonReport
    class MarkdownReport

    class ReaderFactory {
        +register(ext)$
        +create(path)$ Reader
    }
    class WriterFactory {
        +create(path)$ Writer
    }
    class ReportFactory {
        +create(path)$ ReportWriter
    }

    Filter <|-- TextTrimFilter
    Filter <|-- CaseNormalizationFilter
    Filter <|-- NumericCastFilter
    Filter <|-- NullImputationFilter
    Filter <|-- DateNormalizationFilter
    Filter <|-- DropNullsFilter
    Filter <|-- DuplicateRemovalFilter
    Filter <|-- OutlierFilter
    Filter <|-- CompositeFilter
    CompositeFilter o-- Filter : Composite

    OutlierStrategy <|-- ZScoreStrategy
    OutlierStrategy <|-- IQRStrategy
    OutlierFilter o-- OutlierStrategy : Strategy

    Reader <|-- CsvReader
    Reader <|-- JsonReader
    Reader <|-- XmlReader
    Writer <|-- CsvWriter
    Writer <|-- JsonWriter
    ReportWriter <|-- JsonReport
    ReportWriter <|-- MarkdownReport

    ReaderFactory ..> Reader : crea
    WriterFactory ..> Writer : crea
    ReportFactory ..> ReportWriter : crea

    PipelineBuilder ..> Pipeline : construye
    PipelineBuilder ..> ReaderFactory
    PipelineBuilder ..> WriterFactory
    PipelineBuilder ..> ReportFactory
    Pipeline o-- Filter
    Pipeline o-- Reader
    Pipeline o-- Writer
    Pipeline o-- ReportWriter
    Pipeline ..> RunReport : produce
    Filter ..> Record : recibe/devuelve
```

## Justificación de patrones

| Patrón | Problema de arquitectura que resuelve | Dónde |
|---|---|---|
| Factory (registro por extensión) | Evita `if/switch` por formato en el motor; agregar un formato = una clase con `@register` | `adapters/factory.py` |
| Strategy | Cambiar el algoritmo de outliers (Z-score, IQR) sin tocar `OutlierFilter` | `strategies/outlier.py` |
| Builder | Armar el pipeline paso a paso (código o config), validando todo en `build()` | `core/builder.py` |
| Composite (extra) | Agrupar filtros en sub-pipelines reutilizables que siguen siendo un `Filter` (LSP) | `filters/composite.py` |

> Nota para la defensa: la Factory es una variante basada en registro (más idiomática en Python) del
> Factory Method. La variante clásica usaría subclases creadoras (`CsvReaderCreator`...).

## Reglas del estilo (verificadas automáticamente en `tests/test_architecture.py`)

- `Pipeline` no importa ningún filtro, estrategia ni formato concreto.
- Los filtros no importan adaptadores de E/S ni el motor.
- Los filtros no se conocen entre sí (solo el Composite compone otros filtros).
- `core/` solo conoce concretos en `builder.py` (raíz de composición).
- El motor no contiene condicionales por extensión ni por tipo de filtro.

## Principios SOLID: dónde se ven

- **SRP:** cada filtro hace una sola cosa; `Pipeline` solo orquesta.
- **OCP:** nuevo filtro/formato/estrategia = clase nueva + registro, sin modificar el motor.
- **LSP:** todo `Filter` es intercambiable, incluido `CompositeFilter`.
- **DIP:** `Pipeline` depende de `Reader`, `Writer`, `ReportWriter` y `Filter` (abstracciones).
