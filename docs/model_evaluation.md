# Evaluación de modelos

Generado por `python -m dengue_equity.models`. No editar a mano.

## Decisión

**Método elegido: Referencia histórica.** Regla fijada antes de evaluar: un modelo reemplaza a la
referencia histórica solo si reduce el error absoluto medio (MAE) y aumenta la correlación de
Spearman con el umbral de 4 días. Ningún modelo mejoró a la vez el error y el orden de los municipios, así que se usa la proporción de consulta tardía de 2024. Es el método más simple y el más fácil de explicar a una secretaría.

## Datos y validación

- **Entrenamiento:** variables de `2024H1` y resultado de `2024H2`, en 480 municipios.
- **Prueba:** variables de todo 2024 y resultado de `2025`. Entran al ranking 504 municipios con al
  menos 50 casos en 2024. De ellos, 442 tienen resultado publicado en 2025.
- Ninguna variable, ajuste ni selección de municipios usa 2025. Los hiperparámetros están fijos.
- Los modelos se ajustan sobre agregados municipales, con los casos tardíos y a tiempo como pesos.
- **Determinantes sociales:** proporciones de SIVIGILA de estrato 1 y 2, régimen subsidiado, zona rural
  y pertenencia étnica. REPS no entra porque es de 2026. La ECV se probó en un [experimento aparte](ecv_experiment.md).
- Todos los métodos usan la demora pasada. Los modelos también usan el volumen de casos como percentil.

## Precisión en 2025 (4 días o más)

El MAE está en proporción: 0.08 equivale a 8 puntos porcentuales.

| Método | MAE en prueba | MAE en entrenamiento | Spearman |
|---|---:|---:|---:|
| Referencia histórica | 0.090 | 0.093 | 0.632 |
| Regresión logística sin determinantes | 0.083 | 0.085 | 0.626 |
| Regresión logística con determinantes | 0.084 | 0.085 | 0.631 |
| Random Forest sin determinantes | 0.086 | 0.072 | 0.579 |
| Random Forest con determinantes | 0.082 | 0.070 | 0.629 |

### Incertidumbre frente a la referencia

Intervalos del 95 % con 1,000 remuestreos de municipios. Un MAE negativo es mejor;
una diferencia de Spearman positiva es mejor. Si el intervalo incluye 0, la diferencia no es clara.

| Método | Cambio en MAE | Cambio en Spearman |
|---|---|---|
| Regresión logística sin determinantes | -0.010 a -0.003 | -0.013 a +0.002 |
| Regresión logística con determinantes | -0.009 a -0.003 | -0.015 a +0.013 |
| Random Forest sin determinantes | -0.009 a +0.001 | -0.084 a -0.022 |
| Random Forest con determinantes | -0.012 a -0.002 | -0.031 a +0.026 |

## Priorización con capacidad de 20 municipios

Cada criterio elige 20 municipios con datos de 2024 y se mide qué pasó en 2025. En los
municipios evaluados, el 46.4% de los pacientes de 2025 consultó tarde.

| Criterio | Consulta tardía 2024 | Consulta tardía 2025 | Pacientes tardíos 2025 | Sin datos 2025 |
|---|---:|---:|---:|---:|
| Referencia histórica | 76.1% | 67.8% | 2,396 | 2 |
| Regresión logística sin determinantes | 76.6% | 67.9% | 2,410 | 1 |
| Regresión logística con determinantes | 76.5% | 67.6% | 2,116 | 2 |
| Random Forest sin determinantes | 71.5% | 68.0% | 2,485 | 1 |
| Random Forest con determinantes | 72.2% | 66.8% | 2,170 | 0 |
| Volumen de casos | 46.4% | 46.5% | 17,641 | 0 |

Elegir por **tasa** encuentra los municipios con mayor desigualdad, que suelen ser pequeños. Elegir por
**volumen** encuentra más pacientes tardíos, pero en municipios cuya tasa es parecida a la nacional.

## Umbrales de 3 y 5 días

