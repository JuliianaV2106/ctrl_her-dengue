# Experimento: determinantes sociales de la ECV 2022

Generado por `python -m dengue_equity.ecv_experiment`. No editar a mano.

## Conclusión

**No hay evidencia de que el contenido social de la ECV mejore la predicción.** Random Forest mejora al agregarla, pero mejora casi igual con perfiles permutados entre departamentos. La ganancia parece venir de identificar el departamento.

**Recomendación: conservar la referencia histórica.** Las razones están en [Decisión](#decisión). La
aplicación y el ranking no usan estos resultados.

## Comparación

- **A:** demora pasada y volumen de casos.
- **B:** A y cuatro determinantes de SIVIGILA.
- **C:** B y cinco indicadores departamentales de la ECV 2022.
- **C sin el indicador débil:** excluye `dept_no_formal_care`, que tiene pocas respuestas en algunos departamentos.

Los periodos, los municipios y los parámetros son los de la [evaluación de modelos](model_evaluation.md).
A y B reproducen sus resultados. REPS no entra porque es de 2026.

| Umbral | Método | MAE | Spearman | Consulta tardía 2025 del top 20 | Pacientes tardíos 2025 | Sin datos 2025 |
|---:|---|---:|---:|---:|---:|---:|
| 3 | Referencia histórica | 0.085 | 0.650 | 82.1% | 2,397 | 1 |
| 3 | Regresión logística A. Epidemiológicas | 0.082 | 0.641 | 81.1% | 1,875 | 1 |
| 3 | Regresión logística B. A + SIVIGILA | 0.082 | 0.650 | 80.4% | 1,901 | 1 |
| 3 | Regresión logística C. B + ECV | 0.080 | 0.662 | 80.9% | 3,169 | 0 |
| 3 | Regresión logística C sin el indicador débil | 0.080 | 0.662 | 80.9% | 3,169 | 0 |
| 3 | Random Forest A. Epidemiológicas | 0.086 | 0.609 | 84.1% | 7,333 | 1 |
| 3 | Random Forest B. A + SIVIGILA | 0.082 | 0.647 | 83.7% | 7,098 | 0 |
| 3 | Random Forest C. B + ECV | 0.077 | 0.699 | 83.4% | 7,311 | 0 |
| 3 | Random Forest C sin el indicador débil | 0.076 | 0.703 | 83.6% | 7,137 | 0 |
| 4 | Referencia histórica | 0.090 | 0.632 | 67.8% | 2,396 | 2 |
| 4 | Regresión logística A. Epidemiológicas | 0.083 | 0.626 | 67.9% | 2,410 | 1 |
| 4 | Regresión logística B. A + SIVIGILA | 0.084 | 0.631 | 67.6% | 2,116 | 2 |
| 4 | Regresión logística C. B + ECV | 0.083 | 0.638 | 70.3% | 2,793 | 0 |
| 4 | Regresión logística C sin el indicador débil | 0.083 | 0.640 | 70.3% | 2,793 | 0 |
| 4 | Random Forest A. Epidemiológicas | 0.086 | 0.579 | 68.0% | 2,485 | 1 |
| 4 | Random Forest B. A + SIVIGILA | 0.082 | 0.629 | 66.8% | 2,170 | 0 |
| 4 | Random Forest C. B + ECV | 0.078 | 0.669 | 69.0% | 3,038 | 0 |
| 4 | Random Forest C sin el indicador débil | 0.077 | 0.671 | 69.2% | 3,043 | 0 |
| 5 | Referencia histórica | 0.074 | 0.593 | 47.7% | 1,750 | 2 |
| 5 | Regresión logística A. Epidemiológicas | 0.067 | 0.594 | 47.7% | 1,750 | 2 |
| 5 | Regresión logística B. A + SIVIGILA | 0.068 | 0.592 | 47.7% | 1,750 | 2 |
| 5 | Regresión logística C. B + ECV | 0.068 | 0.593 | 48.6% | 1,855 | 2 |
| 5 | Regresión logística C sin el indicador débil | 0.068 | 0.596 | 48.6% | 1,855 | 2 |
| 5 | Random Forest A. Epidemiológicas | 0.071 | 0.557 | 48.6% | 1,308 | 2 |
| 5 | Random Forest B. A + SIVIGILA | 0.069 | 0.572 | 48.6% | 1,513 | 0 |
| 5 | Random Forest C. B + ECV | 0.067 | 0.610 | 48.3% | 2,235 | 0 |
| 5 | Random Forest C sin el indicador débil | 0.067 | 0.612 | 47.4% | 2,126 | 0 |

## Incertidumbre (4 días)

Intervalos del 95 % con 1,000 remuestreos de departamentos completos. Un MAE negativo es
mejor; un Spearman positivo es mejor. Si el intervalo incluye 0, la diferencia no es clara.

| Método | Frente a | Cambio en MAE | Cambio en Spearman |
|---|---|---|---|
| Regresión logística C. B + ECV | Regresión logística B. A + SIVIGILA | -0.004 a +0.002 | -0.019 a +0.033 |
| Regresión logística C. B + ECV | Referencia histórica | -0.010 a -0.004 | -0.025 a +0.039 |
| Regresión logística C sin el indicador débil | Regresión logística B. A + SIVIGILA | -0.004 a +0.002 | -0.016 a +0.034 |
| Regresión logística C sin el indicador débil | Referencia histórica | -0.010 a -0.004 | -0.023 a +0.040 |
| Random Forest C. B + ECV | Random Forest B. A + SIVIGILA | -0.008 a -0.002 | +0.006 a +0.072 |
| Random Forest C. B + ECV | Referencia histórica | -0.016 a -0.007 | -0.007 a +0.076 |
| Random Forest C sin el indicador débil | Random Forest B. A + SIVIGILA | -0.008 a -0.002 | +0.016 a +0.072 |
| Random Forest C sin el indicador débil | Referencia histórica | -0.017 a -0.008 | +0.007 a +0.074 |

## ¿Es el contenido social o el departamento?

Random Forest con el umbral de 4 días. Cada valor es el promedio de 30 semillas. En cada una cambian el
modelo y la permutación. La permutación da a cada departamento el perfil completo de otro: sigue siendo
reconocible, pero sus datos sociales son falsos. La variante 4 usa una columna de sí o no por departamento.

| Variante | MAE | Spearman | Consulta tardía 2025 del top 20 | Pacientes tardíos 2025 | Top 20 con resultado |
|---|---:|---:|---:|---:|---:|
| 1. SIVIGILA sin ECV | 0.0820 | 0.633 | 66.9% | 2,223 | 19.9 de 20 |
| 2. SIVIGILA + ECV real | 0.0778 | 0.673 | 69.2% | 3,119 | 20.0 de 20 |
| 3. SIVIGILA + ECV permutada | 0.0778 | 0.670 | 69.1% | 3,129 | 20.0 de 20 |
| 4. SIVIGILA + departamento, sin ECV | 0.0793 | 0.663 | 68.6% | 2,995 | 20.0 de 20 |

El MAE y Spearman se calculan en los mismos 442 municipios con resultado en 2025, de 504 evaluados.

- **Permutada frente a real:** igualó o superó a la ECV real en 12 de 30 semillas según el MAE y en
  8 de 30 según Spearman.
- **Departamento frente a real:** la igualó o superó en 1 de 30 semillas según el MAE y en
  1 de 30 según Spearman.

La variante 4 recupera buena parte de la mejora, pero no toda. La diferencia no demuestra un aporte social,
porque la ECV permutada también la supera en promedio. Una explicación posible es que los valores numéricos
permiten al modelo agrupar departamentos con una sola división, y las columnas de sí o no los separan uno a uno.

## Regla de selección

Un modelo reemplaza a la referencia histórica solo si mejora el MAE y Spearman. Con esa regla, pasarían:

- **3 días:** Regresión logística C. B + ECV, Regresión logística C sin el indicador débil, Random Forest C. B + ECV, Random Forest C sin el indicador débil.
- **4 días:** Regresión logística C. B + ECV, Regresión logística C sin el indicador débil, Random Forest C. B + ECV, Random Forest C sin el indicador débil.
- **5 días:** Regresión logística A. Epidemiológicas, Regresión logística C sin el indicador débil, Random Forest C. B + ECV, Random Forest C sin el indicador débil.

Cumplir la regla no demuestra que los determinantes sociales expliquen la mejora.

## Decisión

Random Forest con la ECV cumple la regla original. Aun así, se recomienda conservar la referencia histórica:

- **No es una mejora social.** Presentarla como aporte de los determinantes sería incorrecto.
- **La mejora del orden es incierta.** Frente a la referencia, el intervalo de Spearman de Random Forest con los
  cinco indicadores incluye 0. El del modelo sin el indicador débil queda apenas por encima.
- **La utilidad práctica es pequeña.** La consulta tardía de los 20 municipios elegidos cambia poco.
- **La evaluación es retrospectiva.** Hace falta confirmar la mejora con datos que no se hayan consultado.
- **La referencia es más fácil de explicar** a una secretaría de salud.

El siguiente paso sería probar un modelo con el departamento en los datos de 2026, con la regla fijada antes.

## Límites

- La ECV solo tiene 33 perfiles departamentales. No describe municipios ni pacientes.
- Los resultados de 2025 ya se habían consultado. Es una extensión retrospectiva, no una validación nueva.
- Los controles se agregaron después de ver que Random Forest mejoraba.
- Las semillas miden la variación del modelo y de las permutaciones, no la de los datos de 2025.
- Se probaron varias combinaciones, lo que aumenta la posibilidad de que alguna gane por azar.
