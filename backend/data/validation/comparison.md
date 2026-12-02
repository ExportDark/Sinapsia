# Etiquetado (validation): Gemini vs. Claude

- Acuerdo: **41/50 = 82 %**; kappa de Cohen: **0.739**
- Acuerdo por dominio: {'academic': 0.846, 'administrative': 0.846, 'commerce': 1.0, 'legal': 0.583}

## Distribución por clase

| clase | Gemini | Claude |
|---|---:|---:|
| RULE | 18 | 19 |
| CONDITION | 4 | 5 |
| PROCESS | 9 | 8 |
| EXCEPTION | 0 | 0 |
| OTHER | 19 | 18 |

## Matriz de confusión (filas = Gemini, columnas = Claude)

| Gemini \ Claude | RULE | CONDITION | PROCESS | EXCEPTION | OTHER |
|---|---:|---:|---:|---:|---:|
| **RULE** | 15 | 0 | 0 | 0 | 3 |
| **CONDITION** | 0 | 4 | 0 | 0 | 0 |
| **PROCESS** | 0 | 0 | 8 | 0 | 1 |
| **EXCEPTION** | 0 | 0 | 0 | 0 | 0 |
| **OTHER** | 4 | 1 | 0 | 0 | 14 |

## 9 desacuerdos (de 9)

- `v038` (academic) Gemini **OTHER** / Claude **RULE**: Tiene una evaluación de primera oportunidad para la acreditación de cada competencia en el curso.
  - Razón de Claude: establece una evaluación (ante la duda no OTHER)
- `v014` (legal) Gemini **RULE** / Claude **OTHER**: La aplicación de lo dispuesto en el presente Decreto entrará en vigor en cada una de las entidades federativas al mismo tiempo que la Declaratoria de aplicación gradual que expidan los Congresos Locales para efecto de la entrada en vigor del Código Nacional de Procedimientos Civiles y Familiares, de conformidad con el Artículo Segundo Transitorio del Decreto publicado en el Diario Oficial de la Federación el 7 de junio de 2023.
  - Razón de Claude: vigencia
- `v019` (administrative) Gemini **OTHER** / Claude **CONDITION**: Los datos no son correctos y no cumple con las especificaciones señaladas
  - Razón de Claude: rama de decisión: circunstancia
- `v050` (administrative) Gemini **PROCESS** / Claude **OTHER**: Regresa actividad 6.
  - Razón de Claude: referencia de flujo
- `v024` (legal) Gemini **OTHER** / Claude **RULE**: Son principios básicos en las relaciones de consumo: La educación y divulgación sobre el consumo adecuado de los productos y servicios, que garanticen la libertad para escoger y la equidad en las contrataciones;
  - Razón de Claude: principios básicos (ante la duda no OTHER)
- `v033` (legal) Gemini **RULE** / Claude **OTHER**: actualiza para quedar en la cantidad de $672,112.10.
  - Razón de Claude: fragmento que solo enuncia una cifra
- `v040` (academic) Gemini **OTHER** / Claude **RULE**: En un solo curso se pueden inscribir indistintamente estudiantes en ordinario, repetición y especial.
  - Razón de Claude: permiso: se pueden inscribir
- `v010` (legal) Gemini **RULE** / Claude **OTHER**: TERCERO.- Los juicios y procedimientos judiciales y administrativos actualmente en trámite, así como los que se inicien antes del 19 de abril de 1999 derivados de contratos de arrendamiento de inmuebles para habitación y sus prórrogas, que no se encuentren en los supuestos establecidos en el transitorio anterior, se regirán hasta su conclusión, por las disposiciones del Código de Procedimientos Civiles para el Distrito Federal y de la Ley Federal de Protección al Consumidor, vigentes con anterioridad al 19 de octubre de 1993.
  - Razón de Claude: transitorio
- `v023` (legal) Gemini **OTHER** / Claude **RULE**: Se entiende por visita de verificación la que se practique en los lugares a que se refiere el artículo 96 de acuerdo con lo dispuesto en esta ley, debiéndose: Llevar a cabo las demás acciones tendientes a verificar el cumplimiento de la ley.
  - Razón de Claude: lista: debiéndose llevar a cabo acciones (ante la duda no OTHER)
