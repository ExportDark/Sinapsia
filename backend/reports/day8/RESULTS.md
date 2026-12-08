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

- **Estandarizar:** `python scripts/train_nn.py cv --round day8 --encoder intfloat/multilingual-e5-large --only mlp_lex_std_syn1.0 --tag _std` (resultados en `round_a_std.json`; el escalador es la opción `scale` de `train_nn.py`, que se deja porque es lo que reproduce el resultado).
- **Sesgos:** sobre las probabilidades fuera de muestra que ya existían (`storage/oof_day7/`), sin reentrenar. Sin la anidación el F1 de CV subía a 0.790, pero era el mismo dato con el que se buscaban los sesgos; con la anidación desaparece.
- **Contexto:** experimento aparte (no se integró al código ni se versionó). Se calcularon con e5-large los embeddings de las oraciones vecinas que faltaban (2,438) y se concatenaron a la entrada (1,041 → 3,089 dimensiones). **Límite:** las sintéticas no tienen vecinos y entraron con ceros; aun así, la caída es clara en CV y en dominio excluido.

## Conclusión

Ninguna palanca técnica mejora el modelo: `classifier_v2.pt` se queda y **no hay `classifier_v3.pt`**. Esto coincide con el diagnóstico del día 8: el techo lo marcan las etiquetas (el maestro, Claude por lotes, saca 0.664 contra la revisión humana), no la cabeza ni la entrada. Queda la ronda B (etiquetas del dueño sobre train, `data/review/train_review.md`).

# Día 8: ronda B (etiquetas del dueño sobre train) — no pasa el criterio

El dueño etiquetó a ciegas 150 oraciones reales de train (60 candidatas CONDITION y 90 en las fronteras RULE/OTHER y RULE/PROCESS, elegidas por margen pequeño en las probabilidades fuera de muestra de v2). Detalle en `train_review.md`.

- **Acuerdo con Claude en esas oraciones:** kappa 0.503; cambian 56 de 150 (37 %). Son oraciones dudosas por construcción, así que el acuerdo es bajo a propósito. La confusión más grande: Claude dijo RULE y el dueño dijo PROCESS (15), OTHER (15) o CONDITION (9).
- **Dataset:** 56 cambios de etiqueta en `data/labels/audit_day8.jsonl` (1.6 % de las 3,393 reales de train); el resto de `train.jsonl` no cambió. Los pliegues se reasignaron (`make_folds.py`) con los mismos tamaños (1,271 y ~530).
- **Reentrenamiento** (mismas configuraciones del ensamble de v2, e5-large, semillas 42-44; `selection.json`):

| Medida | v2 (etiquetas de Claude) | Con las 56 correcciones | Diferencia |
|---|---|---|---|
| Puntaje, una semilla (`mlp_lex_syn1.0`) | 0.7155 | 0.7133 | -0.002 |
| Puntaje del ensamble de 3 semillas | 0.7199 | 0.7225 | +0.003 |
| F1 CV del ensamble | 0.782 | 0.776 | -0.006 |
| F1 con dominio excluido (5), ensamble | 0.658 | 0.669 | +0.011 |
| Recall de CONDITION, una semilla | 0.523 | 0.543 | +0.020 |

**Decisión:** no pasa (+0.003 contra el +0.02 exigido), así que **no se construye `classifier_v3.pt`** y `classifier_v2.pt` se queda. Matices:

- Las dos columnas se miden contra etiquetas distintas (las correcciones también cambian lo que se evalúa en CV), así que la comparación es aproximada.
- El único efecto algo visible es en CONDITION (recall +0.02), la clase que se quería ayudar.
- 56 correcciones son pocas para mover el modelo. Si se quiere probar de verdad, hacen falta cientos de oraciones etiquetadas, no 150.
- Las correcciones quedan aplicadas al dataset: el siguiente reentrenamiento ya las usa.
