# Comparación de configuraciones (validación cruzada sin fuga + dominio excluido)

Evaluación solo con oraciones reales. `CV` = 5 pliegues sin fuga; `LODO` = entrenar sin un dominio real y evaluar en él (media de los 4 dominios). Puntaje = promedio de ambos. Media ± desviación de 3 semillas.

| configuración | F1 macro CV | F1 macro LODO | puntaje | recall EXCEPTION | recall CONDITION |
|---|---|---|---|---|---|
| logreg_syn1_bal | 0.582 ± 0.000 | 0.461 ± 0.000 | 0.522 | 0.39 | 0.26 |
| logreg_syn0_bal | 0.591 ± 0.000 | 0.449 ± 0.000 | 0.520 | 0.49 | 0.43 |
| mlp_syn1.0_bal | 0.544 ± 0.012 | 0.425 ± 0.004 | 0.485 | 0.32 | 0.22 |
| mlp_syn0.3_plain | 0.568 ± 0.011 | 0.398 ± 0.003 | 0.483 | 0.35 | 0.21 |
| mlp_syn0.0_bal | 0.551 ± 0.006 | 0.414 ± 0.012 | 0.483 | 0.44 | 0.28 |
| mlp_syn1.0_plain | 0.536 ± 0.006 | 0.420 ± 0.006 | 0.478 | 0.29 | 0.20 |
| mlp_syn0.3_bal | 0.538 ± 0.004 | 0.414 ± 0.009 | 0.476 | 0.35 | 0.26 |
| mlp_syn0.0_plain | 0.493 ± 0.024 | 0.364 ± 0.022 | 0.428 | 0.04 | 0.07 |

## F1 macro por dominio excluido (LODO)

| configuración | academic | administrative | commerce | legal |
|---|---|---|---|---|
| logreg_syn1_bal | 0.446 | 0.528 | 0.444 | 0.427 |
| logreg_syn0_bal | 0.529 | 0.462 | 0.372 | 0.434 |
| mlp_syn1.0_bal | 0.460 | 0.434 | 0.376 | 0.430 |
| mlp_syn0.3_plain | 0.434 | 0.404 | 0.375 | 0.378 |
| mlp_syn0.0_bal | 0.441 | 0.448 | 0.352 | 0.415 |
| mlp_syn1.0_plain | 0.471 | 0.428 | 0.367 | 0.414 |
| mlp_syn0.3_bal | 0.427 | 0.428 | 0.396 | 0.405 |
| mlp_syn0.0_plain | 0.428 | 0.397 | 0.336 | 0.293 |

Mejor configuración: **logreg_syn1_bal**.
