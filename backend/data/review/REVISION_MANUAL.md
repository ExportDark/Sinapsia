# Revisión manual de la prueba (a ciegas)

Este es el único trabajo que requiere una persona: etiquetar a mano las 180 oraciones de la prueba. Las etiquetas que hay hoy en `backend/data/review/test_review.csv` las puso Claude (`notes = claude_review`), así que este archivo **no las muestra**, para que tu criterio sea independiente.

**Cómo llenarlo:** escribe la clase después de `Etiqueta:` en cada oración (RULE, CONDITION, PROCESS, EXCEPTION u OTHER) y las dudas en `Nota:`. Cuando termines, dime y paso tus etiquetas a `human_label` y vuelvo a correr `final_report.py`. Alternativa en terminal: `python scripts/review_cli.py` (reanudable).

## Guía de etiquetado

Abre `test_review.csv` y llena **`human_label`** en **todas** las filas con una de estas cinco clases
(no hay etiquetas de modelo a la vista; así tu criterio es independiente). Anota dudas en `notes`.

| Clase | Qué es | Ejemplo |
|---|---|---|
| **RULE** | Obligación, prohibición o permiso independiente | "El proveedor deberá entregar el comprobante al cliente." |
| **CONDITION** | Requisito o circunstancia para acceder a algo o para que algo aplique | "Para abrir una cuenta se requiere identificación oficial vigente." |
| **PROCESS** | Paso, actividad o trámite (quién hace qué) | "El analista recibe la solicitud y la turna al área de crédito." |
| **EXCEPTION** | Caso en que una regla no aplica o se modifica (exclusión explícita) | "Esta política no aplica al personal contratado por honorarios." |
| **OTHER** | Títulos, objetivos, alcances, definiciones, vigencia, referencias, cifras sueltas | "El presente manual tiene por objeto establecer los lineamientos de atención." |

**Desempate:** `EXCEPTION > CONDITION > RULE > PROCESS > OTHER`. Ante la duda entre `OTHER` y otra clase, elige la otra.

**Reglas que más se confunden**
1. Manda la cláusula principal: "Cuando X, el hotel retendrá la primera noche" es RULE; "Para inscribirse, el solicitante debe contar con promedio de 8.5" es CONDITION (requisito de acceso).
2. EXCEPTION exige una exclusión explícita ("salvo", "excepto", "a menos que", "no aplica"). "Siempre y cuando" es CONDITION.
3. En textos normativos, el futuro expresa deber ("La Procuraduría admitirá las pruebas" = RULE). Un paso en presente o infinitivo ("Recibe la solicitud", "Registrar el trámite") es PROCESS.
4. Competencias o responsabilidades ("Corresponde a la Dirección autorizar…") son PROCESS, o RULE si llevan "deberá".
5. Montos: una norma con mecanismo o responsable ("La Comisión fijará cada enero la cuota…") es RULE; un enunciado que solo informa un valor ("…se actualiza para quedar en $1,850.00") es OTHER.
6. Vigencia, entrada en vigor, derogaciones y publicación: OTHER. Principios abstractos y definiciones: OTHER (pero una lista bajo "Son obligaciones del proveedor:" es RULE en cada inciso).
7. Permisos ("podrá") y compromisos ("se comprometen a…") son RULE. Fragmentos cortados o que solo dicen una cifra: OTHER.
8. "Siempre que / siempre y cuando X, [efecto]": si la condición va al inicio y lo principal es una consecuencia, es RULE ("Siempre que el producto presente defectos de fábrica, el proveedor sustituirá el artículo."; "Siempre y cuando el pago se realice en los primeros cinco días, se aplicará una bonificación."). Es CONDITION si la condición cierra la oración como requisito de acceso ("El reembolso procede siempre que el producto se devuelva sin uso.").

9. Los nodos de decisión de un flujo (afirmaciones o preguntas que bifurcan un procedimiento, como "¿Cumple con los requisitos?" o "La documentación es correcta") son CONDITION. Las referencias de flujo sin contenido ("Inicio", "Fin", "Conector A") son OTHER.

Las filas `test_out` son de un dominio distinto al del entrenamiento; las `test_in` son todas las oraciones del capítulo 12.


---


## En dominio (cap. 12 TecNM) — `test_in`

**1.** `tecnm_cap12_residencia-0000` · academic · p. 1

> Establecer la normativa y actividades que son aplicados en la planeación, operación y acreditación de la Residencia Profesional de los planes de estudio de nivel licenciatura para la formación y desarrollo de competencias profesionales de las Instituciones adscritas al TecNM.

Etiqueta: OTHER
Nota: 

**2.** `tecnm_cap12_residencia-0001` · academic · p. 1

> Se aplica a todos los Institutos, Unidades y Centros adscritos al TecNM.

Etiqueta: OTHER
Nota: 

**3.** `tecnm_cap12_residencia-0002` · academic · p. 1

> La Residencia Profesional es una estrategia educativa de carácter curricular, que permite al estudiante emprender un proyecto teórico-práctico, analítico, reflexivo, crítico y profesional; con el propósito de resolver un problema específico de la realidad social y productiva, para fortalecer y aplicar sus competencias profesionales.

Etiqueta: OTHER
Nota: 

**4.** `tecnm_cap12_residencia-0003` · academic · p. 1

> El proyecto de Residencia Profesional puede realizarse de manera individual, grupal o interdisciplinaria; dependiendo de los requerimientos, condiciones y características del proyecto de la empresa, organismo o dependencia.

Etiqueta: RULE
Nota: 

**5.** `tecnm_cap12_residencia-0004` · academic · p. 1

> La Residencia Profesional puede ser realizada a través de proyectos integradores, bajo el esquema de educación dual, entre otros (ver numeral 12.4.7.1).

Etiqueta: RULE
Nota: 

**6.** `tecnm_cap12_residencia-0005` · academic · p. 2

> Programa Institucional de Innovación y Desarrollo (PIID).

Etiqueta: OTHER
Nota: 

**7.** `tecnm_cap12_residencia-0006` · academic · p. 2

> El valor curricular para la Residencia Profesional es de 10 créditos, y su duración queda determinada por un período de cuatro meses como tiempo mínimo y seis meses como tiempo máximo, debiendo acumularse 500 horas.

Etiqueta: OTHER
Nota: 

**8.** `tecnm_cap12_residencia-0007` · academic · p. 2

> La Residencia Profesional se cursa por una única ocasión.

Etiqueta: RULE
Nota: 

**9.** `tecnm_cap12_residencia-0008` · academic · p. 2

> En el caso de existir causas justificadas fuera del alcance del residente, es necesario proponer una segunda asignación de proyecto de Residencia Profesional, como se menciona en el numeral 12.4.6.5.

Etiqueta: RULE
Nota: 

**10.** `tecnm_cap12_residencia-0009` · academic · p. 2

> La Subdirección Académica en conjunto con la Subdirección de Planeación y Vinculación, a través de la División de Estudios Profesionales o sus equivalentes en los Institutos Tecnológicos Descentralizados, son los responsables de formular, operar y evaluar el programa semestral de Residencia Profesional, contando con el apoyo de los Departamentos Académicos y del Departamento de Gestión Tecnológica y Vinculación o su equivalente en los Institutos Tecnológicos Descentralizados.

Etiqueta: PROCESS
Nota: 

**11.** `tecnm_cap12_residencia-0010` · academic · p. 2

> El Departamento de Gestión Tecnológica y Vinculación o el su equivalente en los Institutos Tecnológicos Descentralizados en colaboración con la Academia identifican necesidades en las empresas, organismos o dependencias para generar proyectos pertinentes a la Residencia Profesional.

Etiqueta: PROCESS
Nota: 

**12.** `tecnm_cap12_residencia-0011` · academic · p. 3

> La Subdirección de Planeación y Vinculación, a través del Departamento de Gestión Tecnológica y Vinculación o sus equivalentes en los Institutos Tecnológicos Descentralizados, es el responsable de difundir el presente Lineamiento para la Operación y Acreditación de la Residencia Profesional, procedimientos e instrumentos a los que se sujeta.

Etiqueta: PROCESS
Nota: 

**13.** `tecnm_cap12_residencia-0012` · academic · p. 3

