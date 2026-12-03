# Folds sin fuga (día 3)

- Oraciones reales: 2370; grupos: 158; el grupo más grande tiene 587 oraciones.
- Un grupo junta: ventanas de 25 oraciones consecutivas del mismo documento, ítems de la misma introducción de lista y casi duplicados (coseno e5 ≥ 0.95). `StratifiedGroupKFold` reparte los grupos conservando el balance de clases.

## Fuga de casi duplicados (coseno ≥ 0.95)

| folds | pares casi duplicados | pares en folds distintos | filas con vecino casi duplicado en otro fold |
|---|---|---|---|
| anteriores (estratificados por clase) | 4456 | 3576 | 28.7 % |
| nuevos (por grupos) | 4456 | 0 | 0.0 % |

## Reales por pliegue y clase

| pliegue | RULE | CONDITION | PROCESS | EXCEPTION | OTHER | total |
|---|---|---|---|---|---|---|
| 0 | 153 | 21 | 187 | 15 | 130 | 506 |
| 1 | 141 | 25 | 96 | 11 | 131 | 404 |
| 2 | 171 | 30 | 89 | 10 | 345 | 645 |
| 3 | 153 | 23 | 95 | 12 | 130 | 413 |
| 4 | 141 | 23 | 96 | 11 | 131 | 402 |

## Dominios por pliegue

| pliegue | academic | administrative | commerce | legal |
|---|---|---|---|---|
| 0 | 0 | 332 | 22 | 152 |
| 1 | 231 | 97 | 7 | 69 |
| 2 | 2 | 56 | 155 | 432 |
| 3 | 24 | 187 | 62 | 140 |
| 4 | 145 | 134 | 37 | 86 |
