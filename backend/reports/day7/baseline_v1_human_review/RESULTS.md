# Reporte final del clasificador

Referencia: la revisión a ciegas de la prueba (`data/review/test_review.csv`; ver DECISIONS §4 para quién la hizo). Se comparan la red (`trained_models/classifier_v1.pt`), el baseline LR + banderas y las etiquetas de Claude por lotes (el maestro de train). La comparación con Flash queda pendiente (necesita la API key).

## Resumen

| Prueba | Revisadas | Sistema | F1 macro | Exactitud |
|---|---|---|---|---|
| En dominio | 80/80 | Red neuronal | 0.539 | 0.588 |
| En dominio | 80/80 | LR + banderas | 0.518 | 0.575 |
| En dominio | 80/80 | Claude (maestro) | 0.664 | 0.725 |
| Fuera de dominio | 100/100 | Red neuronal | 0.400 | 0.390 |
| Fuera de dominio | 100/100 | LR + banderas | 0.405 | 0.400 |
| Fuera de dominio | 100/100 | Claude (maestro) | 0.824 | 0.850 |

F1 macro sobre las clases presentes en cada prueba (la de dominio no trae todas).

## En dominio

| Clase | Soporte | F1 Red neuronal | F1 LR + banderas | F1 Claude (maestro) |
|---|---|---|---|---|
| Regla | 30 | 0.633 | 0.618 | 0.814 |
| Condición | 14 | 0.250 | 0.160 | 0.400 |
| Proceso | 24 | 0.739 | 0.760 | 0.816 |
| Excepción | 0 | 0.000 | 0.000 | 0.000 |
| Otro | 12 | 0.533 | 0.533 | 0.625 |

Acuerdo Claude vs. humano (kappa de Cohen): 0.618.

![Matriz de confusión](confusion_test_in.png)

## Fuera de dominio

| Clase | Soporte | F1 Red neuronal | F1 LR + banderas | F1 Claude (maestro) |
|---|---|---|---|---|
| Regla | 24 | 0.400 | 0.324 | 0.824 |
| Condición | 9 | 0.160 | 0.189 | 0.750 |
| Proceso | 13 | 0.583 | 0.560 | 0.750 |
| Excepción | 26 | 0.258 | 0.312 | 0.898 |
| Otro | 28 | 0.600 | 0.642 | 0.900 |

Acuerdo Claude vs. humano (kappa de Cohen): 0.804.

![Matriz de confusión](confusion_test_out.png)

## Metas (DECISIONS §12)

- F1 macro ≥ 0.75 en dominio: no se cumple (0.539).
- Fuera de dominio no más de ~10 puntos abajo: no se cumple (14 puntos de diferencia).

## Tiempo por oración

- Red neuronal: 12.1 ms (e5 + banderas incluidos, CPU).
- LR + banderas: 12.0 ms (e5 + banderas incluidos, CPU).

![F1 por clase](f1_by_class.png)
