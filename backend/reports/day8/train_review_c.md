# Etiquetado del dueño sobre train, ronda C (día 8)

- Oraciones contestadas: 150 de 450; cambian de etiqueta: 23.
- «Claude» es la etiqueta vigente en el dataset; «Red» es la predicción fuera de muestra de v2 (`storage/oof_day7`, e5-large: esa oración no estaba en el entrenamiento de su pliegue).

## Por grupo de selección

| Grupo | Contestadas | Acuerdo dueño-Claude | Cambian | F1 macro Claude | F1 macro red |
|---|---|---|---|---|---|
| control | 16 | 81 % | 3 | 0.572 | 0.658 |
| network_disagrees | 22 | 77 % | 5 | 0.771 | 0.201 |
| condition | 32 | 94 % | 2 | 0.931 | 0.812 |
| exception | 13 | 92 % | 1 | 0.944 | 0.886 |
| rule_other | 19 | 89 % | 2 | 0.605 | 0.489 |
| rule_process | 15 | 93 % | 1 | 0.907 | 0.720 |
| process_other | 13 | 77 % | 3 | 0.550 | 0.550 |
| standards | 10 | 40 % | 6 | 0.330 | 0.250 |

## Ruido de etiquetas en todo train (muestra de control, al azar)

- El dueño difiere de Claude en 3 de 16 (18.8 %; intervalo 95 %: 6.6–43.0 %). Es la estimación sin sesgo del ruido que tiene train respecto al criterio del dueño.
- Referencia: en las oraciones dudosas de la ronda B difería en el 37 %.

## Consistencia del propio dueño (oraciones de rondas anteriores, mostradas otra vez)

- 10 oraciones: coincide consigo mismo en 10 (100 %); kappa 1.000.
- Si este kappa es bajo, el techo está en el criterio de las clases y no en el maestro.

## Todas las nuevas contra el criterio del dueño

| Sistema | Exactitud | F1 macro |
|---|---|---|
| Claude (etiqueta vigente) | 83.6 % | 0.849 |
| Red v2 (fuera de muestra) | 69.3 % | 0.648 |

| Claude \ Dueño | RULE | CONDITION | PROCESS | EXCEPTION | OTHER |
|---|---|---|---|---|---|
| RULE | 40 | 7 | 2 | 1 | 5 |
| CONDITION | 1 | 17 | 0 | 0 | 2 |
| PROCESS | 3 | 0 | 16 | 0 | 1 |
| EXCEPTION | 0 | 0 | 0 | 8 | 0 |
| OTHER | 1 | 0 | 0 | 0 | 36 |
