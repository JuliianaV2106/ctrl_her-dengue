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
