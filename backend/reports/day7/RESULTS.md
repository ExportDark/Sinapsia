# Día 7: ronda de mejora del clasificador

Reabre la búsqueda del día 3 (DECISIONS «Decisiones del día 7»). Mismo criterio de selección: puntaje = (F1 CV + F1 con dominio excluido de 5) / 2, mismos pliegues, semillas 42-44, solo oraciones reales. Las pruebas no se usaron para elegir: se midieron al final, primero contra la revisión de Claude y luego contra la humana (mismo modelo, sin reentrenar).

**Verdad de la prueba:** la revisión humana a ciegas del dueño (180 oraciones, 8 de diciembre; `data/review/REVISION_MANUAL.md`). Difiere de la revisión de Claude en 27 oraciones. Antes se midió contra la revisión de Claude (`baseline_v1_claude_review/`, historial); esa referencia era más optimista porque Claude es también el maestro de train.

## Qué entró en `classifier_v2.pt` y qué no

| Palanca | Estado |
|---|---|
| Línea base v1 contra la revisión de Claude | hecha (`baseline_v1_claude_review/`) |
| Limpieza de etiquetas | hecha: 39 cambios en `data/labels/audit_day7.jsonl` |
| Encoder `multilingual-e5-large` | hecho (ganó; `-base` no se evaluó por separado) |
| Estandarizar la entrada, sesgos por clase | no están en el modelo final (no constan en sus metadatos) |
| Contexto (vecinas, lista, perfil del documento) | no implementado (no existe `neural_network/context.py`) |

Por eso la mejora no se puede atribuir palanca por palanca: v2 junta e5-large y las etiquetas limpias. La parte de CV que viene de la limpieza infla la cifra.

## Selección (ensamble de 3 semillas)

Ganador `mlp_lex_syn1.0` (MLP + banderas léxicas, sintéticos con peso 1.0, 17 épocas), ensamblado con `mlpreg_wd1e-4` y `logreg_lex` (pesos 1.0, 1.0, 0.3). Entrada de 1,041 dimensiones (1,024 de e5-large + 17 banderas).

| Métrica (F1 macro) | v1 (día 3, e5-small) | v2 (e5-large) |
|---|---|---|
| CV de 5 pliegues | 0.730 | 0.782 (ensamble) |
| Dominio excluido, 5 dominios | 0.595 | 0.658 |
| Dominio excluido, 4 dominios | n/d | 0.699 |

La red queda 0.001 por encima del baseline LR + banderas en puntaje (0.716 contra 0.714): no hay una diferencia que justifique decir que la red gana por el clasificador en sí. El dominio más difícil es `standards` (0.50).

## Prueba contra la revisión humana

| Prueba | Sistema | F1 macro v1 | F1 macro v2 |
|---|---|---|---|
| En dominio (80) | Red neuronal | 0.539 | **0.548** |
| En dominio (80) | LR + banderas | n/d | 0.559 |
| Fuera de dominio (100) | Red neuronal | 0.400 | **0.512** |
| Fuera de dominio (100) | LR + banderas | n/d | 0.385 |
| En dominio / fuera | Claude (maestro, por lotes) | n/d | 0.664 / 0.824 |

(v1 en `baseline_v1_human_review/`.)

- La mejora de v2 es casi nula en dominio (+0.009) y clara fuera de dominio (+0.112).
- En dominio, la regresión logística con banderas (0.559) queda por encima de la red (0.548): con 80 oraciones la diferencia no es significativa, pero no hay evidencia de que la red gane ahí.
- Metas de DECISIONS §12: **no se cumple** F1 ≥ 0.75 en dominio (0.548). La meta de «fuera de dominio no más de ~10 puntos abajo» sí sale cumplida (4 puntos), pero **solo porque el resultado en dominio es bajo**, no porque la generalización sea buena.
- Clase más débil: CONDITION (F1 0.296 en dominio, 0.205 fuera). Detalle y matrices en `reports/final/`.
- Contra la revisión de Claude, v2 sacaba 0.617 y 0.507: la diferencia con la humana es de unos 7 puntos en dominio.

## Costo

e5-large es mucho más lento: 125 ms por oración en CPU (e5 + banderas incluidos) contra 14.5 ms con v1. Es aceptable para ingestar documentos, no para uso interactivo oración por oración. RAG, fusión y segunda pasada siguen con e5-small.

## Filtro por fragmento

Umbral **0.80** (ya recalculado con v2, `threshold.json`): fuga **0.00 %** (0 de 1,137 fragmentos con oración útil) y 13.7 % de fragmentos omitidos (302 de 2,210), contra 8.1 % con v1. Cumple el tope de 2 %.

## Pendiente

- Comparación con Gemini Flash (necesita cuota).
- Volver a correr la extracción de la demo con el prompt nuevo (`INVOLVES`) y revisar el grafo.
