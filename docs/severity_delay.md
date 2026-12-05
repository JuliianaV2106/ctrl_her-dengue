# Consulta tardía y dengue grave

Generado por `python -m dengue_equity.severity`. No editar a mano. Solo se publican tablas agregadas.

## Resultado

Entre quienes consultaron **4 días o más** después del primer síntoma, el 1.34%
fue notificado como dengue grave, frente al 0.66% de quienes consultaron antes.
La razón de proporciones es 2.03 (1.91 a 2.16) sin ajuste y 2.06 (1.94 a 2.19) con el ajuste principal.
Con solo casos confirmados por laboratorio es 1.61 (1.48 a 1.76).
Las razones de esta página son razones de proporciones (riesgos relativos), no de odds.

**Es una asociación, no una relación causal.** No demuestra que consultar antes evite el dengue grave ni que
las intervenciones de DengueEquity reduzcan complicaciones. Muestra que la demora coincide con más casos graves,
lo que justifica identificar dónde se consulta tarde.

## Datos

- 431,132 casos de 2024 y 2025 después de las exclusiones del [informe de calidad](data_quality.md).
- 4,195 notificados como dengue grave (evento 220). Antes de las exclusiones eran 4,294.
- Demora: días entre el inicio de síntomas y la consulta, de 0 a 14.
- Intervalos del 95 %: Wilson para proporciones y escala logarítmica para razones.

## Dengue grave por día de demora

| Días | Casos | Graves | Proporción | IC 95 % |
|---:|---:|---:|---:|---|
| 0 | 25,563 | 442 | 1.73% | 1.58% a 1.90% |
| 1 | 45,467 | 190 | 0.42% | 0.36% a 0.48% |
| 2 | 69,815 | 315 | 0.45% | 0.40% a 0.50% |
| 3 | 93,364 | 603 | 0.65% | 0.60% a 0.70% |
| 4 | 80,670 | 821 | 1.02% | 0.95% a 1.09% |
| 5 | 54,805 | 774 | 1.41% | 1.32% a 1.51% |
| 6 | 28,542 | 484 | 1.70% | 1.55% a 1.85% |
| 7 | 17,508 | 277 | 1.58% | 1.41% a 1.78% |
| 8 | 6,969 | 139 | 1.99% | 1.69% a 2.35% |
| 9 | 2,873 | 51 | 1.78% | 1.35% a 2.33% |
| 10 | 2,149 | 35 | 1.63% | 1.17% a 2.26% |
| 11 | 1,021 | 21 | 2.06% | 1.35% a 3.12% |
| 12 | 730 | 19 | 2.60% | 1.67% a 4.03% |
| 13 | 590 | 5 | 0.85% | 0.36% a 1.97% |
| 14 | 1,066 | 19 | 1.78% | 1.14% a 2.77% |

**El día 0 no sigue el patrón.** El 1.73% de quienes consultaron el mismo día fue grave, más que en
los días 1 a 3 (0.53%). Solo 2,692 de esos 25,563 casos vienen de
instituciones marcadas en el informe de calidad, así que no lo explican. Puede deberse a casos graves
desde el inicio, a fechas de inicio registradas igual a la consulta o a otra causa que no se puede comprobar.
El análisis principal lo incluye, lo que reduce la razón. Sin el día 0, la razón ajustada es 2.57 (2.40 a 2.75).

## Umbrales

