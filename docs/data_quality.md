# Calidad de los datos

Generado por `python -m dengue_equity.sivigila`. No editar a mano.

Registros leídos: **434,485**. Registros usados: **431,132**.

## Registros excluidos

Un registro puede cumplir más de una regla.

| Regla | Registros |
|---|---:|
| Caso descartado o error de digitación | 0 |
| Posible duplicado | 34 |
| Residencia en el exterior | 701 |
| Demora inválida o mayor de 14 días | 2,624 |

## Registros dudosos

Se señalaron **23 instituciones** con al menos 50 casos y más
de la mitad de las consultas el mismo día del primer síntoma. Sus registros se conservan
(3,469 casos) y su efecto se mide en la siguiente tabla.

## Efecto sobre los resultados

La última columna compara los 20 municipios con mayor proporción de consulta tardía en 2024
(cuatro días o más, con al menos 50 casos) frente al escenario principal.

| Escenario | Casos | 3 días o más | 4 días o más | 5 días o más | Municipios en común |
|---|---:|---:|---:|---:|---:|
| Principal | 431,132 | 67.3% | 45.7% | 27.0% | 20 de 20 |
| Sin aplicar exclusiones (salvo residencia en el exterior) | 433,784 | 67.5% | 46.0% | 27.4% | 20 de 20 |
| Sin instituciones señaladas | 427,663 | 67.8% | 46.0% | 27.1% | 20 de 20 |
| Solo casos confirmados | 329,130 | 70.5% | 49.2% | 29.6% | 18 de 20 |

## Efecto del umbral

- Con 3 días se conservan 10 de los 20 municipios prioritarios.
- Con 5 días se conservan 15 de los 20 municipios prioritarios.
