# Reporte final del clasificador

Referencia: la revisión a ciegas de la prueba (`data/review/test_review.csv`; ver DECISIONS §4 para quién la hizo). Se comparan la red (`trained_models/classifier_v2.pt`), el baseline LR + banderas y las etiquetas de Claude por lotes (el maestro de train). La comparación con Flash queda pendiente (necesita la API key).

## Resumen

| Prueba | Revisadas | Sistema | F1 macro | Exactitud |
|---|---|---|---|---|
| En dominio | 80/80 | Red neuronal | 0.617 | 0.688 |
| En dominio | 80/80 | LR + banderas | 0.576 | 0.637 |
| En dominio | 80/80 | Claude (maestro) | 0.691 | 0.762 |
| Fuera de dominio | 100/100 | Red neuronal | 0.507 | 0.500 |
| Fuera de dominio | 100/100 | LR + banderas | 0.437 | 0.420 |
| Fuera de dominio | 100/100 | Claude (maestro) | 0.871 | 0.890 |

F1 macro sobre las clases presentes en cada prueba (la de dominio no trae todas).

## En dominio

| Clase | Soporte | F1 Red neuronal | F1 LR + banderas | F1 Claude (maestro) |
|---|---|---|---|---|
| Regla | 40 | 0.735 | 0.688 | 0.841 |
| Condición | 13 | 0.462 | 0.462 | 0.632 |
| Proceso | 22 | 0.889 | 0.809 | 0.894 |
| Excepción | 0 | 0.000 | 0.000 | 0.000 |
| Otro | 5 | 0.381 | 0.348 | 0.400 |

Acuerdo Claude vs. humano (kappa de Cohen): 0.663.

![Matriz de confusión](confusion_test_in.png)

## Fuera de dominio

| Clase | Soporte | F1 Red neuronal | F1 LR + banderas | F1 Claude (maestro) |
|---|---|---|---|---|
| Regla | 26 | 0.522 | 0.439 | 0.868 |
| Condición | 9 | 0.154 | 0.163 | 0.750 |
| Proceso | 11 | 0.667 | 0.640 | 0.909 |
| Excepción | 24 | 0.634 | 0.387 | 0.894 |
| Otro | 30 | 0.560 | 0.556 | 0.935 |

Acuerdo Claude vs. humano (kappa de Cohen): 0.855.

![Matriz de confusión](confusion_test_out.png)

## Metas (DECISIONS §12)

- F1 macro ≥ 0.75 en dominio: no se cumple (0.617).
- Fuera de dominio no más de ~10 puntos abajo: no se cumple (11 puntos de diferencia).

## Tiempo por oración

- Red neuronal: 125.0 ms (e5 + banderas incluidos, CPU).
- LR + banderas: 128.1 ms (e5 + banderas incluidos, CPU).

![F1 por clase](f1_by_class.png)