| Población | Umbral | Graves / casos con consulta tardía | Graves / casos con consulta temprana | Ajuste | Razón (IC 95 %) |
|---|---:|---|---|---|---|
| Todos | 3 | 3,248 / 290,287 | 947 / 140,845 | Sin ajuste | 1.66 (1.55 a 1.79) |
| Todos | 3 | 3,248 / 290,287 | 947 / 140,845 | Edad, sexo y año | 1.67 (1.56 a 1.80) |
| Todos | 3 | 3,248 / 290,287 | 947 / 140,845 | Edad, sexo, año y departamento (principal) | 1.64 (1.53 a 1.77) |
| Todos | 3 | 3,248 / 290,287 | 947 / 140,845 | Principal + régimen de salud | 1.65 (1.54 a 1.77) |
| Todos | 3 | 3,248 / 290,287 | 947 / 140,845 | Principal + tipo de confirmación | 1.57 (1.46 a 1.69) |
| Todos | 4 | 2,645 / 196,923 | 1,550 / 234,209 | Sin ajuste | 2.03 (1.91 a 2.16) |
| Todos | 4 | 2,645 / 196,923 | 1,550 / 234,209 | Edad, sexo y año | 2.04 (1.92 a 2.17) |
| Todos | 4 | 2,645 / 196,923 | 1,550 / 234,209 | Edad, sexo, año y departamento (principal) | 2.06 (1.94 a 2.19) |
| Todos | 4 | 2,645 / 196,923 | 1,550 / 234,209 | Principal + régimen de salud | 2.06 (1.94 a 2.20) |
| Todos | 4 | 2,645 / 196,923 | 1,550 / 234,209 | Principal + tipo de confirmación | 1.97 (1.86 a 2.10) |
| Todos | 5 | 1,824 / 116,253 | 2,371 / 314,879 | Sin ajuste | 2.08 (1.96 a 2.21) |
| Todos | 5 | 1,824 / 116,253 | 2,371 / 314,879 | Edad, sexo y año | 2.08 (1.96 a 2.21) |
| Todos | 5 | 1,824 / 116,253 | 2,371 / 314,879 | Edad, sexo, año y departamento (principal) | 2.17 (2.04 a 2.30) |
| Todos | 5 | 1,824 / 116,253 | 2,371 / 314,879 | Principal + régimen de salud | 2.16 (2.04 a 2.30) |
| Todos | 5 | 1,824 / 116,253 | 2,371 / 314,879 | Principal + tipo de confirmación | 2.07 (1.95 a 2.20) |
| Confirmados por laboratorio | 3 | 1,558 / 125,471 | 521 / 53,412 | Sin ajuste | 1.27 (1.15 a 1.41) |
| Confirmados por laboratorio | 3 | 1,558 / 125,471 | 521 / 53,412 | Edad, sexo, año y departamento (principal) | 1.30 (1.18 a 1.44) |
| Confirmados por laboratorio | 4 | 1,249 / 88,540 | 830 / 90,343 | Sin ajuste | 1.54 (1.41 a 1.68) |
| Confirmados por laboratorio | 4 | 1,249 / 88,540 | 830 / 90,343 | Edad, sexo, año y departamento (principal) | 1.61 (1.48 a 1.76) |
| Confirmados por laboratorio | 5 | 852 / 54,466 | 1,227 / 124,417 | Sin ajuste | 1.59 (1.45 a 1.73) |
| Confirmados por laboratorio | 5 | 852 / 54,466 | 1,227 / 124,417 | Edad, sexo, año y departamento (principal) | 1.68 (1.54 a 1.83) |
| Sin instituciones marcadas | 3 | 3,240 / 289,794 | 890 / 137,869 | Sin ajuste | 1.73 (1.61 a 1.86) |
| Sin instituciones marcadas | 3 | 3,240 / 289,794 | 890 / 137,869 | Edad, sexo, año y departamento (principal) | 1.71 (1.58 a 1.84) |
| Sin instituciones marcadas | 4 | 2,640 / 196,615 | 1,490 / 231,048 | Sin ajuste | 2.08 (1.95 a 2.22) |
| Sin instituciones marcadas | 4 | 2,640 / 196,615 | 1,490 / 231,048 | Edad, sexo, año y departamento (principal) | 2.11 (1.98 a 2.25) |
| Sin instituciones marcadas | 5 | 1,821 / 116,097 | 2,309 / 311,566 | Sin ajuste | 2.12 (1.99 a 2.25) |
| Sin instituciones marcadas | 5 | 1,821 / 116,097 | 2,309 / 311,566 | Edad, sexo, año y departamento (principal) | 2.19 (2.06 a 2.33) |
| Sin demora de 0 días | 3 | 3,248 / 290,287 | 505 / 115,282 | Sin ajuste | 2.55 (2.33 a 2.80) |
| Sin demora de 0 días | 3 | 3,248 / 290,287 | 505 / 115,282 | Edad, sexo, año y departamento (principal) | 2.52 (2.30 a 2.77) |
| Sin demora de 0 días | 4 | 2,645 / 196,923 | 1,108 / 208,646 | Sin ajuste | 2.53 (2.36 a 2.71) |
| Sin demora de 0 días | 4 | 2,645 / 196,923 | 1,108 / 208,646 | Edad, sexo, año y departamento (principal) | 2.57 (2.40 a 2.75) |
| Sin demora de 0 días | 5 | 1,824 / 116,253 | 1,929 / 289,316 | Sin ajuste | 2.35 (2.21 a 2.51) |
| Sin demora de 0 días | 5 | 1,824 / 116,253 | 1,929 / 289,316 | Edad, sexo, año y departamento (principal) | 2.45 (2.30 a 2.61) |

