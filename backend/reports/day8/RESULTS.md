# Día 8: ronda A (palancas técnicas) — ninguna pasa el criterio

Criterio (DECISIONS «Decisiones del día 8»): un cambio se queda solo si sube ≥ 0.02 el puntaje de selección
(promedio de F1 macro de CV y con dominio excluido de 5; mismos pliegues, semillas 42-44, solo reales) frente a
`classifier_v2.pt`, y la fuga del filtro sigue ≤ 2 %. Línea base: cabeza `mlp_lex_syn1.0` sobre e5-large,
puntaje **0.7155** (CV 0.776, dominio excluido 0.655, recall de CONDITION 0.523). La prueba no se usó.

| Palanca | F1 CV | Dominio excluido | Puntaje | Diferencia | Recall CONDITION | Decisión |
|---|---|---|---|---|---|---|
| Estandarizar la entrada (escalador ajustado solo con el entrenamiento de cada pliegue) | 0.727 | 0.602 | 0.664 | **-0.051** | 0.453 | descartada |
| Contexto: embeddings de la oración anterior y la siguiente | 0.764 | 0.629 | 0.696 | **-0.019** | 0.493 | descartada |
| Sesgos por clase en los logits (búsqueda anidada: se ajustan con 4 pliegues y se aplican al 5.º) | 0.781 | 0.664 | 0.722* | **+0.002** | n/d | descartada (bajo el umbral de +0.02) |

\* Frente al ensamble de 3 semillas (0.720), que es contra lo que se aplican los sesgos.

## Cómo se midió

- **Estandarizar:** `python scripts/train_nn.py cv --round day8 --encoder intfloat/multilingual-e5-large --only mlp_lex_std_syn1.0 --tag _std` (resultados en `cv_results_ext_std.json`; el escalador es la opción `scale` de `train_nn.py`, que se deja porque es lo que reproduce el resultado).
- **Sesgos:** sobre las probabilidades fuera de muestra que ya existían (`storage/oof_day7/`), sin reentrenar. Sin la anidación el F1 de CV subía a 0.790, pero era el mismo dato con el que se buscaban los sesgos; con la anidación desaparece.
- **Contexto:** experimento aparte (no se integró al código ni se versionó). Se calcularon con e5-large los embeddings de las oraciones vecinas que faltaban (2,438) y se concatenaron a la entrada (1,041 → 3,089 dimensiones). **Límite:** las sintéticas no tienen vecinos y entraron con ceros; aun así, la caída es clara en CV y en dominio excluido.

## Conclusión

Ninguna palanca técnica mejora el modelo: `classifier_v2.pt` se queda y **no hay `classifier_v3.pt`**. Esto coincide con el diagnóstico del día 8: el techo lo marcan las etiquetas (el maestro, Claude por lotes, saca 0.664 contra la revisión humana), no la cabeza ni la entrada. Queda la ronda B (etiquetas del dueño sobre train, `data/review/train_review.md`).
