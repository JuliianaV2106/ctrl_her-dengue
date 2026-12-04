# Determinantes sociales y contexto territorial

## Catálogo geográfico DIVIPOLA

- Fuente: [DIVIPOLA – Códigos municipios, DANE](https://www.datos.gov.co/d/gdxc-w37w).
- Descarga: [CSV del Portal Nacional de Datos Abiertos](https://www.datos.gov.co/resource/gdxc-w37w.csv?$limit=5000&$order=cod_mpio).
- Corte declarado: **30 de diciembre de 2024**. El portal distingue la última
  actualización de los datos (24 de enero de 2025) de la de los metadatos
  (24 de septiembre de 2026). Consulta: 4 de diciembre de 2026.
- Escala: entidad territorial de nivel municipal. La fuente contiene 1.122
  códigos: 1.103 etiquetados como municipio, 18 como área no municipalizada y
  uno como isla.

El comando `python -m dengue_equity.divipola` descarga el CSV la primera vez,
lo conserva en `data/raw/divipola_gdxc-w37w.csv` y comprueba la cobertura de
`data/processed/municipality_delay.csv`. La API publica un catálogo mutable.
El archivo local permite repetir la normalización sobre la misma descarga.

| Columna | Campo oficial | Interpretación |
|---|---|---|
| `municipality_code` | `cod_mpio` | Identificador de texto de cinco dígitos |
| `municipality` | `nom_mpio` | Nombre oficial de la entidad |
| `department` | `dpto` | Nombre oficial del departamento |
| `latitude` | `latitud` | Latitud del punto de referencia publicado, en grados |
| `longitude` | `longitud` | Longitud del punto de referencia publicado, en grados |

Las coordenadas sirven para situar las entidades en un mapa de puntos.
La fuente tabular no documenta en estos campos cómo se eligió cada punto.
El catálogo conserva todas las categorías oficiales. En el agregado SIVIGILA,
`88001` corresponde a una isla y `91405` y `91407` a áreas no municipalizadas.
Los 771 códigos distintos de SIVIGILA tienen correspondencia en este corte.

## Infraestructura sanitaria REPS

- Fuente: [Registro Especial de Prestadores y Sedes de Servicios de Salud, MinSalud](https://www.datos.gov.co/d/c36g-9fc2).
- Descarga: [API CSV de Datos Abiertos](https://www.datos.gov.co/resource/c36g-9fc2.csv).
- Corte de los registros: **12 de marzo de 2026**. El portal indica el
  17 de abril de 2026 como actualización de los datos y el 18 de mayo de
  2026 como actualización de los metadatos. Consulta: 4 de diciembre de 2026.
- Escala: municipio de ubicación de la sede. Uso exclusivo en el perfil
  territorial. El corte de 2026 queda excluido del entrenamiento y de la
  evaluación histórica de los modelos.

`python -m dengue_equity.reps` descarga `codigohabilitacionsede`,
`municipiosede` y `fecha_corte_reps`. Verifica el número de filas y el
corte antes de guardar `data/raw/reps_c36g-9fc2_2026-03-12.csv`.
Las ejecuciones posteriores reutilizan esa copia. La API es mutable.

`health_sites` cuenta identificadores únicos de habilitación de sede dentro de
cada `municipality_code`. La ubicación se toma de `municipiosede`, ya que un
prestador puede tener sedes en otros municipios. Se conservan los identificadores
de sede como texto, incluidos los tres identificadores del corte que contienen
una letra o un espacio interno. Las filas repetidas para la misma sede y
municipio cuentan una vez. El extracto observado incluye IPS, profesionales
independientes, entidades con objeto social diferente y transporte especial
de pacientes, aunque la ficha describe el conjunto como IPS.

Un cero indica ausencia de sedes registradas para un código del catálogo cuando
todos los registros tienen un código territorial válido. Un valor faltante
indica que el municipio tiene registros con identificador de sede ausente o en
conflicto, o que carece de registros asignables y existen sedes sin ubicación
válida en el extracto. En este último escenario, los conteos positivos
representan únicamente las sedes observadas y ubicables.

El corte contiene 76.821 sedes únicas. Se vincularon 76.816 a los 1.122 códigos
de DIVIPOLA, incluidos los 771 que aparecen en SIVIGILA. Cinco sedes están
registradas en REPS con el código `27086` (Belén de Bajirá), ausente del
catálogo DIVIPOLA utilizado. Se reportan aparte y quedan sin reasignar.

El indicador describe infraestructura registrada al corte. Por sí solo no
mide acceso efectivo, distancia de viaje, horarios, capacidad, utilización ni
disponibilidad de atención para dengue.

## Encuesta Nacional de Calidad de Vida (ECV) 2022

Se usa la edición 2022. El DANE publicó sus resultados el **20 de abril de
2023**. ANDA fecha los ZIP de vivienda y salud el 23 de mayo de 2023 y el de
condiciones del hogar el 4 de julio de 2023. La ficha actual de ANDA muestra
una actualización de mayo de 2024. Las fechas de los recursos y del boletín
corresponden a 2023. Esta edición precede el inicio de 2024 y los objetivos
de predicción `2024H2` y `2025`. La edición 2023 se difundió en 2024.
[Publicación ECV 2022](https://www.dane.gov.co/index.php/estadisticas-por-tema/salud/calidad-de-vida-ecv/encuesta-nacional-de-calidad-de-vida-ecv-2022) ·
[Recursos ANDA 2022](https://microdatos.dane.gov.co/index.php/catalog/793/get-microdata) ·
[Edición 2023](https://microdatos.dane.gov.co/index.php/catalog/827/data-dictionary)

`python -m dengue_equity.ecv` descarga y conserva tres ZIP en `data/raw/`:
[Datos de la vivienda](https://microdatos.dane.gov.co/index.php/catalog/793/download/22591),
[Salud](https://microdatos.dane.gov.co/index.php/catalog/793/download/22596) y
[Condiciones de vida del hogar y tenencia de bienes](https://microdatos.dane.gov.co/index.php/catalog/793/download/22714).
Se lee únicamente el CSV de cada ZIP. Salud usa Deflate64 y requiere
`inflate64`. Los ZIP permanecen fuera de Git.

### Indicadores y universos

El código departamental se toma de `P1_DEPARTAMENTO` en Vivienda y se une a
las observaciones por `DIRECTORIO`. Se conserva una fila por hogar en
Condiciones de vida y una por persona en Salud. Se usa el `FEX_C` de cada
observación dentro de su capítulo, con factores finitos y positivos. Los
indicadores se devuelven como proporciones de 0 a 1.

| Indicador | Numerador | Universo y respuestas válidas |
|---|---|---|
| `dept_income_insufficient` | `P9090=1`, ingresos insuficientes para gastos mínimos | Hogares con `P9090=1,2,3` |
| `dept_perceived_poverty` | `P5230=1`, percepción de pobreza | Hogares con `P5230=1,2`, respuesta de la jefatura o su pareja |
| `dept_uninsured` | `P6090=2`, sin afiliación a seguridad social en salud | Personas con `P6090=1,2`. Se excluye «no sabe». |
| `dept_poor_insurance_service` | `P6181=3,4`, servicio de la entidad de afiliación malo o muy malo | Personas afiliadas (`P6090=1`) con `P6181=1,2,3,4`. Se excluye «no sabe». |
| `dept_no_formal_care` | `P8563=3…8`, la acción principal fue distinta de acudir al seguro o a un profesional particular | Personas con problema de salud en los últimos 30 días sin hospitalización (`P5665=1`) y `P8563=1…8` |

Para cada departamento e indicador, se divide la suma de `FEX_C` de las
observaciones que cumplen el numerador por la suma de `FEX_C` de las
observaciones con respuesta válida dentro del universo. La auditoría devuelve
ambas sumas, el tamaño elegible, el tamaño válido y las respuestas faltantes o
excluidas. Un denominador nulo genera un valor faltante. Un numerador nulo
con denominador positivo produce cero. [Diccionario de Salud](https://microdatos.dane.gov.co/index.php/catalog/793/data-dictionary/F23?file_name=Salud) ·
[Diccionario de Condiciones de vida](https://microdatos.dane.gov.co/index.php/catalog/793/data-dictionary/F39?file_name=Condiciones+de+vida+del+hogar+y+tenencia+de+bienes)

### Cobertura y límites de uso

El procesamiento cubre **32 departamentos y Bogotá D.C.**, los 33 códigos
del catálogo DIVIPOLA. Incluye 87.878 viviendas, 88.328 hogares y 251.925
personas. Los cinco indicadores tienen denominador positivo en los 33
dominios. Se excluyeron 1.073 respuestas sin afiliación conocida y 4.962
respuestas sin calificación válida entre las personas afiliadas. El promedio
nacional ponderado de pobreza percibida es 50,6 %, consistente con el boletín.
El DANE solo desagrega San Andrés para cabecera. Las estimaciones usan
factores de expansión y no calculan errores estándar del diseño complejo.
[Boletín técnico ECV 2022](https://www.dane.gov.co/files/investigaciones/condiciones_vida/calidad_vida/2022/Boletin_Tecnico_ECV_2022.pdf)

La búsqueda de atención formal tiene 24 a 501 respuestas válidas por
departamento. Arauca y San Andrés tienen 25 cada uno y Vaupés tiene 24.
Se conserva como indicador exploratorio. `P6153` se evaluó como señal directa de costo, distancia o
dificultad de viaje (respuestas 4, 3 y 12). Su pregunta se aplica a quienes
declararon una acción principal distinta de la atención formal y cuenta con
1 a 164 respuestas válidas por departamento. Once dominios tienen menos
de 30. Se incluye en el diagnóstico y se excluye de las variables candidatas.
Se descartó el tiempo de cita, que mide desde la solicitud, y el de
urgencias, que mide desde la llegada. No se derivaron variables de confianza,
percepción de gravedad del dengue ni otros constructos psicosociales.

La evidencia sobre dengue identifica el acceso, los recursos económicos, la
calidad percibida y las prácticas de búsqueda de atención como factores
pertinentes. La ECV aproxima esas dimensiones para problemas de salud en
general. Son señales departamentales para explorar asociaciones. No describen
a pacientes con dengue ni a municipios y no miden el intervalo desde el
primer síntoma. Toda variable candidata debe justificar su aporte con
validación temporal. [Revisión sistemática sobre búsqueda de atención por dengue](https://doi.org/10.1111/tmi.13695)

## Generación del contexto municipal

Desde la raíz del repositorio, con las dependencias de `requirements.txt`,
ejecutar `python -m dengue_equity.municipality_context`. El comando obtiene o
reutiliza los insumos de `data/raw/`, comprueba la unión con el agregado
SIVIGILA disponible y escribe `data/processed/municipality_context.csv`.
El catálogo DIVIPOLA define las filas. REPS se une por `municipality_code`
y ECV por el código oficial de departamento, que corresponde a los dos
primeros dígitos del código DIVIPOLA municipal. Los faltantes se escriben
como celdas vacías. Los ceros de REPS conservan el significado definido arriba.

| Columnas | Tipo al leer el CSV | Uso previsto |
|---|---|---|
| `municipality_code` | Texto de cinco dígitos | Clave de unión, sin uso como predictor |
| `municipality`, `department` | Texto | Identificación y filtros del perfil territorial |
| `latitude`, `longitude` | Decimal en grados | Ubicación en el mapa |
| `health_sites` | Entero anulable | Solo perfil territorial. REPS 2026 se excluye del entrenamiento y de la evaluación histórica. |
| `dept_income_insufficient`, `dept_perceived_poverty`, `dept_uninsured`, `dept_poor_insurance_service` | Proporciones decimales entre 0 y 1 | Contexto y candidatos de ML sujetos a validación temporal |
| `dept_no_formal_care` | Proporción decimal entre 0 y 1 | Contexto y candidato exploratorio de ML por el tamaño reducido en algunos departamentos |

Al leer el CSV con pandas, usar `dtype={"municipality_code": "string", "health_sites": "Int64"}`.
Las cifras ECV repetidas entre municipios son una sola estimación por
departamento. Los indicadores no deben interpretarse como mediciones de cada
municipio ni de sus habitantes.