> El proyecto de Residencia Profesional debe ser autorizado por el (la) Jefe(a) del Departamento Académico, previo análisis de la Academia.

Etiqueta: RULE
Nota: 

**14.** `tecnm_cap12_residencia-0013` · academic · p. 3

> Tecnológicos Descentralizados, es el responsable de emitir el acta de calificación de Residencia Profesional a los Departamentos Académicos.

Etiqueta: PROCESS
Nota: 

**15.** `tecnm_cap12_residencia-0014` · academic · p. 3

> El (la) Director(a) del Instituto es el único facultado para firmar bases de concertación y/o convenios con las empresas, organismos o dependencias nacionales.

Etiqueta: RULE
Nota: 

**16.** `tecnm_cap12_residencia-0015` · academic · p. 3

> Para el caso de dependencias internacionales se necesita previa autorización del Director General del TecNM.

Etiqueta: CONDITION
Nota: 

**17.** `tecnm_cap12_residencia-0016` · academic · p. 3

> Comisiona a integrantes de la Academia para que en colaboración con los Departamentos Académicos y del Departamento de Gestión Tecnológica y Vinculación o su equivalente en los Institutos Tecnológicos Descentralizados, identifiquen necesidades en las empresas, organismos o dependencias para generar proyectos pertinentes a la Residencia Profesional.

Etiqueta: PROCESS
Nota: 

**18.** `tecnm_cap12_residencia-0017` · academic · p. 3

> Es el responsable de emitir la relación de proyectos internos y externos propuestos por la Academia y entregarla al Departamento de Gestión Tecnológica y Vinculación o su equivalente en los Institutos Tecnológicos Descentralizados.

Etiqueta: PROCESS
Nota: 

**19.** `tecnm_cap12_residencia-0018` · academic · p. 4

> Asigna al asesor interno con base en la lista de proyectos internos y externos propuestos por la Academia, el cual mantiene un contacto efectivo y constante con el asesor externo durante la ejecución del proyecto.

Etiqueta: PROCESS
Nota: 

**20.** `tecnm_cap12_residencia-0019` · academic · p. 4

> Determina el número de profesores asignados como asesores internos en proyectos interdisciplinarios, integradores y de educación dual, de acuerdo con lo propuesto por la Academia.

Etiqueta: PROCESS
Nota: 

**21.** `tecnm_cap12_residencia-0020` · academic · p. 4

> Nombra nuevo asesor del proyecto de Residencia Profesional, en caso de que el asesor interno asignado no pueda concluir con las actividades de asesoría o no cumpla con las actividades programadas de acuerdo a su función, analizando las causas.

Etiqueta: PROCESS
Nota: 

**22.** `tecnm_cap12_residencia-0021` · academic · p. 4

> Debe contribuir con la promoción de convenios, bases de concertación y la detección de oportunidades y necesidades en las empresas, organismos o dependencias para generar proyectos pertinentes a la Residencia Profesional de los diferentes sectores a nivel nacional e internacional.

Etiqueta: RULE
Nota: 

**23.** `tecnm_cap12_residencia-0022` · academic · p. 4

> Es el responsable de elaborar la base de concertación y/o convenios, donde se especifican los términos legales (responsabilidades médicas y de accidentes laborales), para su autorización por el (la) Director(a) del Instituto.

Etiqueta: PROCESS
Nota: 

**24.** `tecnm_cap12_residencia-0024` · academic · p. 5

> Es responsable de promover los proyectos de Residencia Profesional, a través de los Departamentos Académicos y con el apoyo del Departamento de Gestión Tecnológica y Vinculación o su equivalente en los Institutos Tecnológicos Descentralizados.

Etiqueta: PROCESS
Nota: 

**25.** `tecnm_cap12_residencia-0025` · academic · p. 5

> Debe informar al Departamento de Gestión Tecnológica y Vinculación o su equivalente en los Institutos Tecnológicos Descentralizados y a los Departamentos Académicos, del número de Residencias Profesionales requeridas por carrera en cada semestre.

Etiqueta: RULE
Nota: 

**26.** `tecnm_cap12_residencia-0026` · academic · p. 5

> A través de la coordinación de carrera, debe de asesorar al estudiante en la elección de su proyecto, para que éste sea acorde con las competencias adquiridas, expectativas de desarrollo del estudiante y el perfil de egreso de su carrera.

Etiqueta: RULE
Nota: 

**27.** `tecnm_cap12_residencia-0027` · academic · p. 5

> Es responsable de elaborar el expediente por cada proyecto propuesto por la Academia y avalado por el (la) Jefe(a) de Departamento Académico, resguardándolos y administrándolos, a través de un banco de proyectos de Residencias Profesionales relativos a su carrera, al cual pueden recurrir los estudiantes para seleccionar su proyecto.

Etiqueta: PROCESS
Nota: 

**28.** `tecnm_cap12_residencia-0028` · academic · p. 5

> Debe verificar que el candidato para realizar la Residencia Profesional cumpla con los siguientes requisitos:

Etiqueta: RULE
Nota: 

**29.** `tecnm_cap12_residencia-0030` · academic · p. 5

> Acreditación de todas las actividades complementarias.

Etiqueta: CONDITION
Nota: 

**30.** `tecnm_cap12_residencia-0031` · academic · p. 5

> Tener aprobado al menos el 80% de créditos de su plan de estudios.

Etiqueta: CONDITION
Nota: 

**31.** `tecnm_cap12_residencia-0033` · academic · p. 6

> Debe de realizar la asignación de proyectos de Residencia Profesional a través de la coordinación de carrera, por cualquiera de los siguientes mecanismos:

Etiqueta: PROCESS
Nota: 

**32.** `tecnm_cap12_residencia-0034` · academic · p. 6

> Selección en un banco de proyectos de Residencias Profesionales relativos a su carrera o interdisciplinarios, integradores o de educación dual.

Etiqueta: PROCESS
Nota: 

**33.** `tecnm_cap12_residencia-0035` · academic · p. 6

> Si existe una propuesta de un proyecto por parte del estudiante al (a la) coordinador(a) de carrera, debe ser avalado por la Academia y autorizado por el (la) Jefe(a) del Departamento Académico.

Etiqueta: RULE
Nota: 

**34.** `tecnm_cap12_residencia-0036` · academic · p. 6

> En el caso de que el estudiante sea trabajador de alguna empresa, organismo o dependencia puede proponer su propio proyecto de Residencia Profesional a la División de Estudios Profesionales o su equivalente en los Institutos Tecnológicos Descentralizados, el cual debe ser avalado por la Academia y autorizado por el (la) Jefe(a) del Departamento Académico.

Etiqueta: RULE
Nota: 

**35.** `tecnm_cap12_residencia-0037` · academic · p. 6

> La asignación de proyectos de Residencia Profesional se debe realizar en periodos previos a la elección de la carga académica del inicio al periodo escolar.

Etiqueta: RULE
Nota: 

**36.** `tecnm_cap12_residencia-0038` · academic · p. 6

> La Residencia Profesional sólo se autoriza en periodos intermedios si la empresa, organismo o dependencia demanda la participación de residentes;

Etiqueta: RULE
Nota: 

**37.** `tecnm_cap12_residencia-0039` · academic · p. 6

> quedando sujeto a que se tenga el tiempo suficiente para no afectar su desempeño y se cuente con asesor interno disponible que tenga las competencias profesionales acordes al proyecto que se le asigne para atender la demanda.

Etiqueta: CONDITION
Nota: 

**38.** `tecnm_cap12_residencia-0040` · academic · p. 7

> La empresa, organismo o dependencia designa al asesor externo, quien participará en la evaluación de la Residencia Profesional, asentando la calificación en los formatos de evaluación (ver Anexo XXIX y Anexo XXX).

Etiqueta: PROCESS
Nota: 

**39.** `tecnm_cap12_residencia-0041` · academic · p. 7

> El asesor interno en conjunto con el asesor externo determinan la cantidad de estudiantes y el perfil académico requerido para el desarrollo del proyecto, con la autorización del (de la) Jefe(a) de Departamento Académico.

Etiqueta: PROCESS
Nota: 

**40.** `tecnm_cap12_residencia-0042` · academic · p. 7

> Los asesores interno y externo supervisan el reporte preliminar mediante el formato electrónico que elabora el estudiante, de acuerdo con la estructura del Anexo XXVII.

