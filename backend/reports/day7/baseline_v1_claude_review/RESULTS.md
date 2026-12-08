# Reporte final del clasificador

Referencia: la revisión humana a ciegas de la prueba (`data/review/test_review.csv`). Se comparan la red (`trained_models/classifier_v1.pt`), el baseline LR + banderas y las etiquetas de Claude (el maestro de train). La comparación con Flash queda pendiente (necesita la API key).

## Resumen

| Prueba | Revisadas | Sistema | F1 macro | Exactitud |
|---|---|---|---|---|
| En dominio | 80/80 | Red neuronal | 0.567 | 0.637 |
| En dominio | 80/80 | LR + banderas | 0.519 | 0.588 |
| En dominio | 80/80 | Claude (maestro) | 0.691 | 0.762 |
| Fuera de dominio | 100/100 | Red neuronal | 0.431 | 0.420 |
| Fuera de dominio | 100/100 | LR + banderas | 0.492 | 0.470 |
| Fuera de dominio | 100/100 | Claude (maestro) | 0.871 | 0.890 |

F1 macro sobre las clases presentes en cada prueba (la de dominio no trae todas).

## En dominio

| Clase | Soporte | F1 Red neuronal | F1 LR + banderas | F1 Claude (maestro) |
|---|---|---|---|---|
| Regla | 40 | 0.714 | 0.646 | 0.841 |
| Condición | 13 | 0.435 | 0.333 | 0.632 |
| Proceso | 22 | 0.773 | 0.750 | 0.894 |
| Excepción | 0 | 0.000 | 0.000 | 0.000 |
| Otro | 5 | 0.348 | 0.348 | 0.400 |

Acuerdo Claude vs. humano (kappa de Cohen): 0.663.

![Matriz de confusión](confusion_test_in.png)

## Fuera de dominio

| Clase | Soporte | F1 Red neuronal | F1 LR + banderas | F1 Claude (maestro) |
|---|---|---|---|---|
| Regla | 26 | 0.426 | 0.462 | 0.868 |
| Condición | 9 | 0.200 | 0.226 | 0.750 |
| Proceso | 11 | 0.636 | 0.783 | 0.909 |
| Excepción | 24 | 0.276 | 0.333 | 0.894 |
| Otro | 30 | 0.615 | 0.655 | 0.935 |

Acuerdo Claude vs. humano (kappa de Cohen): 0.855.

![Matriz de confusión](confusion_test_out.png)

## Metas (DECISIONS §12)

- F1 macro ≥ 0.75 en dominio: no se cumple (0.567).
- Fuera de dominio no más de ~10 puntos abajo: no se cumple (14 puntos de diferencia).

## Tiempo por oración

- Red neuronal: 14.5 ms (e5 + banderas incluidos, CPU).
- LR + banderas: 16.6 ms (e5 + banderas incluidos, CPU).

![F1 por clase](f1_by_class.png)
