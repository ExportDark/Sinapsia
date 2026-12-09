# Folds sin fuga (día 3)

- Oraciones reales: 3393; grupos: 315; el grupo más grande tiene 1158 oraciones.
- Un grupo junta: ventanas de 25 oraciones consecutivas del mismo documento, ítems de la misma introducción de lista y casi duplicados (coseno e5 ≥ 0.95). `StratifiedGroupKFold` reparte los grupos conservando el balance de clases.

## Fuga de casi duplicados (coseno ≥ 0.95)

| folds | pares casi duplicados | pares en folds distintos | filas con vecino casi duplicado en otro fold |
|---|---|---|---|
| anteriores (estratificados por clase) | 4706 | 0 | 0.0 % |
| nuevos (por grupos) | 4706 | 0 | 0.0 % |

## Reales por pliegue y clase

| pliegue | RULE | CONDITION | PROCESS | EXCEPTION | OTHER | total |
|---|---|---|---|---|---|---|
| 0 | 455 | 125 | 120 | 15 | 559 | 1274 |
| 1 | 210 | 47 | 121 | 16 | 143 | 537 |
| 2 | 191 | 47 | 121 | 18 | 145 | 522 |
| 3 | 190 | 47 | 121 | 16 | 149 | 523 |
| 4 | 207 | 46 | 121 | 15 | 148 | 537 |

## Dominios por pliegue

| pliegue | academic | administrative | commerce | legal | standards |
|---|---|---|---|---|---|
| 0 | 272 | 114 | 157 | 390 | 341 |
| 1 | 93 | 160 | 0 | 79 | 205 |
| 2 | 163 | 163 | 7 | 96 | 93 |
| 3 | 68 | 191 | 34 | 123 | 107 |
| 4 | 78 | 163 | 85 | 148 | 63 |
