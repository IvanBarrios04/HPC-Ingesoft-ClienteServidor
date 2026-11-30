Rol de la IA. Usamos la IA (Claude) como asistente y par programador, no como autora del proyecto. Las decisiones de diseño y la responsabilidad del resultado final son del equipo.

Lo que hicimos nosotros

Definimos la idea del programa: un motor ETL que limpia archivos CSV, JSON y XML mediante filtros configurables y genera un reporte de calidad.
Diseñamos la arquitectura: elegimos Pipes and Filters y definimos los límites entre núcleo, filtros, adaptadores y capa web.
Programamos el núcleo y los componentes del sistema, y decidimos qué patrones de diseño aplicar y por qué.
Revisamos y aprobamos cada propuesta de la IA antes de integrarla. Verificamos que respetara el estilo arquitectónico y los principios SOLID, y la corregimos cuando no lo hacía.

Lo que hizo la IA

Auditó el código recibido y señaló problemas de arquitectura: registros mutables, puertos fuera del núcleo y ausencia de validación.
Implementó las correcciones: Record inmutable, puertos en core/ports.py y Chain of Responsibility (validators/, ValidationFilter).
Diseñó e implementó la interfaz web (servicio, aplicación Flask, FanOutWriter, plantillas, CSS y JavaScript) y su rediseño visual.
Escribió pruebas nuevas (validadores, inmutabilidad, interfaz web y reglas de arquitectura adicionales).
Creó tres archivos de ejemplo adicionales.

Cómo mantuvimos el control

Los límites del estilo arquitectónico se comprueban con pruebas automáticas (tests/test_architecture.py), así que una propuesta de la IA que rompa el estilo hace fallar el proyecto.
Revisamos que el motor (Pipeline) dependiera solo de abstracciones y no de clases concretas.
Documentamos el proceso en docs/ai_log.md con el prompt, el problema detectado, la violación de principio o de estilo, y la corrección antes y después.
Podemos explicar y defender cada decisión de diseño, el código y las pruebas.

[
  {
    "type": "trim"
  },
  {
    "type": "group",
    "params": {
      "name": "numerico",
      "filters": [
        {
          "type": "numeric_cast",
          "params": {
            "columns": [
              "age",
              "salary"
            ]
          }
        },
        {
          "type": "impute_nulls",
          "params": {
            "column": "age",
            "method": "median"
          }
        }
      ]
    }
  },
  {
    "type": "validate",
    "params": {
      "drop": true,
      "rules": [
        {
          "type": "required",
          "columns": [
            "id",
            "name"
          ]
        },
        {
          "type": "range",
          "column": "age",
          "min": 18,
          "max": 70
        }
      ]
    }
  },
  {
    "type": "normalize_date",
    "params": {
      "column": "joined"
    }
  },
  {
    "type": "case",
    "params": {
      "columns": [
        "name"
      ],
      "mode": "title"
    }
  },
  {
    "type": "deduplicate",
    "params": {
      "keys": [
        "id"
      ]
    }
  },
  {
    "type": "outliers",
    "params": {
      "column": "salary",
      "strategy": "iqr",
      "k": 1.5
    }
  }
]. Cambia este por otro filtrado

Aquí tienes otra configuración. Usa las mismas columnas de los datos de muestra (id, name, age, joined, salary), así que puedes pegarla directo en la zona de personalizar.

json
[
  {"type": "trim"},
  {"type": "drop_nulls", "params": {"columns": ["id", "name"]}},
  {"type": "case", "params": {"columns": ["name"], "mode": "upper"}},
  {"type": "group", "params": {
    "name": "numerico",
    "filters": [
      {"type": "numeric_cast", "params": {"columns": ["age", "salary"]}},
      {"type": "impute_nulls", "params": {"column": "age", "method": "mean"}},
      {"type": "impute_nulls", "params": {"column": "salary", "method": "median"}}
    ]
  }},
  {"type": "validate", "params": {"drop": false, "rules": [
    {"type": "range", "column": "age", "min": 18, "max": 65},
    {"type": "range", "column": "salary", "min": 1, "max": 200000}
  ]}},
  {"type": "normalize_date", "params": {"column": "joined", "out_format": "%d/%m/%Y"}},
  {"type": "deduplicate", "params": {"keys": ["id", "name"]}},
  {"type": "outliers", "params": {"column": "salary", "strategy": "zscore", "threshold": 2.0}}
]

Lo probé con data/sample_dirty.csv y funciona. Entran 11 filas y salen 9: el deduplicado quita 1 y el Z-score quita 1 más. Además imputa 1 edad vacía con la media.

Qué cambia respecto a la tuya

