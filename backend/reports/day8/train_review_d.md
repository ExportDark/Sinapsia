# Etiquetado del dueño sobre train, ronda D (día 8)

- Oraciones contestadas: 150 de 604; cambian de etiqueta: 53.
- «Claude» es la etiqueta vigente en el dataset; «Red» es la predicción fuera de muestra de v2 (`storage/oof_day7`, e5-large: esa oración no estaba en el entrenamiento de su pliegue).

## Por grupo de selección

| Grupo | Contestadas | Acuerdo dueño-Claude | Cambian | F1 macro Claude | F1 macro red |
|---|---|---|---|---|---|
| control | 25 | 92 % | 2 | 0.915 | 0.878 |
| standards | 25 | 44 % | 14 | 0.336 | 0.273 |
| list_items | 5 | 0 % | 5 | 0.000 | 0.750 |
| rule_to_condition_other | 25 | 48 % | 13 | 0.162 | 0.235 |
| network_disagrees | 20 | 70 % | 6 | 0.619 | 0.204 |
| condition | 15 | 73 % | 4 | 0.771 | 0.523 |
| exception | 10 | 70 % | 3 | 0.479 | 0.277 |
| process_other | 10 | 70 % | 3 | 0.492 | 0.205 |
| rule_process | 10 | 70 % | 3 | 0.375 | 0.275 |

## Ruido de etiquetas en todo train (muestra de control, al azar)

- El dueño difiere de Claude en 2 de 25 (8.0 %; intervalo 95 %: 2.2–25.0 %). Es la estimación sin sesgo del ruido que tiene train respecto al criterio del dueño.
- Referencia: en las oraciones dudosas de la ronda B difería en el 37 %.

## Consistencia del propio dueño (oraciones de rondas anteriores, mostradas otra vez)

- 5 oraciones: coincide consigo mismo en 5 (100 %); kappa 1.000.
- Si este kappa es bajo, el techo está en el criterio de las clases y no en el maestro.

## Todas las nuevas contra el criterio del dueño

| Sistema | Exactitud | F1 macro |
|---|---|---|
| Claude (etiqueta vigente) | 63.4 % | 0.623 |
| Red v2 (fuera de muestra) | 49.7 % | 0.494 |

| Claude \ Dueño | RULE | CONDITION | PROCESS | EXCEPTION | OTHER |
|---|---|---|---|---|---|
| RULE | 45 | 6 | 2 | 4 | 22 |
| CONDITION | 8 | 10 | 1 | 0 | 0 |
| PROCESS | 5 | 0 | 16 | 0 | 1 |
| EXCEPTION | 0 | 0 | 0 | 3 | 0 |
| OTHER | 0 | 2 | 2 | 0 | 18 |