Etiqueta: PROCESS
Nota: 

**41.** `tecnm_cap12_residencia-0043` · academic · p. 7

> El asesor interno debe tener las competencias profesionales acordes al proyecto que se le asigne.

Etiqueta: RULE
Nota: 

**42.** `tecnm_cap12_residencia-0044` · academic · p. 7

> Los asesores interno y externo, asesoran y supervisan a los residentes en la solución de problemas y explicación de temas relacionados con el proyecto y en los horarios previamente establecidos y autorizados en su plan de trabajo.

Etiqueta: PROCESS
Nota: 

**43.** `tecnm_cap12_residencia-0045` · academic · p. 7

> El asesor interno puede realizar funciones de asesoría de la Residencia Profesional en otros Departamentos Académicos.

Etiqueta: RULE
Nota: 

**44.** `tecnm_cap12_residencia-0046` · academic · p. 7

> El tiempo de asesoría para la Residencia Profesional puede ser de un rango de 1 a 2 horas por semana, para su inclusión en el programa de trabajo, utilizando las tecnologías de información y comunicación (TIC) o cualquier medio de seguimiento.

Etiqueta: OTHER
Nota: 

**45.** `tecnm_cap12_residencia-0047` · academic · p. 7

> Los asesores interno y externo deben comunicarse en al menos cuatro momentos de manera presencial o virtual; la primera para determinar las características del proyecto (mencionado en el numeral 12.4.5.2), las dos posteriores con el propósito de evaluar al residente en dos etapas parciales y la cuarta para la evaluación del reporte de Residencia Profesional (ver Anexo XXIX y Anexo XXX).

Etiqueta: RULE
Nota: 

**46.** `tecnm_cap12_residencia-0048` · academic · p. 8

> El asesor interno debe entregar un informe semestral al (a la) Jefe(a) de Departamento Académico correspondiente de las actividades realizadas durante sus horas de asesoría de Residencia Profesional.

Etiqueta: RULE
Nota: 

**47.** `tecnm_cap12_residencia-0049` · academic · p. 8

> El asesor interno debe promover entre los residentes el registro de la propiedad intelectual de las obras, productos o proceso en aquellos casos en que sean aplicables, así como el respeto a las normativas correspondientes, resultado de la Residencia Profesional.

Etiqueta: RULE
Nota: 

**48.** `tecnm_cap12_residencia-0050` · academic · p. 8

> El asesor interno propone al (a la) Jefe(a) de Departamento Académico, la presencia de contenido susceptible de registro de propiedad intelectual en el proyecto, en aquellos casos en que sean aplicables.

Etiqueta: PROCESS
Nota: 

**49.** `tecnm_cap12_residencia-0051` · academic · p. 8

> Los asesores interno y externo revisan el reporte de residencia profesional y lo evalúan de acuerdo con el formato de evaluación (ver Anexo XXX).

Etiqueta: PROCESS
Nota: 

**50.** `tecnm_cap12_residencia-0052` · academic · p. 8

> Es responsable de cumplir con un trabajo profesional basado en las competencias adquiridas.

Etiqueta: RULE
Nota: 

**51.** `tecnm_cap12_residencia-0053` · academic · p. 8

> El horario diario de actividades del residente en el desarrollo de su proyecto lo establece la empresa, organismo o dependencia, según el acuerdo existente entre ésta y el Instituto.

Etiqueta: PROCESS
Nota: 

**52.** `tecnm_cap12_residencia-0054` · academic · p. 8

> Cuando el estudiante realiza su Residencia Profesional, debe reinscribirse al Instituto (si es de acuerdo al numeral 12.4.4.8 se debe reinscribir en el periodo inmediato que establezca el Instituto), optando por lo siguiente:

Etiqueta: RULE
Nota: 

**53.** `tecnm_cap12_residencia-0055` · academic · p. 8

> Exclusiva de la Residencia profesional si se realiza a tiempo completo.

Etiqueta: CONDITION
Nota: 

**54.** `tecnm_cap12_residencia-0056` · academic · p. 9

> Cuando determine la División de Estudios Profesionales o su equivalente en los Institutos Tecnológicos Descentralizados, en colaboración con el (la) coordinador(a) de carrera, tomando en

Etiqueta: CONDITION
Nota: Fragmento que continúa la condición iniciada en la oración 52.

**55.** `tecnm_cap12_residencia-0057` · academic · p. 10

> cuenta el historial académico del estudiante, que demuestre si puede atender adecuadamente sus actividades académicas sin descuidar su desempeño en la Residencia Profesional.

Etiqueta: CONDITION
Nota: Continuación de la condición iniciada en la oración 52 y desarrollada en la 54.

**56.** `tecnm_cap12_residencia-0058` · academic · p. 10

> Cuando el estudiante realice la Residencia Profesional en el extranjero, deberá sujetarse al lineamiento vigente referente a la movilidad estudiantil (ver CAPÍTULO 8).

Etiqueta: RULE
Nota: 

**57.** `tecnm_cap12_residencia-0059` · academic · p. 10

> Una vez seleccionado el proyecto de Residencia Profesional el estudiante debe entrevistarse con su asesor interno y externo, para ser orientado en la elaboración del reporte preliminar y estructurar conjuntamente la metodología de trabajo acorde con las expectativas del proyecto.

Etiqueta: PROCESS
Nota: 

**58.** `tecnm_cap12_residencia-0060` · academic · p. 10

> Por circunstancias especiales, no imputables al residente, tales como:

Etiqueta: CONDITION
Nota: 

**59.** `tecnm_cap12_residencia-0061` · academic · p. 10

> huelgas, bancarrota, cierre de empresa, organismo o dependencia, cambio de políticas empresariales o cualquier otra causa plenamente justificada, puede solicitar la cancelación y reasignación de otro proyecto de Residencia Profesional a la División de Estudios Profesionales o su equivalente en los Institutos Tecnológicos Descentralizados.

Etiqueta: RULE
Nota: 

**60.** `tecnm_cap12_residencia-0062` · academic · p. 10

> El residente dispone de quince días naturales como tiempo máximo a partir de la fecha en que concluyó las actividades de la Residencia Profesional, para entregar el reporte de Residencia Profesional en formato digital a la División de Estudios Profesionales o su equivalente en los Institutos Tecnológicos Descentralizados.

Etiqueta: RULE
Nota: 

**61.** `tecnm_cap12_residencia-0063` · academic · p. 10

> La residencia profesional se acredita mediante la realización de proyectos internos o externos de carácter local, regional, nacional o internacional, en cualquiera de los siguientes ámbitos:

Etiqueta: RULE
Nota: 

**62.** `tecnm_cap12_residencia-0064` · academic · p. 10

> Sectores social, productivo de bienes y servicios;

Etiqueta: OTHER
Nota: 

**63.** `tecnm_cap12_residencia-0067` · academic · p. 11

> Diseño y/o construcción de equipo;

Etiqueta: OTHER
Nota: 

**64.** `tecnm_cap12_residencia-0068` · academic · p. 11

> Evento Nacional de Innovación Tecnológica participantes en la etapa nacional;

Etiqueta: OTHER
Nota: 

**65.** `tecnm_cap12_residencia-0069` · academic · p. 11

> Veranos científicos o de investigación;

Etiqueta: OTHER
Nota: 

**66.** `tecnm_cap12_residencia-0070` · academic · p. 11

> Proyectos propuestos por la academia que cuente con la autorización del Departamento Académico;

Etiqueta: OTHER
Nota: 

**67.** `tecnm_cap12_residencia-0072` · academic · p. 11

> Proyectos bajo el enfoque de educación dual.

Etiqueta: OTHER
Nota: 

**68.** `tecnm_cap12_residencia-0073` · academic · p. 11

> Una vez concluido el reporte de Residencia Profesional, la asignación de la calificación alcanzada, la realiza el asesor interno y externo con base al Anexo XXX.

Etiqueta: PROCESS
Nota: 

**69.** `tecnm_cap12_residencia-0074` · academic · p. 11

> El asesor interno debe asentar la calificación final, con base en lo establecido en el numeral 12.4.7.4.

Etiqueta: RULE
Nota: 

**70.** `tecnm_cap12_residencia-0075` · academic · p. 11