Antes	Ahora
case en formato título (Ana)	case en mayúsculas (ANA)
Imputa solo age con la mediana	Imputa age con la media y salary con la mediana
validate elimina las filas que fallan (drop: true)	validate solo marca las filas (drop: false), y ya no exige id y name porque eso lo hace drop_nulls
required y un rango de edad de 18 a 70	Dos range: edad de 18 a 65 y salario de 1 a 200000
Fechas 2023-01-05 (%Y-%m-%d)	Fechas 05/01/2023 (%d/%m/%Y)
Duplicados solo por id	Duplicados por id y name
outliers con IQR (k 1.5)	outliers con Z-score (threshold 2.0, más estricto que el 3.0 por defecto)
Sin drop_nulls	drop_nulls al principio, para descartar filas sin id o name

Dos detalles que conviene saber:

Las filas inválidas no desaparecen. Con drop: false se conservan y quedan con la incidencia inválido: ... en el reporte. Cambia a true si prefieres eliminarlas.
El Z-score con 2.0 es más agresivo que el IQR de tu versión original. Con pocos datos puede eliminar valores que no son tan raros. Si ves que quita filas de más, sube el threshold a 2.5 o 3.0.

Si quieres otra variante, por ejemplo una más estricta o con más validaciones (patrones de texto, otras columnas), dime cuál y la armo.

Te paso los tres archivos: ejemplo_ventas.csv, ejemplo_estudiantes.json y ejemplo_sensores.xml. No toqué el código ni la carpeta data/. Los probé con el mismo servicio que usa la interfaz web, en modo básico y en personalizado.

Cada uno es de un tema distinto y trae problemas típicos de datos sucios. Todos usan solo formatos de fecha que el programa reconoce (2024-03-01, 02/03/2024 y March 4, 2024).

Archivo	Contenido	Problemas que trae
ejemplo_ventas.csv (16 filas)	Ventas de una tienda	Espacios sobrantes, categorías en mayúsculas y minúsculas mezcladas, N/A, un precio escrito como 1.250,00, unidades vacías y negativas, un duplicado y un precio de 99999
ejemplo_estudiantes.json (14 filas)	Estudiantes y promedios	Un promedio de 45 (error por 4.5), "3,8" con coma decimal, un correo cortado (mateo.vargas@), un nombre vacío, un duplicado y programas escritos de varias formas
ejemplo_sensores.xml (14 lecturas)	Sensores de temperatura y humedad	Una temperatura de 999 (sensor dañado), humedad de 250, humedad vacía, N/A, un duplicado y una ciudad escrita de cuatro formas. Incluye un &amp;, para comprobar que se lee como &
Qué debería salir
Archivo	Modo básico	Modo personalizado	Qué elimina la personalizada
Ventas	16 → 15	16 → 13	Unidades negativas, el duplicado y el precio 99999
Estudiantes	14 → 13	14 → 10	Promedio 45, correo inválido, nombre vacío y el duplicado
Sensores	14 → 13	14 → 11	Humedad 250, el duplicado y la temperatura 999

El modo básico solo quita espacios y duplicados. El personalizado necesita los filtros de abajo, que puedes pegar en el campo "Filtros en JSON".

Filtros para el modo personalizado

Ventas (CSV)

json
[
  {"type": "trim"},
  {"type": "numeric_cast", "params": {"columns": ["precio", "unidades"]}},
  {"type": "validate", "params": {"drop": true, "rules": [
    {"type": "required", "columns": ["id", "producto"]},
    {"type": "range", "column": "unidades", "min": 1}]}},
  {"type": "impute_nulls", "params": {"column": "precio", "method": "median"}},
  {"type": "impute_nulls", "params": {"column": "unidades", "method": "median"}},
  {"type": "normalize_date", "params": {"column": "fecha"}},
  {"type": "case", "params": {"columns": ["categoria"], "mode": "title"}},
  {"type": "deduplicate", "params": {"keys": ["id"]}},
  {"type": "outliers", "params": {"column": "precio", "strategy": "iqr", "k": 1.5}}
]

Estudiantes (JSON)

json
[
  {"type": "trim"},
  {"type": "numeric_cast", "params": {"columns": ["promedio"]}},
  {"type": "validate", "params": {"drop": true, "rules": [
    {"type": "required", "columns": ["id", "nombre"]},
    {"type": "range", "column": "promedio", "min": 0, "max": 5},
    {"type": "pattern", "column": "correo", "regex": "[^@\\s]+@[^@\\s]+\\.[A-Za-z]+"}]}},
  {"type": "impute_nulls", "params": {"column": "promedio", "method": "mean"}},
  {"type": "normalize_date", "params": {"column": "ingreso"}},
  {"type": "case", "params": {"columns": ["nombre"], "mode": "title"}},
  {"type": "case", "params": {"columns": ["programa"], "mode": "lower"}},
  {"type": "deduplicate", "params": {"keys": ["id"]}}
]

Sensores (XML)

