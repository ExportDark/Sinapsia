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
| 0 | 481 | 125 | 121 | 14 | 530 | 1271 |
| 1 | 200 | 46 | 121 | 14 | 146 | 527 |
| 2 | 195 | 46 | 122 | 18 | 146 | 527 |
| 3 | 220 | 46 | 121 | 15 | 147 | 549 |
| 4 | 188 | 46 | 122 | 14 | 149 | 519 |

## Dominios por pliegue

| pliegue | academic | administrative | commerce | legal | standards |
|---|---|---|---|---|---|
| 0 | 272 | 97 | 155 | 406 | 341 |
| 1 | 75 | 176 | 2 | 75 | 199 |
| 2 | 163 | 152 | 25 | 102 | 85 |
| 3 | 128 | 128 | 67 | 115 | 111 |
| 4 | 36 | 238 | 34 | 138 | 73 |