> Se considera que una Residencia Profesional se ha concluido cuando cumpla con los dos siguientes puntos:

Etiqueta: CONDITION
Nota: 

**71.** `tecnm_cap12_residencia-0076` · academic · p. 11

> Entrega del reporte de Residencia Profesional en formato digital al Departamento Académico.

Etiqueta: CONDITION
Nota: 

**72.** `tecnm_cap12_residencia-0077` · academic · p. 11

> Se tenga el acta de calificación final de la Residencia Profesional.

Etiqueta: CONDITION
Nota: 

**73.** `tecnm_cap12_residencia-0078` · academic · p. 11

> Es requisito para la acreditación de la Residencia Profesional se cumplan con los dos puntos:

Etiqueta: RULE
Nota: 

**74.** `tecnm_cap12_residencia-0079` · academic · p. 11

> Resultado de los dos reportes de evaluación y seguimiento, que tienen una ponderación del 10% cada uno de la calificación final (ver Anexo XXIX).

Etiqueta: CONDITION
Nota: 

**75.** `tecnm_cap12_residencia-0080` · academic · p. 11

> Resultado obtenido en el formato de evaluación del reporte de Residencia Profesional, que tienen una ponderación del 80% de la calificación final (ver Anexo XXX).

Etiqueta: CONDITION
Nota: 

**76.** `tecnm_cap12_residencia-0081` · academic · p. 12

> Si los requerimientos y las características del proyecto de la empresa, organismo o dependencia, demandan la participación simultánea de dos o más estudiantes, se elabora un solo reporte de residencia profesional que integra las actividades desarrolladas por cada estudiante, y se sujeta a las evaluaciones establecidas.

Etiqueta: RULE
Nota: 

**77.** `tecnm_cap12_residencia-0082` · academic · p. 12

> Para el caso que la Residencia Profesional se realice a través de un proyecto integrador, se evalúa adecuando el informe del proyecto integrador al reporte de Residencia Profesional (Anexo XXVIII), considerándolo con un porcentaje del 100% de la calificación final (Anexo XXX).

Etiqueta: RULE
Nota: 

**78.** `tecnm_cap12_residencia-0083` · academic · p. 12

> Para el caso que la Residencia Profesional se realice a través de un enfoque de educación dual, se evalúa adecuando el informe de educación dual al reporte de Residencia Profesional (Anexo XXVIII) considerándolo con un porcentaje del 100% de la calificación final (Anexo XXX).

Etiqueta: RULE
Nota: 

**79.** `tecnm_cap12_residencia-0084` · academic · p. 12

> Tecnológica que pasen a la fase nacional, y verano científicos o de investigación, se considera la integración de un expediente con la memoria del proyecto, cronograma de actividades con sus respectivas evidencias que demuestre el tiempo empleado en la elaboración del proyecto.

Etiqueta: CONDITION
Nota: Fragmento de una oración anterior; se clasifica como requisito documental para esos casos.

**80.** `tecnm_cap12_residencia-0085` · academic · p. 12

> Las situaciones no previstas en el presente Lineamiento serán analizadas por el Comité Académico del Instituto y presentadas como recomendaciones al (a la) Director(a) del Instituto para su dictamen.

Etiqueta: PROCESS
Nota: 


## Fuera de dominio — `test_out`

**81.** `sat_cartaporte_faq_aereo-0004` · logistics_tax · p. 2

> Tampoco estás obligado a emitir factura electrónica con complemento Carta Porte, cuando utilices vehículos de carga con características que no excedan los pesos y dimensiones de un camión tipo C2, conforme a lo establecido en la NOM-012-SCT-2-2017 o la que la sustituya, siempre que en su trayecto la longitud del tramo federal que se pretenda utilizar no exceda de un radio de distancia de 30 kilómetros entre el origen inicial y el destino final, incluyendo los puntos intermedios del traslado.

Etiqueta: EXCEPTION
Nota: 

**82.** `sat_cartaporte_faq_aereo-0032` · logistics_tax · p. 4

> No se consideran tramos de jurisdicción federal cuando los vehículos circulen dentro de las aduanas, aeropuertos, puertos marítimos o terminales ferroviarias de conformidad con las disposiciones aplicables.

Etiqueta: OTHER
Nota: 

**83.** `sat_cartaporte_faq_aereo-0033` · logistics_tax · p. 4

> Por otro lado, un tramo es local cuando el traslado de los bienes y/o mercancías se realiza dentro de una localidad, comunidad, estado o entre estados del territorio nacional siempre que no implique transitar por alguna carretera federal.

Etiqueta: OTHER
Nota: 

**84.** `sat_cartaporte_faq_aereo-0035` · logistics_tax · p. 4

> Adicionalmente, se proporcionan las siguientes ligas en las que se pueden visualizar los tramos que conforman la red federal: Documentos cartográficos elaborados por la SCT https://www.sct.gob.mx/planeacion/cartografia/

Etiqueta: OTHER
Nota: 

**85.** `sat_cartaporte_faq_aereo-0041` · logistics_tax · p. 5

> ¿Quiénes no están obligados a incorporar el complemento Carta Porte en la factura electrónica ya sea de tipo ingreso o traslado?

Etiqueta: OTHER
Nota: 

**86.** `sat_cartaporte_faq_aereo-0042` · logistics_tax · p. 5

> Todas las empresas o personas que trasladen bienes y/o mercancías de manera local no están obligadas a emitir una factura electrónica de tipo ingreso o traslado con complemento Carta Porte.

Etiqueta: EXCEPTION
Nota: 

**87.** `sat_cartaporte_faq_aereo-0045` · logistics_tax · p. 5

> En relación a los numerales 1 y 2, conviene destacar que aun y cuando no se expida el complemento Carta Porte, se debe emitir una factura electrónica de tipo ingreso por los servicios que se presten a cambio de una remuneración, asimismo, cabe mencionar que las excepciones descritas en los numerales antes mencionados no son aplicables cuando se trata del traslado de mercancías que se presenten ante el Mecanismo de Selección Automatizado en operaciones de comercio exterior en términos de las disposiciones aduaneras que resulten aplicables.

Etiqueta: EXCEPTION
Nota: 

**88.** `sat_cartaporte_faq_aereo-0049` · logistics_tax · p. 6

> No están obligadas a emitir la factura electrónica con complemento Carta Porte las personas físicas que presten servicios a través de dichas plataformas tecnológicas y realicen traslados de mercancías a nivel local.

Etiqueta: EXCEPTION
Nota: 

**89.** `sat_cartaporte_faq_aereo-0050` · logistics_tax · p. 6

> Tampoco están obligadas las personas que usen vehículos de carga con características que no excedan los pesos y dimensiones de un camión tipo “C2”, conforme a lo establecido en la NOM-012-SCT-2-2017 o la que la sustituya, por lo que pueden emitir una factura electrónica de tipo ingreso o traslado, según corresponda, sin complemento Carta Porte siempre que en su trayecto la longitud del tramo federal que se pretende utilizar no exceda de un radio de distancia de 30 kilómetros entre el origen y el destino final, incluyendo los puntos intermedios del traslado.

Etiqueta: EXCEPTION
Nota: 

**90.** `sat_cartaporte_faq_aereo-0055` · logistics_tax · p. 6

> Es importante aclarar que, si tuviste que transitar por una carretera federal para llegar a la terminal aeroportuaria y el vehículo excede los pesos y dimensiones de un camión tipo “C2”, debes emitir una factura electrónica de tipo ingreso o traslado con complemento Carta Porte, según aplique.

Etiqueta: RULE
Nota: 

**91.** `sat_cartaporte_faq_aereo-0059` · logistics_tax · p. 6

> Cuando se contrata el servicio de una empresa de logística, esta solo emitirá la factura electrónica de tipo ingreso sin complemento Carta Porte por dicho servicio a su cliente y la empresa transportista que realice el traslado será quien deba emitir la factura electrónica de tipo ingreso con complemento Carta Porte.

Etiqueta: PROCESS
Nota: 

**92.** `sat_cartaporte_faq_aereo-0067` · logistics_tax · p. 7

