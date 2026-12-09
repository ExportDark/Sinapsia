# Reporte final del clasificador

Referencia: la revisión a ciegas de la prueba (`data/review/test_review.csv`; ver DECISIONS §4 para quién la hizo). Se comparan la red (`trained_models/candidate_day8d.pt`), el baseline LR + banderas y las etiquetas de Claude por lotes (el maestro de train) y las de Gemini Flash (`build_dataset.py flash-test`).

## Resumen

| Prueba | Revisadas | Sistema | F1 macro | Exactitud |
|---|---|---|---|---|
| En dominio | 80/80 | Red neuronal | 0.559 | 0.600 |
| En dominio | 80/80 | LR + banderas | 0.559 | 0.600 |
| En dominio | 80/80 | Claude (maestro) | 0.664 | 0.725 |
| En dominio | 80/80 | Gemini Flash | 0.666 | 0.713 |
| Fuera de dominio | 100/100 | Red neuronal | 0.519 | 0.530 |
| Fuera de dominio | 100/100 | LR + banderas | 0.385 | 0.370 |
| Fuera de dominio | 100/100 | Claude (maestro) | 0.824 | 0.850 |
| Fuera de dominio | 100/100 | Gemini Flash | 0.740 | 0.820 |

F1 macro sobre las clases presentes en cada prueba (la de dominio no trae todas).

## En dominio

| Clase | Soporte | F1 Red neuronal | F1 LR + banderas | F1 Claude (maestro) | F1 Gemini Flash |
|---|---|---|---|---|---|
| Regla | 30 | 0.630 | 0.630 | 0.814 | 0.733 |
| Condición | 14 | 0.267 | 0.296 | 0.400 | 0.629 |
| Proceso | 24 | 0.800 | 0.776 | 0.816 | 0.833 |
| Excepción | 0 | 0.000 | 0.000 | 0.000 | 0.000 |
| Otro | 12 | 0.538 | 0.533 | 0.625 | 0.471 |

Acuerdo Claude vs. humano (kappa de Cohen): 0.618.

![Matriz de confusión](confusion_test_in.png)

## Fuera de dominio

| Clase | Soporte | F1 Red neuronal | F1 LR + banderas | F1 Claude (maestro) | F1 Gemini Flash |
|---|---|---|---|---|---|
| Regla | 24 | 0.583 | 0.308 | 0.824 | 0.772 |
| Condición | 9 | 0.171 | 0.122 | 0.750 | 0.615 |
| Proceso | 13 | 0.571 | 0.593 | 0.750 | 0.471 |
| Excepción | 26 | 0.714 | 0.364 | 0.898 | 0.941 |
| Otro | 28 | 0.553 | 0.538 | 0.900 | 0.903 |

Acuerdo Claude vs. humano (kappa de Cohen): 0.804.

![Matriz de confusión](confusion_test_out.png)

## Metas (DECISIONS §12)

- F1 macro ≥ 0.75 en dominio: no se cumple (0.559).
- Fuera de dominio no más de ~10 puntos abajo: se cumple (4 puntos de diferencia).

## Tiempo por oración

- Red neuronal: 123.7 ms (e5 + banderas incluidos, CPU).
- LR + banderas: 123.4 ms (e5 + banderas incluidos, CPU).
- Gemini Flash: 180 oraciones en lotes de 100 (2 solicitudes si no hay reintentos), sin costo en la cuota gratuita (20 solicitudes al día); requiere red y la API key, y a veces responde 503. La red corre local y sin costo.

![F1 por clase](f1_by_class.png)
