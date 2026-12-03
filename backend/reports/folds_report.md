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
| 0 | 483 | 131 | 116 | 13 | 528 | 1271 |
| 1 | 205 | 45 | 117 | 14 | 148 | 529 |
| 2 | 205 | 45 | 117 | 13 | 149 | 529 |
| 3 | 205 | 44 | 116 | 17 | 148 | 530 |
| 4 | 209 | 45 | 116 | 13 | 151 | 534 |

## Dominios por pliegue

| pliegue | academic | administrative | commerce | legal | standards |
|---|---|---|---|---|---|
| 0 | 272 | 97 | 155 | 406 | 341 |
| 1 | 74 | 189 | 0 | 59 | 207 |
| 2 | 91 | 169 | 62 | 134 | 73 |
| 3 | 163 | 139 | 25 | 100 | 103 |
| 4 | 74 | 197 | 41 | 137 | 85 |