> Sí, es obligatoria su emisión previa a que las mercancías se presenten ante el Mecanismo de Selección Automatizado en operaciones de comercio exterior (para importación o exportación), excepto cuando el traslado de las mismas se realice por transportistas residentes en el extranjero sin establecimiento permanente en territorio nacional o tratándose de aquellas mercancías que estén relacionas con la clave de pedimento V1, V5 y V7 o cuando la mercancía no se presente físicamente ante el Mecanismo de Selección Automatizado para realizar el despacho.

Etiqueta: EXCEPTION
Nota: 

**93.** `sat_cartaporte_faq_aereo-0072` · logistics_tax · p. 7

> Fundamento: Artículos 29 y 29-A del CFF, reglas 2.7.7.1.1., 2.7.7.1.2., 2.7.7.2.6. y 2.7.7.2.7. de la RMF para 2024, reglas 2.4.12., 3.1.21., 3.1.32. y 3.1.33. de las RGCE para 2024.

Etiqueta: OTHER
Nota: 

**94.** `sat_cartaporte_faq_aereo-0258` · logistics_tax · p. 10

> Fundamento: Artículo 27 de la Ley del ISR, Artículos 29, 29-A, 83, fracción XII, 84, fracción IV, inciso d), y 103, fracciones XXII y XXIII del CFF, regla 2.7.7.1.1. de la RMF para 2024.

Etiqueta: OTHER
Nota: 

**95.** `sat_cartaporte_faq_aereo-0264` · logistics_tax · p. 11

> No, el SAT cuenta con una aplicación para generar tu factura electrónica de manera gratuita, para lo cual solo requieres de tu e.firma (firma electrónica), si eres persona física, y en el caso de las personas morales requieres del Certificado de Sello Digital, por lo que no es necesario contratar los servicios de un Proveedor Autorizado de Certificación de CFDI (PCCFDI) o de algún sistema de facturación.

Etiqueta: CONDITION
Nota: 

**96.** `sat_cartaporte_faq_aereo-0265` · logistics_tax · p. 11

> En la siguiente liga puedes ingresar a la aplicación: https://portal.facturaelectronica.sat.gob.mx/ Fundamento: Artículo 29 del CFF, regla 2.7.1.6. de la RMF para 2024.

Etiqueta: PROCESS
Nota: 

**97.** `sat_cartaporte_faq_aereo-0266` · logistics_tax · p. 11

> ¿Tengo que ir a una oficina del SAT a hacer algún trámite para poder emitir facturas con complemento Carta Porte?

Etiqueta: OTHER
Nota: 

**98.** `sat_cartaporte_faq_aereo-0278` · logistics_tax · p. 12

> ¿Hay alguna certificación sobre el complemento Carta Porte que emita el SAT?

Etiqueta: OTHER
Nota: 

**99.** `sat_cartaporte_faq_aereo-0283` · logistics_tax · p. 12

> Sí, en la herramienta gratuita del SAT “Genera tu factura” se habilitaron las opciones a partir del 1 de enero de 2022 para emitir facturas electrónicas de tipo ingreso o traslado con complemento Carta Porte.

Etiqueta: OTHER
Nota: 

**100.** `sat_cartaporte_faq_aereo-0285` · logistics_tax · p. 12

> Soy una empresa dedicada al transporte de bienes y/o mercancías, ¿es necesario expedir la factura electrónica de tipo ingreso con complemento Carta Porte para estar en posibilidad de acreditar su traslado en territorio nacional?

Etiqueta: OTHER
Nota: 

**101.** `sat_cartaporte_faq_aereo-0288` · logistics_tax · p. 13

> Conviene destacar que, incluso cuando no se expida el complemento Carta Porte, se debe emitir una factura electrónica de tipo ingreso para los servicios que se presten a cambio de una remuneración.

Etiqueta: RULE
Nota: 

**102.** `sat_cartaporte_faq_aereo-0292` · logistics_tax · p. 13

> Cuando se realicen operaciones de comercio exterior y en el atributo “CartaPorte:TranspInternac” se registre el valor “Sí” y dada la naturaleza de la operación no sea requerido el pedimento para realizar la importación o exportación y en su lugar se ocupe otro documento aduanero para la emisión de la factura electrónica de tipo ingreso o traslado con complemento Carta Porte, en el nodo “DocumentacionAduanera” se debe registrar el tipo de documento que ampare la mercancía de acuerdo con el catálogo catCartaPorte:c_DocumentoAduanero.

Etiqueta: RULE
Nota: 

**103.** `sat_cartaporte_faq_aereo-0295` · logistics_tax · p. 13

> Para efectos de acreditar el traslado de bienes y/o mercancías de importación en territorio nacional, tratándose de transporte internacional, ¿es necesario que el transportista emita una factura electrónica (CFDI) con complemento Carta Porte?

Etiqueta: OTHER
Nota: 

**104.** `sat_cartaporte_faq_aereo-0303` · logistics_tax · p. 14

> Por cada factura electrónica de tipo ingreso o traslado que se emita sin complemento Carta Porte, cometes una infracción que tiene como consecuencia una sanción que va de $450.00 a $670.00 por cada comprobante fiscal que se emita y no cuente con el citado complemento.

Etiqueta: RULE
Nota: 

**105.** `sat_cartaporte_faq_aereo-0307` · logistics_tax · p. 14

> El realizar estas conductas tiene como efecto una infracción que se puede sancionar según corresponda conforme a lo siguiente: De $19,700.00 a $112,650.00, en caso de reincidencia de las conductas señaladas en el artículo 83, fracción VII del CFF, las autoridades fiscales pueden, adicionalmente, clausurar preventivamente el establecimiento del contribuyente por un plazo de tres a quince días; para determinar dicho plazo se tomará en consideración lo previsto por el artículo 75 del CFF.

Etiqueta: RULE
Nota: 

**106.** `sat_cartaporte_faq_aereo-0321` · logistics_tax · p. 15

> Sí, se puede emitir la factura electrónica de tipo ingreso o traslado con complemento Carta Porte y registrar un origen, puntos intermedios y el destino final del viaje que se requieran para trasladar los bienes y/o mercancías cuando el servicio de transporte tenga el mismo cliente y se utilice un solo medio de transporte.

Etiqueta: RULE
Nota: 

**107.** `sat_cartaporte_faq_aereo-0323` · logistics_tax · p. 15

> Fundamento: Artículos 29 y 29-A del CFF, reglas 2.7.1.8., 2.7.7.1.1., 2.7.7.1.2., 2.7.7.1.3., 2.7.7.1.4., 2.7.7.2.2., 2.7.7.2.3., 2.7.7.2.4. y 2.7.7.2.5. de la RMF para 2024.

Etiqueta: OTHER
Nota: 

**108.** `sat_cartaporte_faq_aereo-0328` · logistics_tax · p. 16

> ¿Estoy obligado a emitir la factura electrónica con complemento Carta Porte para amparar el traslado de equipos, herramientas, refacciones, piezas de repuesto y demás materiales de trabajo que utilizo para realizar mi actividad?

Etiqueta: OTHER
Nota: 

**109.** `sat_cartaporte_faq_aereo-0329` · logistics_tax · p. 16

> No, cuando traslades instrumentos e insumos que utilices para la prestación de servicios y que son necesarios para el desarrollo de tu actividad, no debes emitir una factura electrónica con complemento Carta Porte.

Etiqueta: EXCEPTION
Nota: 

**110.** `sat_cartaporte_faq_aereo-0332` · logistics_tax · p. 16

> Los transportistas contratados conforme al párrafo anterior que realicen transporte local, no están obligados a emitir una factura electrónica de tipo ingreso o traslado con complemento Carta Porte, tampoco los transportistas que utilicen vehículos que no excedan de los pesos y dimensiones de un camión tipo “C2”, conforme a lo establecido en la NOM-012-SCT-2-2017 o la que la sustituya, siempre que en su trayecto la longitud del tramo federal que se pretende utilizar no exceda de un radio de distancia de 30 kilómetros entre el origen inicial y el destino final, incluyendo los puntos intermedios del traslado.

Etiqueta: EXCEPTION
Nota: 

**111.** `sat_cartaporte_faq_aereo-0335` · logistics_tax · p. 17

> ¿Estoy obligado a emitir la factura electrónica con complemento Carta Porte para amparar el traslado de accesorios tales como racks, charolas, cajas, tambores, tarimas, pallets, contenedores vacíos, entre otros, o para amparar el traslado del medio de transporte vacío (sin carga)?

