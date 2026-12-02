# Etiquetado (validation2): Gemini vs. Claude

- Acuerdo: **47/50 = 94 %**; kappa de Cohen: **0.903**
- Acuerdo por dominio: {'academic': 0.923, 'administrative': 1.0, 'commerce': 0.917, 'legal': 0.917}

## Distribución por clase

| clase | Gemini | Claude |
|---|---:|---:|
| RULE | 20 | 18 |
| CONDITION | 2 | 2 |
| PROCESS | 5 | 6 |
| EXCEPTION | 0 | 0 |
| OTHER | 23 | 24 |

## Matriz de confusión (filas = Gemini, columnas = Claude)

| Gemini \ Claude | RULE | CONDITION | PROCESS | EXCEPTION | OTHER |
|---|---:|---:|---:|---:|---:|
| **RULE** | 18 | 1 | 1 | 0 | 0 |
| **CONDITION** | 0 | 1 | 0 | 0 | 1 |
| **PROCESS** | 0 | 0 | 5 | 0 | 0 |
| **EXCEPTION** | 0 | 0 | 0 | 0 | 0 |
| **OTHER** | 0 | 0 | 0 | 0 | 23 |

- Basura (`garbled`): Gemini 4, Claude 4, ambos 4
  - solo Gemini: [] · solo Claude: []

## 3 desacuerdos (de 3)

- `w010` (legal) Gemini **RULE** / Claude **PROCESS**: Denunciar ante el Ministerio Público los hechos que puedan ser constitutivos de delitos y que sean de su conocimiento y, ante las autoridades competentes, los actos que constituyan violaciones administrativas que afecten la integridad e intereses de las y los consumidores;
  - Razón de Claude: atribución en infinitivo
- `w020` (commerce) Gemini **CONDITION** / Claude **OTHER**: Así como la eliminación de la copia certificada del contrato de adhesión registrado ante esta Procuraduría, en su lugar entregando copia simple, junto con un escrito del proveedor o en su caso del representante legal en el que se haga constar la fecha y número de registro del mismo, como requisitos para obtener su inscripción en el Registro Público de Casas de Empeño.
  - Razón de Claude: fragmento cortado que describe una reforma
- `w049` (academic) Gemini **RULE** / Claude **CONDITION**: Tiene derecho a cursar en repetición sólo una vez cada asignatura y debe hacerlo en el período escolar inmediato en que se ofrezca ésta, siempre y cuando el Instituto cuente con las condiciones y recursos.
  - Razón de Claude: derecho sujeto a siempre y cuando (regla 2)