## Ajuste

Se usó la razón de Mantel-Haenszel, que compara consulta tardía y temprana dentro de grupos parecidos.

- **Principal:** grupo de edad (0-4, 5-14, 15-44, 45-64 y 65 o más), sexo, año y departamento de residencia.
  Son anteriores a la consulta y pueden influir en la demora y en la gravedad.
- **Régimen de salud:** solo como sensibilidad, porque puede estar en el camino entre el acceso y la demora.
- **Tipo de confirmación:** solo como sensibilidad. Los casos graves reciben más pruebas de laboratorio, así
  que la confirmación puede ser consecuencia de la gravedad. Ajustar por ella podría sesgar la razón.
- No se ajusta por hospitalización, porque ocurre después de la consulta.

Estabilidad de los estratos (4 días):

| Población | Ajuste | Estratos | Con casos tardíos y tempranos | Sin graves | Graves en estratos con menos de 5 |
|---|---|---:|---:|---:|---:|
| Todos | Edad, sexo y año | 20 | 20 | 0 | 0% |
| Todos | Edad, sexo, año y departamento (principal) | 656 | 641 | 193 | 14% |
| Todos | Principal + régimen de salud | 2,976 | 2,397 | 1,569 | 26% |
| Todos | Principal + tipo de confirmación | 1,567 | 1,383 | 684 | 22% |
| Confirmados por laboratorio | Edad, sexo, año y departamento (principal) | 651 | 623 | 283 | 23% |
| Sin instituciones marcadas | Edad, sexo, año y departamento (principal) | 656 | 641 | 195 | 14% |
| Sin demora de 0 días | Edad, sexo, año y departamento (principal) | 655 | 639 | 208 | 15% |

Mantel-Haenszel admite estratos pequeños, pero si muchos graves están en estratos escasos la estimación es
menos estable. Por eso se comparan ajustes con distinto número de estratos.

## Límites

- **No hay muertes.** Todos los registros publicados figuran como vivos, así que no se analiza mortalidad.
- **La gravedad puede estar mal medida en el tiempo.** El dengue grave suele aparecer entre los días 3 y 7.
  Quien consulta el primer día puede ser clasificado antes de agravarse, si la notificación no se actualiza.
- **Causalidad inversa.** La aparición de síntomas graves puede motivar la consulta y cambiar la demora.
- **Confusión residual.** Faltan comorbilidades, infección previa, serotipo y calidad de la atención.
- **Día 0 sin explicar.** Su exceso de casos graves no se puede atribuir a una causa con estos datos.
- **Selección.** Solo se observan personas que consultaron y fueron notificadas.
- El análisis es descriptivo y retrospectivo. Se usaron los mismos datos que en el resto del proyecto.