Etiqueta: OTHER
Nota: 

**112.** `sat_cartaporte_faq_aereo-0337` · logistics_tax · p. 17

> Lo anterior, con excepción de embalajes en los que se hayan trasladado materiales y residuos peligrosos.

Etiqueta: EXCEPTION
Nota: 

**113.** `sat_cartaporte_faq_aereo-0340` · logistics_tax · p. 17

> Contrato los servicios de intermediación o agentes de transporte para trasladar bienes y/o mercancías y la factura electrónica que me expide el intermediario o agente de transporte no contiene el complemento Carta Porte, ¿puedo hacer deducible el servicio contratado?

Etiqueta: OTHER
Nota: 

**114.** `sat_cartaporte_faq_aereo-0345` · logistics_tax · p. 17

> Si traslado mi mercancía en avión desde Europa, en un primer momento llega al aeropuerto de Monterrey y de ahí se traslada en un tráiler a Guadalajara, ¿cómo debo emitir la factura electrónica con complemento Carta Porte?

Etiqueta: OTHER
Nota: 

**115.** `sat_cartaporte_faq_aereo-0348` · logistics_tax · p. 17

> Fundamento: Artículos 29 y 29-A del CFF, reglas 2.7.1.8., 2.7.7.1.1. y 2.7.7.1.2. de la RMF para 2024, reglas 2.4.12. y 3.1.33. de las RGCE para 2024.

Etiqueta: OTHER
Nota: 

**116.** `sat_cartaporte_faq_aereo-0354` · logistics_tax · p. 18

> No están obligados a emitir una factura electrónica de tipo ingreso con complemento Carta Porte quienes realicen traslados locales o aquellos que utilicen vehículos de carga con características que no excedan los pesos y dimensiones de un camión tipo C2, conforme a lo establecido en la NOM-012-SCT-2-2017 o la que la sustituya, siempre que en su trayecto la longitud del tramo federal que se pretenda utilizar no exceda de un radio de distancia de 30 kilómetros entre el origen y el destino final, incluyendo los puntos intermedios del traslado.

Etiqueta: EXCEPTION
Nota: 

**117.** `sat_cartaporte_faq_aereo-0356` · logistics_tax · p. 19

> Voy a presentar el aviso para un pedimento consolidado ¿cómo puedo emitir la factura electrónica con complemento Carta Porte?

Etiqueta: OTHER
Nota: 

**118.** `sat_cartaporte_faq_aereo-0357` · logistics_tax · p. 19

> Si se trata de operaciones de comercio exterior que se encuentren relacionadas con pedimentos consolidados, se debe emitir la factura electrónica de tipo ingreso o de traslado con el complemento Carta Porte en el cual se registre “Sí” en el atributo “TranspInternac y posteriormente se deben registrar los campos “EntradaSalidaMerc”, “PaisOrigenDestino”, “ViaEntradaSalida”, “TipoMateria” y el nodo “RegimenesAduaneros” referente a la fracción arancelaria, es opcional capturarla .

Etiqueta: RULE
Nota: 

**119.** `sat_cartaporte_faq_aereo-0365` · logistics_tax · p. 19

> Para efectos de realizar el desaduanamiento de los bienes y/o mercancías en las aduanas nacionales, se debe considerar que es indispensable transmitir el folio fiscal del CFDI con complemento Carta Porte en DODA, excepto para los transportistas residentes en el extranjero o constituidos de conformidad con las leyes extranjeras y aquellas operaciones donde no exista una presentación física de las mercancías ante el Mecanismo de Selección Automatizado.

Etiqueta: EXCEPTION
Nota: 

**120.** `sat_cartaporte_faq_aereo-0374` · logistics_tax · p. 20

> Los contribuyentes acreditados cumplen con las disposiciones para el control de la salida, entrada y traslado de los bienes y/o mercancías al interior de los Polos de Desarrollo para el Bienestar del Istmo de Tehuantepec, cuando se dé cumplimiento a las disposiciones en materia de emisión de CFDI con complemento Carta Porte, en términos de la Sección

Etiqueta: CONDITION
Nota: La oración queda truncada al final; se clasifica por la condición expresa de cumplimiento.

**121.** `sat_cartaporte_faq_aereo-0376` · logistics_tax · p. 20

> Al momento de emitir la factura electrónica se debe seleccionar el nodo “RegistroISTMO”, el cual delimitará el traslado de los bienes y/o mercancías, si se realiza al interior de los Polos de Desarrollo para el Bienestar.

Etiqueta: PROCESS
Nota: 

**122.** `sat_cartaporte_faq_aereo-0384` · logistics_tax · p. 21

> Posteriormente, el cliente o contratante debe emitir una factura electrónica de tipo traslado al que se le incorpore el complemento Carta Porte, por cada tramo del trayecto que implique un cambio de medio o modo de transporte, en la cual se debe relacionar el folio fiscal de la factura electrónica de tipo ingreso inicial.

Etiqueta: RULE
Nota: 

**123.** `sat_cartaporte_faq_aereo-0388` · logistics_tax · p. 21

> La facilidad prevista en la regla 2.7.7.1.3. de la RMF para 2024 está diseñada para facilitar la expedición de comprobante cuando se realice la asignación específica de una o más unidades por el traslado de sus mercancías, por lo que, en caso de que las cláusulas del servicio no permitan a los clientes emitir el comprobante, no se puede aplicar la facilidad y debe emitirse el CFDI de tipo ingreso con complemento Carta Porte por cada transporte en términos de lo establecido en la regla 2.7.7.1.1. de la RMF para 2024.

Etiqueta: EXCEPTION
Nota: 

**124.** `sat_cartaporte_faq_aereo-0390` · logistics_tax · p. 21

> Dentro de las secciones de domicilio que se registran en el complemento Carta Porte, ¿es obligatorio registrar los datos del Municipio, Colonia y Localidad?

Etiqueta: OTHER
Nota: 

**125.** `sat_cartaporte_faq_aereo-0395` · logistics_tax · p. 22

> Sí, se debe emitir una factura electrónica de tipo ingreso con complemento Carta Porte por el servicio de mudanza para cada cliente, en esta factura electrónica se debe registrar la clave de servicio 78101804 (Servicios de reubicación) y en caso de trasladar “cajas con pertenencias del cliente” se puede registrar la clave 31181701 (Empaques) en dicho complemento.

Etiqueta: RULE
Nota: 

**126.** `sat_cartaporte_faq_aereo-0396` · logistics_tax · p. 22

> Si transportas bienes y/o mercancías en alguna zona local, no estás obligado a emitir una factura electrónica de tipo ingreso con complemento Carta Porte.

Etiqueta: EXCEPTION
Nota: 

**127.** `sat_cartaporte_faq_aereo-0398` · logistics_tax · p. 22

> Fundamento: Artículos 29 y 29-A del CFF; reglas 2.7.1.8. y 2.7.7.1.1. de la RMF para 2024.

Etiqueta: OTHER
Nota: 

**128.** `sat_cartaporte_faq_aereo-0427` · logistics_tax · p. 24

> Sí, estos serán deducibles siempre y cuando cumplan con los demás requisitos establecidos en las disposiciones fiscales que les resulten aplicables.

Etiqueta: CONDITION
Nota: 

**129.** `sat_cartaporte_faq_aereo-0434` · logistics_tax · p. 25

> Si, siempre que se realice un traslado dentro de territorio nacional se debe emitir un CFDI con complemento Carta Porte para amparar la legal estancia y tenencia de las mercancías durante su traslado.

Etiqueta: RULE
Nota: 

**130.** `sat_cartaporte_faq_aereo-0438` · logistics_tax · p. 25

> En el CFDI de tipo ingreso o traslado, según corresponda, al que se le incorpore el complemento Carta Porte, en el nodo “RegimenesAduaneros” se pueden registrar hasta 10 tipos de Regímenes Aduaneros, relacionados a los bienes y/o mercancías que se trasladan por cualquiera de los medios de transporte mencionados en el estándar del complemento.

Etiqueta: RULE
Nota: 

**131.** `sat_cartaporte_faq_aereo-0464` · logistics_tax · p. 28

