# Piloto de etiquetado: Gemini vs. Claude

- Acuerdo: **83/100 = 83 %**; kappa de Cohen: **0.762**
- Acuerdo por dominio: {'academic': 0.76, 'administrative': 0.96, 'commerce': 0.92, 'legal': 0.68}

## Distribución por clase

| clase | Gemini | Claude |
|---|---:|---:|
| RULE | 34 | 24 |
| CONDITION | 6 | 10 |
| PROCESS | 22 | 23 |
| EXCEPTION | 2 | 2 |
| OTHER | 36 | 41 |

## Matriz de confusión (filas = Gemini, columnas = Claude)

| Gemini \ Claude | RULE | CONDITION | PROCESS | EXCEPTION | OTHER |
|---|---:|---:|---:|---:|---:|
| **RULE** | 23 | 6 | 4 | 0 | 1 |
| **CONDITION** | 1 | 4 | 1 | 0 | 0 |
| **PROCESS** | 0 | 0 | 18 | 0 | 4 |
| **EXCEPTION** | 0 | 0 | 0 | 2 | 0 |
| **OTHER** | 0 | 0 | 0 | 0 | 36 |

## 15 desacuerdos (de 17)

- `p079` (legal) Gemini **RULE** / Claude **CONDITION**: Tratándose de salario por unidad de tiempo, se establecerá específicamente esa naturaleza.
  - Razón de Claude: tratándose de salario por unidad de tiempo
- `p098` (commerce) Gemini **RULE** / Claude **PROCESS**: Para la promoción y difusión de aquellos proveedores a quienes se les otorgue el Distintivo, la Procuraduría creará el Padrón que se hará público a través de la página de internet oficial del Distintivo https://distintivodigital.profeco.gob.mx, el cual se actualizará semestralmente.
  - Razón de Claude: actividad: crea y actualiza el padrón
- `p068` (administrative) Gemini **PROCESS** / Claude **OTHER**: Integrar, actualizar, controlar y resguardar los documentos que componen los expedientes de los empleados de la Secretaría de Economía, con la finalidad de contar con documentación actualizada de la historia laboral de los trabajadores para su consulta de las áreas que por sus funciones lo requieran.
  - Razón de Claude: objetivo del procedimiento
- `p020` (academic) Gemini **CONDITION** / Claude **PROCESS**: Cuando un Instituto adscrito al TecNM, recibe una solicitud de un estudiante extranjero en movilidad, se le solicita en su idioma de origen y traducidos al español en caso necesario, los siguientes documentos:
  - Razón de Claude: paso: se solicitan documentos
- `p057` (legal) Gemini **RULE** / Claude **OTHER**: Los convenios aprobados y los laudos emitidos por la Procuraduría tienen fuerza de cosa juzgada y traen aparejada ejecución, lo que podrá promoverse ante los tribunales competentes en la vía de apremio o en juicio ejecutivo, a elección del interesado.
  - Razón de Claude: efecto jurídico descriptivo
- `p089` (legal) Gemini **CONDITION** / Claude **RULE**: De ser el caso, los mecanismos para la modificación o renegociación de las opciones de pago, las condiciones bajo las cuales se realizaría y las implicaciones económicas, tanto para el proveedor como para el consumidor;
  - Razón de Claude: elemento obligatorio de lista
- `p034` (legal) Gemini **RULE** / Claude **CONDITION**: Si ésta se niega a recibirla, dicha circunstancia se asentará en el acta respectiva, sin que ello afecte la validez del acto.
  - Razón de Claude: si se niega a recibirla
- `p093` (academic) Gemini **RULE** / Claude **PROCESS**: Las situaciones no previstas en el presente Lineamiento serán analizadas por el Comité Académico del Instituto y presentadas como recomendaciones al (a la) Director(a) del Instituto para su dictamen.
  - Razón de Claude: trámite: se analizan y presentan
- `p076` (academic) Gemini **PROCESS** / Claude **OTHER**: Se apoya en foros, autores, bibliografía, documentales, etc. para sustentar su punto de vista.
  - Razón de Claude: descripción de competencia
- `p039` (legal) Gemini **RULE** / Claude **CONDITION**: Para determinar la participación de cada trabajador se observarán las normas siguientes: Si los representantes de los trabajadores y del patrón no se ponen de acuerdo, decidirá el Inspector del Trabajo;
  - Razón de Claude: si no se ponen de acuerdo, decide el inspector
- `p025` (academic) Gemini **RULE** / Claude **PROCESS**: Las situaciones no previstas en el presente Lineamiento serán analizadas por el Comité Académico del Instituto y presentadas como recomendaciones al (a la) Director(a) del Instituto para su dictamen.
  - Razón de Claude: trámite: se analizan y presentan
- `p058` (academic) Gemini **PROCESS** / Claude **OTHER**: Incluir más variables en dichos casos de estudio.
  - Razón de Claude: recomendación/objetivo
- `p080` (legal) Gemini **RULE** / Claude **CONDITION**: Cuando con motivo de una visita de verificación se requiera efectuar toma de muestras para verificar el cumplimiento de esta ley, en el acta se deberá indicar el número y tipo de muestras que se obtengan.
  - Razón de Claude: cuando se requiera toma de muestras
- `p086` (legal) Gemini **RULE** / Claude **PROCESS**: La Procuraduría admitirá las pruebas que estime pertinentes y procederá a su desahogo.
  - Razón de Claude: trámite: admite pruebas y desahoga
- `p094` (academic) Gemini **PROCESS** / Claude **OTHER**: Incorpora conocimientos y actividades interdisciplinarias en su aprendizaje.
  - Razón de Claude: descripción de competencia
