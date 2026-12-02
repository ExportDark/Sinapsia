# Etiquetado (exceptions): Gemini vs. Claude

- Acuerdo: **20/20 = 100 %**; kappa de Cohen: **1.000**
- Acuerdo por dominio: {'academic': 1.0, 'administrative': 1.0, 'commerce': 1.0, 'legal': 1.0}

## Distribución por clase

| clase | Gemini | Claude |
|---|---:|---:|
| RULE | 1 | 1 |
| CONDITION | 0 | 0 |
| PROCESS | 0 | 0 |
| EXCEPTION | 14 | 14 |
| OTHER | 5 | 5 |

## Matriz de confusión (filas = Gemini, columnas = Claude)

| Gemini \ Claude | RULE | CONDITION | PROCESS | EXCEPTION | OTHER |
|---|---:|---:|---:|---:|---:|
| **RULE** | 1 | 0 | 0 | 0 | 0 |
| **CONDITION** | 0 | 0 | 0 | 0 | 0 |
| **PROCESS** | 0 | 0 | 0 | 0 | 0 |
| **EXCEPTION** | 0 | 0 | 0 | 14 | 0 |
| **OTHER** | 0 | 0 | 0 | 0 | 5 |

- Basura (`garbled`): Gemini 4, Claude 4, ambos 4
  - solo Gemini: [] · solo Claude: []

## 0 desacuerdos (de 0)