> Adicionalmente, si trasladas la mercancía de un aeropuerto a otro, dentro del territorio nacional, sin haber presentado las mercancías ante el Mecanismo de Selección Automatizado, no estás obligado a emitir una factura electrónica con complemento Carta Porte (por ejemplo; Origen: China, Destino intermedio: Tijuana, Destino final: Ciudad de México).

Etiqueta: EXCEPTION
Nota: 

**132.** `sat_cartaporte_faq_aereo-0481` · logistics_tax · p. 29

> No es necesario emitir factura electrónica alguna con complemento Carta Porte cuando se realice el suministro de servicios dentro de aeropuertos, tal es el caso del traslado de víveres y productos destinados a la tripulación o pasajeros, los cuales se realizan al interior de la zona federal para las citadas aeronaves.

Etiqueta: EXCEPTION
Nota: 

**133.** `sat_cartaporte_faq_aereo-0493` · logistics_tax · p. 30

> Cuando se trate de mercancías de procedencia internacional cuyo destino final sea otro país y haga una escala en territorio nacional, no será necesario emitir factura electrónica con el complemento Carta Porte.

Etiqueta: EXCEPTION
Nota: 

**134.** `sat_cartaporte_faq_aereo-0495` · logistics_tax · p. 30

> Si se trata de mercancías de importación, en tanto no se deban presentar al Mecanismo de Selección Automatizado, no estás obligado a emitir una factura electrónica con complemento Carta Porte.

Etiqueta: EXCEPTION
Nota: 

**135.** `sat_cartaporte_faq_aereo-0496` · logistics_tax · p. 30

> Fundamento: Artículos 29 y 29-A del CFF, reglas 2.7.1.8., 2.7.7.1.1., 2.7.7.1.5., 2.7.7.2.6. y 2.7.7.2.7. de la RMF para 2024, reglas 2.4.12. y 3.1.33. de las RGCE para 2024.

Etiqueta: OTHER
Nota: 

**136.** `sat_cartaporte_faq_maritimo-0464` · logistics_tax · p. 28

> Solo están exceptuados de emitir el CFDI con complemento Carta Porte los mencionados en la regla 2.7.7.1.5. de la RMF vigente o en los casos en que no exista un traslado o presentación física de los bienes y/o mercancías ante la aduana.

Etiqueta: EXCEPTION
Nota: 

**137.** `sat_cartaporte_faq_maritimo-0465` · logistics_tax · p. 28

> Fundamento: Artículos 29 y 29-A del CFF, reglas 2.7.7.1.1., 2.7.7.1.2. y 2.7.7.1.5 de la RMF para 2024.

Etiqueta: OTHER
Nota: 

**138.** `sat_cartaporte_faq_maritimo-0470` · logistics_tax · p. 28

> Si me dedico al traslado de bienes y/o mercancías por vía marítima, ¿requiero de un permiso emitido por la Unidad de Capitanías de Puerto y Asuntos Marítimos (UNICAPAM) de la Secretaría de Marina para la expedición de la factura electrónica con complemento Carta Porte?

Etiqueta: OTHER
Nota: 

**139.** `sat_cartaporte_faq_maritimo-0475` · logistics_tax · p. 29

> Si eres transportista extranjero, no estás obligado a emitir la factura electrónica con complemento Carta Porte, siempre que no tengas establecimiento permanente en territorio nacional.

Etiqueta: EXCEPTION
Nota: 

**140.** `sat_cartaporte_faq_maritimo-0476` · logistics_tax · p. 29

> Si se trata de transportistas nacionales, cuando realicen traslados internacionales no están obligados a emitir la factura electrónica con complemento Carta Porte, siempre que no realicen navegación de cabotaje ni el desaduanamiento de mercancías en los litorales del territorio nacional.

Etiqueta: EXCEPTION
Nota: 

**141.** `sat_cartaporte_faq_maritimo-0486` · logistics_tax · p. 29

> No existe obligación de emitir una factura electrónica con complemento Carta Porte, siempre que el ingreso sea solo para la descarga de los bienes y/o mercancías.

Etiqueta: EXCEPTION
Nota: 

**142.** `sat_cartaporte_faq_maritimo-0491` · logistics_tax · p. 30

> No, una vez que las mercancías ya se sometieron al Mecanismo de Selección Automatizado e ingresaron en territorio nacional, la movilidad de las mercancías ya no se trata de un traslado internacional, por lo que no es necesario señalar el documento aduanero en la factura electrónica con complemento Carta Porte.

Etiqueta: EXCEPTION
Nota: 

**143.** `sat_cartaporte_faq_maritimo-0500` · logistics_tax · p. 30

> ¿El agente de carga debe emitir alguna factura electrónica con el complemento Carta Porte?

Etiqueta: OTHER
Nota: 

**144.** `sat_cartaporte_faq_maritimo-0507` · logistics_tax · p. 31

> El registro de este dato en la factura electrónica con complemento Carta Porte es opcional, pero para mayor seguridad de tus clientes se sugiere incorporar dicho dato en caso de contar con él.

Etiqueta: RULE
Nota: 

**145.** `sat_cartaporte_faq_maritimo-0519` · logistics_tax · p. 32

> La factura electrónica con complemento Carta Porte requiere la siguiente información del agente naviero: Nombre

Etiqueta: CONDITION
Nota: 

**146.** `sat_cartaporte_faq_maritimo-0535` · logistics_tax · p. 33

> Fundamento: Artículos 29 y 29-A del CFF, Artículos 111 y 124 de la Ley de Navegación y Comercio Marítimos, reglas 2.7.1.8. y 2.7.7.3.3. de la RMF para 2024.

Etiqueta: OTHER
Nota: 

**147.** `sat_cartaporte_faq_maritimo-0550` · logistics_tax · p. 34

> Sí, en caso de que prestes servicios de transporte de residuos o desperdicios desde una plataforma, debes emitir la factura electrónica con complemento Carta Porte por el servicio brindado y utilizar el apartado de descripción del comprobante para detallar el tipo de residuos que transportas.

Etiqueta: RULE
Nota: 

**148.** `sat_cartaporte_faq_maritimo-0559` · logistics_tax · p. 35

> Nota: Cuando el Autotransporte no cuente con remolques, no se debe registrar la sección RemolquesCCP.

Etiqueta: RULE
Nota: 

**149.** `sat_cartaporte_faq_maritimo-0570` · logistics_tax · p. 35

> Adicional, no es necesario relacionar el CFDI con complemento Carta Porte del transporte terrestre.

Etiqueta: EXCEPTION
Nota: 

**150.** `sat_cartaporte_faq_maritimo-0572` · logistics_tax · p. 36

> Soy una empresa que presta el servicio de traslado de bienes y/o mercancías mediante ferri, un cliente solicita transportar sus vehículos de carga con o sin remolques o contenedores ¿cómo debo emitir el CFDI con complemento Carta Porte?

Etiqueta: OTHER
Nota: 

**151.** `sat_cartaporte_faq_maritimo-0574` · logistics_tax · p. 36

> A. Cuando se trasladen autotransportes con o sin remolques:

Etiqueta: CONDITION
Nota: Encabezado de un supuesto; introduce la condición para el procedimiento siguiente.

**152.** `sat_cartaporte_faq_maritimo-0580` · logistics_tax · p. 36

> Nota: Cuando no se cuente con remolques, no se debe registrar la sección RemolquesCCP.

Etiqueta: RULE
Nota: 

**153.** `sat_cartaporte_faq_maritimo-0581` · logistics_tax · p. 36

> B. Cuando se trasladen contenedores, no puedes utilizar las claves CM011 con descripción “Ferri” y CM012 con descripción “Ferri – Turístico y vacíos.

Etiqueta: RULE
Nota: 

**154.** `sat_cartaporte_faq_maritimo-0587` · logistics_tax · p. 37

> o #XXXX-CT-XX NombreEmpresa. o En el campo NumAutorizacionNaviero del complemento Carta Porte, registrar la clave NAVMX-2024.

Etiqueta: PROCESS
Nota: Fragmento de una lista de datos/instrucciones; se clasifica por la acción de registrar la clave.

**155.** `sat_cartaporte_infografia_1-0005` · logistics_tax · p. 2

> El transportista la emite al cliente.

Etiqueta: PROCESS
Nota: 

