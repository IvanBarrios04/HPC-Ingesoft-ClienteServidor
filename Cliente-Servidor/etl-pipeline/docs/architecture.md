# Arquitectura y UML

**Estilo principal:** Pipes and Filters. Los filtros solo se comunican a través del contrato `Record`
(`list[Record] -> list[Record]`). Los puertos `Reader` / `Writer` / `ReportWriter` viven en `core/ports.py` (pertenecen al núcleo) y
aíslan la E/S; los adaptadores (`etl.adapters`) los implementan y dependen del núcleo, nunca al revés.
`Record` es inmutable: cada filtro produce registros nuevos con `evolve()` en vez de mutar la entrada.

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

    class Validator {
        <<abstract>>
        -Validator next
        +set_next(v) Validator
        +validate(record) str
        #_check(record) str
    }
    class RequiredValidator
    class RangeValidator
    class PatternValidator
    class ValidationFilter {
        -Validator chain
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
    Filter <|-- ValidationFilter
    Validator <|-- RequiredValidator
    Validator <|-- RangeValidator
    Validator <|-- PatternValidator
    Validator o-- Validator : next (Chain of Responsibility)
    ValidationFilter o-- Validator : chain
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

## Interfaz web (adaptador primario)

`etl/web/` es una capa externa que **usa** el motor, igual que `main.py`; el motor no sabe que existe.

```
Navegador ─► web/app.py (HTTP) ─► web/service.py (JobService) ─► PipelineBuilder ─► Pipeline
                                                                      │
                          FanOutWriter / FanOutReport  ◄──────────────┘  (escriben CSV+JSON y JSON+MD)
```

- `web/app.py` solo traduce HTTP ↔ servicio (rutas, validación de entrada, descargas seguras).
- `web/service.py` no depende de Flask: guarda el archivo, arma el pipeline con el Builder, lo ejecuta y empaqueta resultados.
- `web/templates/` y `web/static/` (CSS, JS y fuentes) son solo presentación: no contienen reglas de limpieza. En el resultado, la sección «Por dónde pasaron tus datos» dibuja el estilo en pantalla: una fila por filtro, con barra proporcional a las filas que sobreviven (`StepReport`).
- `adapters/fanout.py`: `FanOutWriter` y `FanOutReport` implementan los mismos puertos (`Writer`, `ReportWriter`) y delegan en varios escritores. El motor sigue viendo **un** `Writer` (LSP/DIP), por eso no se modificó.
- El `PipelineBuilder` aceptó un `writer` opcional (`write(path, writer=None)`); sin él, la factoría elige por extensión como antes.

## Justificación de patrones

| Patrón | Problema de arquitectura que resuelve | Dónde |
|---|---|---|
| Factory (registro por extensión) | Evita `if/switch` por formato en el motor; agregar un formato = una clase con `@register` | `adapters/factory.py` |
| Strategy | Cambiar el algoritmo de outliers (Z-score, IQR) sin tocar `OutlierFilter` | `strategies/outlier.py` |
| Builder | Armar el pipeline paso a paso (código o config), validando todo en `build()` | `core/builder.py` |
| Chain of Responsibility | Pasar cada registro por validadores encadenados, cortando en el primer error; agregar una regla = clase + registro, sin tocar el filtro | `validators/`, `filters/validation.py` |
| Composite (en E/S) | `FanOutWriter`/`FanOutReport`: tratar varios escritores como uno solo para entregar todos los formatos en una ejecución | `adapters/fanout.py` |
| Composite (extra) | Agrupar filtros en sub-pipelines reutilizables que siguen siendo un `Filter` (LSP) | `filters/composite.py` |

> Nota para la defensa: la Factory es una variante basada en registro (más idiomática en Python) del
> Factory Method. La variante clásica usaría subclases creadoras (`CsvReaderCreator`...).

## Reglas del estilo (verificadas automáticamente en `tests/test_architecture.py`)

- `Record` es inmutable; ningún filtro modifica su entrada.
- Los puertos están en `core/ports.py`; `core/` no importa `adapters/` salvo el `builder.py` (raíz de composición).
- `Pipeline` no importa ningún filtro, estrategia ni formato concreto.
- Los filtros no importan adaptadores de E/S ni el motor.
- Los filtros no se conocen entre sí (solo el Composite compone otros filtros).
- `core/` solo conoce concretos en `builder.py` (raíz de composición).
- El motor no contiene condicionales por extensión ni por tipo de filtro.
- `etl/web` es capa externa: nadie fuera de ella la importa; no usa lectores/escritores concretos, estrategias, validadores ni `Pipeline` directamente (solo el Builder).
- `web/service.py` no depende de Flask.

## Principios SOLID: dónde se ven

- **SRP:** cada filtro hace una sola cosa; `Pipeline` solo orquesta.
- **OCP:** nuevo filtro/formato/estrategia = clase nueva + registro, sin modificar el motor.
- **LSP:** todo `Filter` es intercambiable, incluido `CompositeFilter`.
- **DIP:** `Pipeline` depende de `Reader`, `Writer`, `ReportWriter` y `Filter` (abstracciones).
