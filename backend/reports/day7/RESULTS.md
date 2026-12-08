# Día 7: ronda de mejora del clasificador

Reabre la búsqueda del día 3 (DECISIONS «Decisiones del día 7»). Mismo criterio de selección: puntaje = (F1 CV + F1 con dominio excluido de 5) / 2, mismos pliegues, semillas 42-44, solo oraciones reales. Las pruebas se miraron una sola vez, al final.

**Advertencia:** la verdad de la prueba es la revisión de Claude a ciegas, y Claude es también el maestro que etiquetó train. Las cifras sobre la prueba son más optimistas que con una revisión humana.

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

## Prueba contra la revisión de Claude

| Prueba | Sistema | F1 macro v1 | F1 macro v2 |
|---|---|---|---|
| En dominio (80) | Red neuronal | 0.567 | **0.617** |
| En dominio (80) | LR + banderas | 0.519 | 0.576 |
| Fuera de dominio (100) | Red neuronal | 0.431 | **0.507** |
| Fuera de dominio (100) | LR + banderas | 0.492 | 0.437 |

Mejora clara en ambas pruebas, pero las metas de DECISIONS §12 siguen sin cumplirse: 0.617 contra 0.75 en dominio, y 11 puntos de diferencia fuera de dominio contra ~10. La clase más débil es CONDITION fuera de dominio (F1 0.154). Detalle por clase y matrices en `reports/final/`.

## Costo

e5-large es mucho más lento: 125 ms por oración en CPU (e5 + banderas incluidos) contra 14.5 ms con v1. Es aceptable para ingestar documentos, no para uso interactivo oración por oración. RAG, fusión y segunda pasada siguen con e5-small.

## Filtro por fragmento

Umbral 0.80, igual que v1. **No se recalculó ni se registró la fuga de v2**: los metadatos del modelo no la guardan. DECISIONS pide fuga ≤ 2 %, así que queda pendiente medirla antes de dar por bueno el filtro con v2.

## Pendiente

- Medir la fuga del filtro con v2.
- Comparación con Gemini Flash (necesita cuota).
- Revisión humana de la prueba, opcional.
