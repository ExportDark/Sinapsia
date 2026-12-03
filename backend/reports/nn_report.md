# Reporte de la red neuronal (día 3)

Configuración: **mlp_syn1.0_bal** (MLP 384→256→128→5, dropout 0.3, Adam 1e-3, semilla 42; sintéticos con peso 1.0; pesos por clase: True). Baseline: **logreg_syn1_bal**.

## Validación cruzada sin fuga (solo reales; semilla 42)

Accuracy 0.716 · F1 macro 0.560 (media de 3 semillas: 0.544 ± 0.012).

| clase | precisión | recall | F1 | soporte |
|---|---|---|---|---|
| RULE | 0.66 | 0.74 | 0.70 | 759 |
| CONDITION | 0.26 | 0.25 | 0.25 | 122 |
| PROCESS | 0.82 | 0.83 | 0.82 | 563 |
| EXCEPTION | 0.26 | 0.27 | 0.27 | 59 |
| OTHER | 0.80 | 0.72 | 0.76 | 867 |

![matriz](nn_confusion.png)

## Recall de las clases escasas (reales)

- **EXCEPTION**: recall 0.27 (16/59 reales detectadas); errores en `nn_errors.md`.
- **CONDITION**: recall 0.25 (30/122 reales detectadas); errores en `nn_errors.md`.

## Por dominio (predicciones fuera de muestra)

| dominio | n | accuracy | F1 macro (clases presentes) | recall EXCEPTION | recall CONDITION |
|---|---|---|---|---|---|
| academic | 402 | 0.69 | 0.54 | 0.33 (n=6) | 0.23 (n=22) |
| administrative | 806 | 0.82 | 0.48 | 0.00 (n=2) | 0.20 (n=35) |
| commerce | 283 | 0.69 | 0.44 | 0.50 (n=2) | 0.23 (n=13) |
| legal | 879 | 0.64 | 0.44 | 0.27 (n=49) | 0.29 (n=52) |

## Dominio excluido (LODO): entrenar sin un dominio y evaluar en él

| dominio excluido | F1 macro |
|---|---|
| academic | 0.460 |
| administrative | 0.434 |
| commerce | 0.376 |
| legal | 0.430 |

## En dominio vs. fuera de dominio (entrenado solo con train; etiquetas de Claude, pendiente la revisión humana)

| prueba | modelo | accuracy | F1 macro (clases presentes) |
|---|---|---|---|
| en dominio: TecNM cap. 12, 80 | mlp | 0.646 ± 0.036 | 0.613 ± 0.018 |
| en dominio: TecNM cap. 12, 80 | logreg | 0.625 ± 0.000 | 0.602 ± 0.000 |
| fuera de dominio: SAT Carta Porte, 100 | mlp | 0.523 ± 0.005 | 0.487 ± 0.005 |
| fuera de dominio: SAT Carta Porte, 100 | logreg | 0.560 ± 0.000 | 0.501 ± 0.000 |

## Curva de aprendizaje

| datos de entrenamiento | F1 macro (CV) |
|---|---|
| 25 % | 0.501 ± 0.006 |
| 50 % | 0.518 ± 0.009 |
| 75 % | 0.555 ± 0.009 |
| 100 % | 0.546 ± 0.014 |

![curva](nn_learning_curve.png)

## Umbral del filtro (sobre predicciones fuera de muestra)

| umbral | oraciones OTHER seguras | útiles llamadas OTHER | precisión de OTHER |
|---|---|---|---|
| 0.5 | 32.1 % | 9.6 % | 81.1 % |
| 0.6 | 29.6 % | 7.5 % | 83.9 % |
| 0.7 | 27.2 % | 6.2 % | 85.6 % |
| 0.8 | 24.2 % | 4.6 % | 88.0 % |
| 0.9 | 19.1 % | 2.5 % | 91.8 % |
| 0.95 | 14.8 % | 1.3 % | 94.6 % |

Umbral elegido: **0.9** (el menor con fuga ≤ 3 % de las oraciones útiles).

![umbral](nn_threshold.png)

Latencia de inferencia del MLP: 0.003 ms por oración (CPU, solo la red; sin embeber).

Modelos en `trained_models/`: `mlp_eval.pt` (solo train; de aquí salen las métricas), `mlp_final.pt` (train + pruebas, 26 épocas), `baseline_logreg.joblib`.
