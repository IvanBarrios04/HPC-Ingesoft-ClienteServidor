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

## Diagrama de clases (plantUML)

```@startuml etl-pipeline-class-diagram
title Motor ETL: Pipes and Filters (diagrama de clases)

skinparam classAttributeIconSize 0
skinparam shadowing false
skinparam packageStyle rectangle
skinparam linetype ortho
hide empty members

' ============================================================
package "core  (motor y contratos)" as core #F5F5F5 {

  class Record <<frozen dataclass>> {
    +fields : dict
    +issues : tuple[str]
    +evolve(changes, issue) : Record
  }

  abstract class Filter {
    +label() : str
    {abstract} +process(records) : list[Record]
    {static} +from_config(params) : Filter
  }

  interface Reader <<port>> {
    +read(path) : list[Record]
  }
  interface Writer <<port>> {
    +write(records, path)
  }
  interface ReportWriter <<port>> {
    +write(report, path)
  }

  class Pipeline {
    +run() : RunReport
  }

  class PipelineBuilder <<Builder>> {
    +read(path) : PipelineBuilder
    +add(filter) : PipelineBuilder
    +write(path) : PipelineBuilder
    +report(path) : PipelineBuilder
    +build() : Pipeline
    {static} +from_dict(cfg) : Pipeline
    {static} +from_config(path) : Pipeline
  }

  class RunReport {
    +source : str
    +target : str
    +rows_in : int
    +rows_out : int
    +duration_s : float
    +issues : dict
    +columns : dict
    +to_dict() : dict
  }

  class StepReport {
    +filter_name : str
    +records_in : int
    +records_out : int
    +removed() : int
  }
}

' ============================================================
package "filters  (estaciones de limpieza)" as filters #E8F1FB {

  class TextTrimFilter
  class CaseNormalizationFilter {
    +columns
    +mode
  }
  class NumericCastFilter {
    +columns
  }
  class NullImputationFilter {
    +column
    +method
  }
  class DateNormalizationFilter {
    +column
    +out_format
  }
  class DropNullsFilter {
    +columns
  }
  class DuplicateRemovalFilter {
    +keys
  }
  class OutlierFilter {
    +column
    -strategy : OutlierStrategy
  }
  class ValidationFilter {
    -chain : Validator
    +drop : bool
  }
  class CompositeFilter <<Composite>> {
    -filters : list[Filter]
    +name : str
  }
  class "FILTER_REGISTRY" as Registry <<registro>> {
    "trim" → TextTrimFilter
    "outliers" → OutlierFilter
    "validate" → ValidationFilter
    ...
    build_filter(step) : Filter
  }
}

' ============================================================
package "strategies  (algoritmos intercambiables)" as strategies #FFF4E0 {

  abstract class OutlierStrategy <<Strategy>> {
    {abstract} +find_outliers(values) : set[int]
  }
  class IQRStrategy {
    +k : float
    +find_outliers(values)
  }
  class ZScoreStrategy {
    +threshold : float
    +find_outliers(values)
  }
}

' ============================================================
package "validators  (Chain of Responsibility)" as validators #EAF7EA {

  abstract class Validator <<Handler>> {
    -next : Validator
    +set_next(v) : Validator
    +validate(record) : str
    {abstract} #_check(record) : str
  }
  class RequiredValidator {
    +columns
  }
  class RangeValidator {
    +column
    +min
    +max
  }
  class PatternValidator {
    +column
    +regex
  }
}

' ============================================================
package "adapters  (E/S del exterior)" as adapters #FBEAEA {

  class CsvReader
  class JsonReader
  class XmlReader
  class CsvWriter
  class JsonWriter
  class JsonReport
  class MarkdownReport

  class ReaderFactory <<Factory>> {
    +register(ext)
    +create(path) : Reader
  }
  class WriterFactory <<Factory>> {
    +register(ext)
    +create(path) : Writer
  }
  class ReportFactory <<Factory>> {
    +register(ext)
    +create(path) : ReportWriter
  }
}

' ===================== HERENCIA / REALIZACIÓN ===================
Filter <|-- TextTrimFilter
Filter <|-- CaseNormalizationFilter
Filter <|-- NumericCastFilter
Filter <|-- NullImputationFilter
Filter <|-- DateNormalizationFilter
Filter <|-- DropNullsFilter
Filter <|-- DuplicateRemovalFilter
Filter <|-- OutlierFilter
Filter <|-- ValidationFilter
Filter <|-- CompositeFilter

OutlierStrategy <|-- IQRStrategy
OutlierStrategy <|-- ZScoreStrategy

Validator <|-- RequiredValidator
Validator <|-- RangeValidator
Validator <|-- PatternValidator

Reader <|.. CsvReader
Reader <|.. JsonReader
Reader <|.. XmlReader
Writer <|.. CsvWriter
Writer <|.. JsonWriter
ReportWriter <|.. JsonReport
ReportWriter <|.. MarkdownReport

' ===================== ASOCIACIONES =============================
' Pipeline solo conoce abstracciones
Pipeline o--> "1" Reader
Pipeline o--> "0..*" Filter : filtros ordenados
Pipeline o--> "1" Writer
Pipeline o--> "0..1" ReportWriter
Pipeline ..> RunReport : produce
RunReport *--> "0..*" StepReport

' Contrato de datos que viaja por las tuberías
Filter ..> Record : recibe y devuelve
Reader ..> Record : produce
Writer ..> Record : consume

' Strategy
OutlierFilter o--> "1" OutlierStrategy : strategy

' Chain of Responsibility
Validator o--> "0..1" Validator : next
ValidationFilter o--> "1" Validator : chain (primer eslabón)

' Composite
CompositeFilter o--> "1..*" Filter : filtros hijos

' Builder: crea el Pipeline y usa registro y factorías (raíz de composición)
PipelineBuilder ..> Pipeline : <<create>>
PipelineBuilder ..> Registry : build_filter()
PipelineBuilder ..> ReaderFactory
PipelineBuilder ..> WriterFactory
PipelineBuilder ..> ReportFactory

Registry ..> Filter : instancia

' Factory Method / Registro por extensión
ReaderFactory ..> Reader : <<create>>
WriterFactory ..> Writer : <<create>>
ReportFactory ..> ReportWriter : <<create>>

note right of Pipeline
  El motor NO importa filtros
  ni formatos concretos:
  solo depende de Filter,
  Reader, Writer y ReportWriter.
end note

note bottom of Record
  Inmutable: cada filtro
  devuelve registros nuevos
  con evolve().
end note

note bottom of ReaderFactory
  Registro por extensión
  (.csv, .json, .xml):
  elimina el if/switch.
end note

@enduml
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
