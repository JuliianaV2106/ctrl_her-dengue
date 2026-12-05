# DengueEquity

**Otros predicen dónde habrá dengue. DengueEquity muestra dónde la consulta médica está llegando tarde.**

Herramienta para que las secretarías municipales y departamentales de salud identifiquen
desigualdades territoriales en los tiempos de consulta de pacientes con dengue y decidan
dónde y cómo intervenir primero.

Proyecto del equipo **ctrl+HER** · Hackathon Loka × WIE ICESI 2026.

> **Aplicación:** [https://ctrlher-dengue-ci3bfmuqeh8gtrezywoxnc.streamlit.app/](https://ctrlher-dengue-ci3bfmuqeh8gtrezywoxnc.streamlit.app/)

## El problema

La fase crítica del dengue suele ocurrir [entre los días 3 y 7 de la enfermedad][msf]. En 2024 y
2025, **el 46 % de los pacientes reportados en Colombia consultó cuatro días o más después del
primer síntoma**. Esa demora cambia mucho de un municipio a otro y tiende a repetirse de un año
al siguiente.

Las herramientas de alerta existentes se concentran en anticipar cuándo aumentarán los casos.
DengueEquity busca complementarlas con una pregunta distinta: ¿en qué territorios se consulta
más tarde y qué condiciones acompañan esa demora?

## Qué hace

- **Mapa** de municipios según su proporción de consulta tardía, con filtro por departamento.
- **Ranking municipal** para priorizar con recursos limitados, y comparación de métodos.
- **Perfil territorial** con condiciones sociales, económicas y de acceso a salud.
- **Estrategias diferenciadas** de intervención y comunicación, según la barrera probable.

Los umbrales de consulta tardía (3, 4 o 5 días) y el mínimo de casos por municipio se eligen en
la barra lateral. Nunca se muestran grupos de menos de 10 casos.

## Fundamento: Determinantes Sociales de la Salud

El proyecto parte de los [Determinantes Sociales de la Salud][dss]: las condiciones en que las
personas nacen, viven y trabajan influyen en su salud y en su acceso a la atención. Por eso la
demora se analiza como una **desigualdad entre territorios** y no como un descuido del paciente.

| Dimensión | Variables | Escala | Estado |
|---|---|---|---|
| Social y económica | Estrato, zona, pertenencia étnica | Municipio, agregadas desde SIVIGILA | Disponibles |
| Sanitaria | Régimen de salud | Municipio, agregada desde SIVIGILA | Disponible |
| Sanitaria | Sedes de servicios de salud (REPS 2026) | Entidad de nivel municipal | Solo para el perfil territorial |
| Social, económica y sanitaria | Ingresos insuficientes, pobreza percibida, afiliación, valoración del servicio y búsqueda de atención (ECV 2022) | Departamento | Disponibles en el perfil y como candidatas para modelos, sujetas a validación temporal |

Los datos de la ECV describen al departamento. **No se atribuyen a un municipio ni a un paciente.**

## Datos

| Fuente | Uso |
|---|---|
| [SIVIGILA, INS](https://portalsivigila.ins.gov.co/) | Casos de dengue (210) y dengue grave (220), 2024 y 2025 |
| [DIVIPOLA, DANE](https://www.datos.gov.co/d/gdxc-w37w) | Códigos y coordenadas de los municipios |
| [REPS, MinSalud](https://www.datos.gov.co/d/c36g-9fc2) | Sedes inscritas al 12 de marzo de 2026 para el perfil territorial |
| [ECV 2022, DANE](https://microdatos.dane.gov.co/index.php/catalog/793/get-microdata) | Cinco indicadores departamentales ponderados |

### Auditoría de SIVIGILA

| Revisión | Resultado |
|---|---|
| Registros revisados | 434.485 |
| Fechas de síntomas o consulta vacías | 0 |
| Consultas anteriores al primer síntoma | 0 |
| Demoras de más de 14 días | 2.624 (0,6 %) |
| Posibles duplicados | 34 |
| Residencia en el exterior | 701 |
| Instituciones con más de la mitad de consultas el mismo día del primer síntoma | 23 de 1.102 con al menos 50 casos |
| Municipios con casos | 1.037 de 1.122 |
| Municipios con al menos 50 casos | 628 |
| Estabilidad de la demora municipal entre 2024 y 2025 | Correlación de Spearman de 0,71 en 282 municipios |

### Criterios

- **Demora:** días entre el inicio de síntomas y la fecha de consulta.
- **Consulta tardía:** cuatro días o más. El análisis se repite con tres y cinco días.
- **Exclusiones:** demoras de más de 14 días, posibles duplicados y residencia en el exterior.
- **Registros dudosos:** las instituciones señaladas se marcan. Los resultados se calculan con y
  sin ellas para medir su efecto.
- **Privacidad:** los microdatos no se publican. El repositorio solo incluye datos agregados, sin
  grupos de menos de 10 casos.

## Método

1. **Unidad de análisis:** municipio de residencia.
2. **Entrenamiento:** datos de 2024. Las variables salen del primer semestre y la demora que se
   quiere predecir, del segundo.
3. **Evaluación:** 2025 completo, usando solo información disponible hasta 2024.
4. **Comparación:** referencia histórica, regresión logística y Random Forest, con y sin
   determinantes sociales.
5. **Priorización:** con la misma capacidad de 20 municipios, se compara cuántos pacientes con
   consulta tardía se encuentran al elegir por modelo, por demora histórica y por número de casos.

Se presentará el método que mejor funcione, aunque sea la referencia histórica.

**Resultado:** ganó la referencia histórica. Ningún modelo mejoró a la vez el error y el orden de
los municipios en 2025. Los 20 municipios que elige tuvieron 67.8 % de consulta tardía en 2025,
frente a 46.5 % al elegir por número de casos. El detalle está en la
[evaluación de modelos](docs/model_evaluation.md).

## Límites

- Los resultados muestran **asociaciones, no causas**.
- Una consulta tardía **no demuestra que se haya negado la atención**.
- Solo se observan personas que consultaron y fueron reportadas.
- Las barreras sugeridas son hipótesis que cada secretaría debe verificar en su territorio.
- La evaluación es retrospectiva: 2025 es el último año cerrado de SIVIGILA.
- No es una herramienta de diagnóstico ni reemplaza la atención médica.

## Ejecutar la aplicación

La versión publicada se actualiza sola con cada cambio en `main`. Para ejecutarla en tu equipo,
con Python 3.13 y desde la raíz del repositorio:

```powershell
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\python -m streamlit run app.py
```

En macOS o Linux, usa `.venv/bin/python`. La aplicación abre en `http://localhost:8501` y usa los
archivos de `data/processed/`. No necesita volver a generar los datos.

La aplicación carga los CSV de producción de `data/processed/`. Si alguno falta o
incumple el contrato, la vista afectada muestra un error con el nombre del archivo.
Los CSV de `data/sample/` se conservan como ejemplos, fuera de la ejecución normal.

Seleccione un departamento en Mapa o Ranking y use **Ver perfil municipal** sobre
un municipio de los resultados. Desde Perfil, **Ver estrategias del municipio** abre
las recomendaciones y su evidencia. **Restablecer filtros** limpia el contexto de
la sesión. El ranking publicado permanece en cuatro días. La sensibilidad del top 20
se presenta en una comparación nacional separada.

## Reproducir los datos

Necesitas Python 3.13 y al menos 1 GB libre. En Windows:

```powershell
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\python -m dengue_equity.sivigila
.venv\Scripts\python -m dengue_equity.models
.venv\Scripts\python -m pytest
```

En macOS o Linux, usa `.venv/bin/python`. El comando `dengue_equity.sivigila` descarga SIVIGILA, crea
`municipality_delay.csv` y actualiza el [informe de calidad](docs/data_quality.md). El comando
`dengue_equity.models` compara los métodos, crea `municipality_ranking.csv` y `model_metrics.csv`
y actualiza la [evaluación de modelos](docs/model_evaluation.md). Tarda alrededor de un minuto.

### Contexto territorial

Desde la raíz del repositorio, con el entorno anterior y el
`data/processed/municipality_delay.csv` incluido en el repositorio:

```powershell
.venv\Scripts\python -m dengue_equity.municipality_context
.venv\Scripts\python -m pytest
```

En macOS o Linux, usa `.venv/bin/python` para ambos comandos. El generador
descarga DIVIPOLA, REPS 2026 y ECV 2022 en `data/raw/`, comprueba la
compatibilidad con SIVIGILA y genera `data/processed/municipality_context.csv`.
Las ejecuciones posteriores reutilizan las descargas locales.
Consulta la [metodología y el diccionario de columnas](docs/social_determinants.md).

## Contrato de datos

Permite trabajar en paralelo. Los archivos van en `data/processed/` y se unen por
`municipality_code`, un texto de cinco dígitos.

| Archivo | Columnas |
|---|---|
| `municipality_delay.csv` | `municipality_code`, `period` (`2024H1`, `2024H2`, `2025`), `cases`, `late_3`, `late_4`, `late_5`, `share_low_strata`, `share_subsidized`, `share_rural`, `share_ethnic` |
| `municipality_context.csv` | `municipality_code`, `municipality`, `department`, `latitude`, `longitude`, `health_sites`, `dept_income_insufficient`, `dept_perceived_poverty`, `dept_uninsured`, `dept_poor_insurance_service`, `dept_no_formal_care` |
| `municipality_ranking.csv` | `municipality_code`, `cases_2024`, `late_rate_2024`, `predicted_late_rate`, `observed_late_rate_2025`, `rank` |
| `model_metrics.csv` | `method`, `social_determinants`, `threshold_days`, `metric`, `value` |
| `strategies.csv` | `barrier`, `profile_signal`, `intervention`, `message`, `source` |

En `strategies.csv`, `profile_signal` indica cuándo se sugiere la estrategia en el perfil
municipal. Los valores posibles son `late_rate_high`, `share_rural_high`, `share_subsidized_high`,
`share_low_strata_high`, `share_ethnic_high` (el municipio está en el cuartil más alto del país
para esa variable) y `few_health_sites` (está en el cuartil más bajo de sedes de salud).

`late_3`, `late_4` y `late_5` son el número de casos que consultaron a los tres, cuatro y cinco
días o más. `share_rural` usa la zona donde ocurrió el caso, porque SIVIGILA no informa la zona de
residencia.

## Cómo colaborar

1. Toma un issue y crea una rama corta desde `dev`.
2. Escribe commits, issues y Pull Requests en inglés.
3. Abre un Pull Request hacia `dev` y pide una revisión. No subas cambios directamente a `dev` ni a `main`.
4. `main` es la versión estable y la que usa la aplicación publicada. Solo recibe cambios desde `dev`.

[msf]: https://medicalguidelines.msf.org/en/viewport/CG/english/dengue-16690007.html
[dss]: https://www.who.int/health-topics/social-determinants-of-health