json
[
  {"type": "trim"},
  {"type": "numeric_cast", "params": {"columns": ["temperatura", "humedad"]}},
  {"type": "validate", "params": {"drop": true, "rules": [
    {"type": "range", "column": "humedad", "min": 0, "max": 100}]}},
  {"type": "impute_nulls", "params": {"column": "temperatura", "method": "median"}},
  {"type": "impute_nulls", "params": {"column": "humedad", "method": "median"}},
  {"type": "normalize_date", "params": {"column": "fecha"}},
  {"type": "case", "params": {"columns": ["ciudad"], "mode": "title"}},
  {"type": "deduplicate", "params": {"keys": ["id"]}},
  {"type": "outliers", "params": {"column": "temperatura", "strategy": "zscore", "threshold": 2.5}}
]
Tres detalles para la demostración
Orden de los filtros: en los tres, validate va antes de impute_nulls. Si imputaras primero, el promedio 45 entraría en la media de los estudiantes y la contaminaría.
Los números con coma decimal no se convierten. "3,8" y 1.250,00 no se leen como número: el programa los marca como "valor no numérico" y los trata como vacíos (en estudiantes, el promedio imputado es 4.15). Es un buen caso para mostrar en el reporte de incidencias.
Corregí un error mío antes de entregarte los archivos. En la primera versión del CSV, el filtro de outliers eliminaba también la silla de 210, que es un precio legítimo. Le bajé el precio a 120 para que solo se elimine el 99999.
Ejemplo ventas
Tabla
·CSV
Ejemplo estudiantes
Código
·JSON
Ejemplo sensores
Código
·XML

Ahora quiero que mejores el diseño frontend

Primero reviso la guía de diseño frontend disponible antes de tocar las plantillas.

Chromium bloquea el puerto 5061 por ser "inseguro" (un detalle del navegador, no del proyecto). Uso otro puerto.

Rediseñé el frontend y lo dejé en etl-pipeline.zip. Lo revisé en Chromium con capturas en escritorio, móvil, modo claro y oscuro. Los 58 tests pasan (antes 54).

Idea de diseño

El color significa algo. Verde azulado es el dato limpio o conservado, y ocre sedimento es el dato sucio o eliminado. Aparece igual en la portada, en las barras y en los contadores.

Portada. En lugar de un titular genérico, a la derecha hay una fila de datos "antes y después":  ana pérez pasa a Ana Pérez, la fecha cambia de 15/01/2023 a 2023-01-15 y el vacío se rellena con la mediana. Así se entiende qué hace la herramienta sin leer nada. Lo que sube y configura el usuario está en un solo panel, con estos cambios:

Zona de arrastre: acepta arrastrar y soltar, muestra nombre, tamaño y formato, y rechaza extensiones no compatibles antes de enviar.
Modo de limpieza: un selector Básica / Personalizada.
Filtros personalizados: el JSON se valida mientras escribes ("JSON válido: 7 filtros") y hay un botón para restaurar el ejemplo.
Envío: el botón cambia a "Limpiando…" y evita el doble clic.

Resultado. Es lo más importante y lo que más puedes usar en la defensa:

Descargas primero, con una descripción simple de cada archivo ("para abrir en Excel o cargar en una herramienta de BI").
"Por dónde pasaron tus datos": la arquitectura Pipes and Filters dibujada. Cada filtro es una fila con una barra proporcional a las filas que sobreviven, y un tramo ocre muestra las que ese filtro eliminó. Se ve de un vistazo que el duplicado y el outlier fueron los pasos que quitaron filas. Es el único movimiento de la página: las barras crecen una vez al cargar, y se desactiva si el usuario prefiere menos animación.
Incidencias, vista previa con encabezado fijo y un perfil de columnas plegable que antes no se mostraba.
Decisiones
Tipografía: Bricolage Grotesque para títulos e IBM Plex Sans para texto y tablas. Las incluí en el proyecto (77 KB, con tildes y ñ verificadas, licencia OFL con su archivo), así que se ven igual sin internet.
Descartado a propósito: el fondo crema con terracota, el modo oscuro con verde ácido, las tarjetas idénticas con sombra, las etiquetas en mayúsculas y las flechas en los botones.
Accesibilidad: foco visible con teclado, contraste cuidado en ambos temas, estados de error anunciados, y la tabla de vista previa se puede recorrer con teclado.
Textos: en español sencillo y con verbos de acción ("Limpiar archivo", "Descargar"). Los errores explican qué falló y qué hacer, y conservan lo que el usuario escribió.
Errores que encontré al revisar las capturas
Pastilla vacía en la zona de arrastre. El estado "archivo elegido" quedaba visible aunque no hubiera archivo. Ya está corregido.
Hueco bajo el campo de aviso cuando estaba vacío, también corregido.
División por cero: el gráfico de barras fallaba con un archivo que solo tuviera encabezados. Ya hay una prueba que lo cubre.
Limitaciones
Nombres de filtro técnicos. En el gráfico aparecen como TextTrimFilter o DuplicateRemovalFilter. Los dejé así porque coinciden con tu código y facilitan explicarlo. Si prefieres nombres en lenguaje natural ("Quitar espacios"), se pueden añadir en una línea por filtro.
No probé Safari, Firefox ni lectores de pantalla, solo Chromium. El diseño usa CSS estándar, pero conviene que lo veas en el navegador que usarás para presentar.
El selector de archivos no se conserva tras un error. Es una restricción del navegador, y el aviso lo indica.
