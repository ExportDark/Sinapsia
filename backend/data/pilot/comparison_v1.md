# Piloto de etiquetado: Gemini vs. Claude

- Acuerdo: **80/100 = 80 %**; kappa de Cohen: **0.726**
- Acuerdo por dominio: {'academic': 0.72, 'administrative': 0.88, 'commerce': 0.92, 'legal': 0.68}

## Distribución por clase

| clase | Gemini | Claude |
|---|---:|---:|
| RULE | 31 | 24 |
| CONDITION | 9 | 10 |
| PROCESS | 22 | 23 |
| EXCEPTION | 5 | 2 |
| OTHER | 33 | 41 |

## Matriz de confusión (filas = Gemini, columnas = Claude)

| Gemini \ Claude | RULE | CONDITION | PROCESS | EXCEPTION | OTHER |
|---|---:|---:|---:|---:|---:|
| **RULE** | 22 | 1 | 4 | 0 | 4 |
| **CONDITION** | 0 | 7 | 2 | 0 | 0 |
| **PROCESS** | 0 | 0 | 17 | 0 | 5 |
| **EXCEPTION** | 1 | 2 | 0 | 2 | 0 |
| **OTHER** | 1 | 0 | 0 | 0 | 32 |

## 15 desacuerdos (de 20)

- `p076` (academic) Gemini **PROCESS** / Claude **OTHER**: Se apoya en foros, autores, bibliografía, documentales, etc. para sustentar su punto de vista.
  - Razón de Claude: descripción de competencia
- `p098` (commerce) Gemini **RULE** / Claude **PROCESS**: Para la promoción y difusión de aquellos proveedores a quienes se les otorgue el Distintivo, la Procuraduría creará el Padrón que se hará público a través de la página de internet oficial del Distintivo https://distintivodigital.profeco.gob.mx, el cual se actualizará semestralmente.
  - Razón de Claude: actividad: crea y actualiza el padrón
- `p065` (legal) Gemini **RULE** / Claude **OTHER**: Cuarto.- En tanto se expide el Reglamento correspondiente, seguirán aplicándose los capítulos I a IV y VII del Título II del Reglamento del Registro Público de Comercio, publicado en el Diario Oficial de la Federación el 22 de enero de 1979, en lo que no se opongan a lo dispuesto en el presente Decreto.
  - Razón de Claude: disposición transitoria
- `p020` (academic) Gemini **CONDITION** / Claude **PROCESS**: Cuando un Instituto adscrito al TecNM, recibe una solicitud de un estudiante extranjero en movilidad, se le solicita en su idioma de origen y traducidos al español en caso necesario, los siguientes documentos:
  - Razón de Claude: paso: se solicitan documentos
- `p100` (legal) Gemini **EXCEPTION** / Claude **CONDITION**: podrá autorizar la salida voluntaria de los sistemas de ahorro para el retiro de las instituciones de crédito que por ministerio de ley participen en los sistemas de ahorro para el retiro, siempre y cuando se cumplan los siguientes requisitos: Que a juicio de la Junta de Gobierno de la Comisión existan circunstancias económicas, jurídicas, técnicas u operativas que justifiquen la salida de los sistemas de ahorro para el retiro de la institución de crédito de que se trate; y
  - Razón de Claude: siempre y cuando se cumplan requisitos
- `p049` (administrative) Gemini **EXCEPTION** / Claude **RULE**: El apoyo económico únicamente se realizará durante los seis primeros meses aún y cuando el prestador de servicio social continúe prestando su servicio a solicitud de la institución educativa
  - Razón de Claude: restricción: únicamente seis meses
- `p079` (legal) Gemini **RULE** / Claude **CONDITION**: Tratándose de salario por unidad de tiempo, se establecerá específicamente esa naturaleza.
  - Razón de Claude: tratándose de salario por unidad de tiempo
- `p089` (legal) Gemini **OTHER** / Claude **RULE**: De ser el caso, los mecanismos para la modificación o renegociación de las opciones de pago, las condiciones bajo las cuales se realizaría y las implicaciones económicas, tanto para el proveedor como para el consumidor;
  - Razón de Claude: elemento obligatorio de lista
- `p068` (administrative) Gemini **PROCESS** / Claude **OTHER**: Integrar, actualizar, controlar y resguardar los documentos que componen los expedientes de los empleados de la Secretaría de Economía, con la finalidad de contar con documentación actualizada de la historia laboral de los trabajadores para su consulta de las áreas que por sus funciones lo requieran.
  - Razón de Claude: objetivo del procedimiento
- `p093` (academic) Gemini **RULE** / Claude **PROCESS**: Las situaciones no previstas en el presente Lineamiento serán analizadas por el Comité Académico del Instituto y presentadas como recomendaciones al (a la) Director(a) del Instituto para su dictamen.
  - Razón de Claude: trámite: se analizan y presentan
- `p082` (legal) Gemini **RULE** / Claude **OTHER**: TERCERO.- El monto de la multa a que se refiere la fracción III del artículo 25 de la Ley Federal de Protección al Consumidor, se actualiza para quedar en $7,955.08.
  - Razón de Claude: actualización de monto
- `p018` (academic) Gemini **CONDITION** / Claude **PROCESS**: El tiempo, el espacio y el medio que se empleará, es acordado previamente entre los estudiantes y el asesor para realizar esta interacción, previa aprobación del responsable de educación a distancia.
  - Razón de Claude: mecánica acordada entre estudiante y asesor
- `p034` (legal) Gemini **EXCEPTION** / Claude **CONDITION**: Si ésta se niega a recibirla, dicha circunstancia se asentará en el acta respectiva, sin que ello afecte la validez del acto.
  - Razón de Claude: si se niega a recibirla
- `p069` (administrative) Gemini **PROCESS** / Claude **OTHER**: Continúa en la actividad 24.Los archivos se encuentran en el GEOC y corresponden al trámite
  - Razón de Claude: fragmento de flujo sin acción
- `p025` (academic) Gemini **RULE** / Claude **PROCESS**: Las situaciones no previstas en el presente Lineamiento serán analizadas por el Comité Académico del Instituto y presentadas como recomendaciones al (a la) Director(a) del Instituto para su dictamen.
  - Razón de Claude: trámite: se analizan y presentan
