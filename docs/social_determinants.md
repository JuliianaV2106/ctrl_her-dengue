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