| Umbral | Método | MAE | Spearman | Consulta tardía 2025 del top 20 | Método elegido |
|---:|---|---:|---:|---:|---|
| 3 | Referencia histórica | 0.085 | 0.650 | 82.1% | Referencia histórica |
| 3 | Regresión logística sin determinantes | 0.082 | 0.641 | 81.1% | Referencia histórica |
| 3 | Regresión logística con determinantes | 0.082 | 0.650 | 80.4% | Referencia histórica |
| 3 | Random Forest sin determinantes | 0.086 | 0.609 | 84.1% | Referencia histórica |
| 3 | Random Forest con determinantes | 0.082 | 0.647 | 83.7% | Referencia histórica |
| 4 | Referencia histórica | 0.090 | 0.632 | 67.8% | Referencia histórica |
| 4 | Regresión logística sin determinantes | 0.083 | 0.626 | 67.9% | Referencia histórica |
| 4 | Regresión logística con determinantes | 0.084 | 0.631 | 67.6% | Referencia histórica |
| 4 | Random Forest sin determinantes | 0.086 | 0.579 | 68.0% | Referencia histórica |
| 4 | Random Forest con determinantes | 0.082 | 0.629 | 66.8% | Referencia histórica |
| 5 | Referencia histórica | 0.074 | 0.593 | 47.7% | Regresión logística sin determinantes |
| 5 | Regresión logística sin determinantes | 0.067 | 0.594 | 47.7% | Regresión logística sin determinantes |
| 5 | Regresión logística con determinantes | 0.068 | 0.592 | 47.7% | Regresión logística sin determinantes |
| 5 | Random Forest sin determinantes | 0.071 | 0.557 | 48.6% | Regresión logística sin determinantes |
| 5 | Random Forest con determinantes | 0.069 | 0.572 | 48.6% | Regresión logística sin determinantes |

## Dónde falla cada método

- **Referencia histórica:** sobrestima a los municipios extremos. Su top 20 pasó de
  76.1% de consulta tardía en 2024 a 67.8% en 2025. Parte de esa
  caída es regresión a la media, no una mejora real. Aun así, conserva el mejor orden de municipios.
- **Regresión logística:** baja el MAE porque acerca las tasas extremas al promedio, pero eso no mejora
  el orden de los municipios, que es lo que decide a quién priorizar.
- **Random Forest:** su error en entrenamiento (0.070) es menor que en prueba
  (0.082). Con pocos cientos de municipios aprende parte del ruido.
- **Volumen de casos:** encuentra 17,641 pacientes tardíos, pero su tasa de 2025
  (46.5%) es casi la nacional. Prioriza ciudades grandes, no demoras.
- El menor MAE lo obtiene Random Forest con determinantes (0.082 frente a 0.090).

### Error por tamaño del municipio

MAE en 2025 según los casos de 2024. Los municipios pequeños tienen tasas más inestables.

| Método | 50 a 199 casos (275) | 200 a 999 casos (180) | 1.000 casos o más (49) |
|---|---:|---:|---:|
| Referencia histórica | 0.104 | 0.078 | 0.062 |
| Regresión logística sin determinantes | 0.097 | 0.074 | 0.054 |
| Regresión logística con determinantes | 0.097 | 0.074 | 0.055 |
| Random Forest sin determinantes | 0.097 | 0.081 | 0.051 |
| Random Forest con determinantes | 0.094 | 0.077 | 0.047 |

## Asociaciones (4 días, regresión logística con determinantes)

Coeficientes con variables estandarizadas. Un valor positivo indica que la variable acompaña una
mayor consulta tardía cuando las demás se mantienen iguales. **Son asociaciones, no causas.**

| Variable | Coeficiente |
|---|---:|
| `late_rate` | +0.465 |
| `volume_rank` | -0.039 |
| `share_low_strata` | -0.015 |
| `share_subsidized` | +0.063 |
| `share_rural` | -0.054 |
| `share_ethnic` | -0.018 |

## Límites

- La evaluación es retrospectiva. 2025 es el último año cerrado de SIVIGILA.
- Los modelos aprenden con medio año de variables y se prueban con un año completo, que es menos ruidoso.
- 62 municipios del ranking no tienen resultado en 2025 porque tuvieron menos de 10 casos.
- Una consulta tardía no demuestra que se haya negado la atención. Solo se observan pacientes reportados.
- Para priorizar en 2026 se debe repetir el cálculo con los datos de 2025.