**156.** `sat_cartaporte_infografia_2-0007` · logistics_tax · p. 2

> Si te dedicas a trasladar bienes o mercancías que circulen por vía terrestre, férrea, aérea o naveguen por vía marítima, así como los que presten el servicio de paquetería y mensajería, de grúas de arrastre y salvamento y depósito de vehículos, así como de traslado de fondos y valores o materiales y residuos peligrosos, entre otros servicios, toma en cuenta que:

Etiqueta: CONDITION
Nota: 

**157.** `sat_cartaporte_infografia_2-0010` · logistics_tax · p. 2

> Consulta el instructivo de llenado del complemento Carta Porte para que emitas la factura de forma correcta y fácil.

Etiqueta: PROCESS
Nota: 

**158.** `sat_cartaporte_infografia_3-0005` · logistics_tax · p. 2

> La factura de tipo traslado solo podrá ser generada cuando el traslado de los bienes o mercancías lo realicen con sus propios medios, las siguientes personas:

Etiqueta: CONDITION
Nota: 

**159.** `sat_cartaporte_infografia_3-0011` · logistics_tax · p. 2

> Si tu mercancía viene del extranjero, demuestra su legal estancia en el país al portar la factura de traslado con complemento Carta Porte en la que se registre el número del pedimento de importación y la documentación aduanera correspondiente.

Etiqueta: RULE
Nota: 

**160.** `sat_cartaporte_infografia_3-0013` · logistics_tax · p. 2

> Se deberá registrar la clave de producto y servicio que se indique en el instructivo de llenado del complemento Carta Porte.

Etiqueta: RULE
Nota: 

**161.** `sat_cartaporte_infografia_4-0004` · logistics_tax · p. 1

> Emite factura con el complemento Carta Porte gob.mx/sat Solo deberá registrarse la clave de producto que, para este caso, se deﬁne en el instructivo de llenado del complemento Carta Porte.

Etiqueta: RULE
Nota: Texto mezclado con encabezado de infografía; la cláusula normativa principal es la obligación de registrar la clave.

**162.** `sat_cartaporte_infografia_4-0005` · logistics_tax · p. 2

> No resulta aplicable lo anterior a:

Etiqueta: EXCEPTION
Nota: 

**163.** `sat_cartaporte_infografia_4-0006` · logistics_tax · p. 2

> Quienes realicen el traslado de mercancías destinadas a operaciones de comercio exterior.

Etiqueta: EXCEPTION
Nota: 

**164.** `sat_cartaporte_infografia_4-0007` · logistics_tax · p. 2

> Contribuyentes que transporten medicamentos en territorio nacional.

Etiqueta: EXCEPTION
Nota: 

**165.** `sat_cartaporte_infografia_4-0009` · logistics_tax · p. 2

> Los transportistas que presten servicios de traslado de bienes o mercancías, siempre que no excedan los pesos y dimensiones de un camión tipo C2 y no transiten por tramos de jurisdicción federal, siempre que no exceda de un radio de distancia de 30 kilómetros, los cuales se computarán entre el origen y el destino ﬁnal, incluyendo los puntos intermedios, pueden emitir una factura de ingreso sin complemento Carta Porte.

Etiqueta: RULE
Nota: 

**166.** `sat_cartaporte_infografia_5-0000` · logistics_tax · p. 1

> Modiﬁcaciones a las reglas de la Resolución Miscelánea Fiscal En todos los casos, los transportistas podrán respaldar el traslado con la representación impresa en papel o en archivo digital de la factura con el complemento Carta Porte.

Etiqueta: RULE
Nota: 

**167.** `sat_cartaporte_infografia_5-0005` · logistics_tax · p. 1

> Emite factura con el complemento Carta Porte gob.mx/sat Ampara el traslado de los paquetes que transportas, si cuentas con un permiso otorgado por la Secretaría de Infraestructura, Comunicaciones y Transportes para prestar servicios de mensajería y paquetería:

Etiqueta: CONDITION
Nota: 

**168.** `sat_cartaporte_infografia_5-0007` · logistics_tax · p. 2

> Emite una factura de ingreso sin complemento Carta Porte por cada servicio que realices y registra tantas secciones concepto que sean necesarias para relacionar los números de guía de los paquetes que se trasladan.

Etiqueta: PROCESS
Nota: 

**169.** `sat_cartaporte_infografia_6-0006` · logistics_tax · p. 2

> Emitir una factura de ingreso sin complemento Carta Porte que ampare la totalidad del servicio por cada cliente, en el que se registren las siguientes claves de servicio de acuerdo con lo deﬁnido en el “Instructivo de llenado del CFDI al que se le incorpora el complemento Carta Porte”.

Etiqueta: PROCESS
Nota: 

**170.** `sat_cartaporte_infografia_6-0008` · logistics_tax · p. 2

> 92121800 “Servicios de carros blindados y transporte de valores”.

Etiqueta: OTHER
Nota: 

**171.** `sat_cartaporte_infografia_6-0009` · logistics_tax · p. 2

> 92121801 “Servicio de carros blindados”.

Etiqueta: OTHER
Nota: 

**172.** `sat_cartaporte_infografia_7-0005` · logistics_tax · p. 2

> Para efectuar el traslado, realiza lo siguiente:

Etiqueta: PROCESS
Nota: 

**173.** `sat_cartaporte_infografia_7-0006` · logistics_tax · p. 2

> Emite una factura de traslado sin complemento Carta Porte, la cual debe estar relacionada con la factura de ingreso emitida inicialmente por la prestación del servicio y durante el traslado se debe portar la representación impresa, ya sea en papel o en formato digital.

Etiqueta: PROCESS
Nota: 

**174.** `sat_cartaporte_infografia_7-0007` · logistics_tax · p. 2

> Emite una factura de ingreso sin complemento Carta Porte en la cual se registre las siguientes claves de servicio 78101800 “Transporte de carga por carretera”. y 78101803 “Servicio de transporte de vehículos”.

Etiqueta: PROCESS
Nota: 

**175.** `sat_cartaporte_infografia_8-0004` · logistics_tax · p. 1

> Emite factura con el complemento Carta Porte gob.mx/sat Deben generar una factura de tipo traslado con complemento Carta Porte, a la que también se debe agregar el complemento de hidrocarburos y petrolíferos, quienes:

Etiqueta: RULE
Nota: 

**176.** `sat_cartaporte_infografia_9-0000` · logistics_tax · p. 1

> Cuando se trate del último tramo a recorrer y este no implique pasar por Modiﬁcaciones a las reglas de la Resolución un tramo federal para el traslado de Miscelánea Fiscal las mercancías, emite una factura de traslado sin complemento Carta Porte en la que se registre lo Complemento siguiente:

Etiqueta: RULE
Nota: Texto con errores de extracción/OCR; la instrucción principal es emitir la factura bajo esa condición.

**177.** `sat_cartaporte_infografia_9-0008` · logistics_tax · p. 1

> Emite factura con el complemento Carta Porte gob.mx/sat Si brindas servicios de transporte de carga consolidada, para realizar el traslado de los bienes y mercancías, realiza lo siguiente:

Etiqueta: PROCESS
Nota: 

**178.** `sat_cartaporte_infografia_9-0009` · logistics_tax · p. 2

> Emite una factura de traslado con complemento Carta Porte por cada tramo que implique un cambio de medio o modo de transporte, en la cual se registre:

Etiqueta: PROCESS
Nota: 

**179.** `sat_cartaporte_infografia_9-0011` · logistics_tax · p. 2

> Emite una factura de ingreso sin complemento Carta Porte siempre y cuando las cargas se identiﬁquen mediante una clave o un número de identiﬁcación único y sean registradas todas las amparadas en dicha factura.

Etiqueta: CONDITION
Nota: 

**180.** `sat_cartaporte_infografia_9-0014` · logistics_tax · p. 2

> Para la primera milla, cuando se tenga la plena seguridad de que la ruta a seguir no implica pasar por un tramo federal, emite una factura de traslado sin complemento Carta Porte, en la cual se registre la clave de producto que se indique en el instructivo de llenado del complemento Carta Porte, así como los números de identiﬁcación asignados a cada una de las cargas amparadas en dicha factura.

Etiqueta: RULE
Nota: 
