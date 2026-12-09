# Día 4: prueba de punta a punta con `tecnm_cap12_residencia`

- Job: `done` (etapa `saving`, 100 %)
- Oraciones: 86; fragmentos: 18; omitidos por el filtro: 0.0 %; enviados a Gemini: 18; sin respuesta: 0.
- Llamadas al modelo: 18 solicitudes, 7 llamadas reales, 11 desde la caché, 0 respuestas inválidas.
- Elementos propuestos: 131; descartados por cita inexistente: 3; nodos nuevos: 73; fusionados: 55.
- Relaciones propuestas por el modelo: 73; creadas: 43; descartadas por cita inexistente: 8 (11.0 %)
- Otras descartadas: tipo no permitido 6, elemento desconocido 5, a sí mismo 0; segunda pasada: 60 pares, 6 relacionados según el modelo.

## Nodos del documento por tipo

| Tipo | Nodos |
|---|---|
| CONDITION | 12 |
| ENTITY | 16 |
| PROCESS | 23 |
| RULE | 23 |

## Relaciones del documento por tipo

| Tipo | Relaciones |
|---|---|
| CONSTRAINS | 4 |
| INVOLVES | 43 |
| PART_OF | 3 |
| PRECEDES | 2 |
| REQUIRES | 5 |
| TRIGGERS | 1 |

## 10 relaciones de ejemplo

- **Designación y evaluación del asesor externo** (PROCESS) —PART_OF→ **Revisión y evaluación de reporte** (PROCESS), cross_chunk, confianza 0.85. La designación y evaluación del asesor externo forma parte del proceso general de revisión y evaluación del reporte. Evidencia: p. 7: «La empresa, organismo o dependencia designa al asesor externo, quien participará en la evaluación de la Residencia Profesional»; p. 8: «Los asesores interno y externo revisan el reporte de residencia profesional y lo evalúan de acuerdo con el formato de evaluación (ver Anexo XXX).»
- **Asignación de calificación de Residencia Profesional** (PROCESS) —PART_OF→ **Revisión y evaluación de reporte** (PROCESS), cross_chunk, confianza 0.85. Asignar la calificación es una subactividad dentro del proceso de revisión y evaluación del reporte. Evidencia: p. 11: «la asignación de la calificación alcanzada, la realiza el asesor interno y externo con base al Anexo XXX.»; p. 8: «Los asesores interno y externo revisan el reporte de residencia profesional y lo evalúan de acuerdo con el formato de evaluación (ver Anexo XXX).»
- **Propuesta de proyecto por estudiante trabajador** (RULE) —CONSTRAINS→ **Condiciones de tiempo y asesoría para periodos intermedios** (CONDITION), chunk, confianza 0.85. La regla de propuesta de proyecto por parte del estudiante trabajador está condicionada por los factores de tiempo y disponibilidad de asesor. Evidencia: p. 6: «quedando sujeto a que se tenga el tiempo suficiente para no afectar su desempeño y se cuente con asesor interno disponible que tenga las competencias profesionales acordes al proyecto»; p. 6: «En el caso de que el estudiante sea trabajador de alguna empresa, organismo o dependencia puede proponer su propio proyecto de Residencia Profesional»
- **Circunstancias especiales para cancelación de proyecto** (CONDITION) —TRIGGERS→ **Solicitud de cancelación y reasignación de proyecto** (PROCESS), chunk, confianza 0.85. Las circunstancias especiales y causas justificadas activan o desencadenan la solicitud de cancelación y reasignación de proyecto. Evidencia: p. 10: «Por circunstancias especiales, no imputables al residente, tales como:»; p. 10: «huelgas, bancarrota, cierre de empresa, organismo o dependencia, cambio de políticas empresariales o cualquier otra causa plenamente justificada, puede solicitar la cancelación y reasignación de otro proyecto de Residencia Profesional a la División de Estudios Profesionales o su equivalente en los Institutos Tecnológicos Descentralizados.»
- **Entrega de reporte en formato digital** (PROCESS) —PRECEDES→ **Asignación de calificación de Residencia Profesional** (PROCESS), chunk, confianza 0.85. La entrega del reporte en formato digital debe realizarse previamente a que se lleve a cabo la asignación de la calificación de la Residencia Profesional. Evidencia: p. 11: «Una vez concluido el reporte de Residencia Profesional, la asignación de la calificación alcanzada, la realiza el asesor interno y externo»; p. 11: «Entrega del reporte de Residencia Profesional en formato digital al Departamento Académico.»
- **Asignación de calificación de Residencia Profesional** (PROCESS) —REQUIRES→ **Requisitos para la acreditación** (CONDITION), chunk, confianza 0.85. El requisito de acreditación comprende la asignación de calificación por parte de los asesores. Evidencia: p. 11: «Es requisito para la acreditación de la Residencia Profesional se cumplan con los dos puntos:»; p. 11: «Una vez concluido el reporte de Residencia Profesional, la asignación de la calificación alcanzada, la realiza el asesor interno y externo con base al Anexo XXX.»
- **Elaboración y administración de expedientes de proyectos** (PROCESS) —REQUIRES→ **Requisitos para aspirantes a Residencia Profesional** (CONDITION), chunk, confianza 0.85. El proceso de elaboración del expediente requiere que se verifique el cumplimiento previo de los requisitos por parte del candidato. Evidencia: p. 5: «Debe verificar que el candidato para realizar la Residencia Profesional cumpla con los siguientes requisitos:»; p. 5: «Es responsable de elaborar el expediente por cada proyecto propuesto por la Academia y avalado por el (la) Jefe(a) de Departamento Académico»
- **Residencia profesional en el extranjero** (RULE) —INVOLVES→ **Estudiante** (ENTITY), chunk, confianza 0.85. El estudiante realiza la residencia en el extranjero. Evidencia: p. 10: «Cuando el estudiante realice la Residencia Profesional en el extranjero»; p. 10: «Cuando el estudiante realice la Residencia Profesional»
- **Asentamiento de la calificación final** (RULE) —REQUIRES→ **Requisitos para la acreditación** (CONDITION), chunk, confianza 0.85. El cumplimiento de los puntos requeridos para la acreditación contempla el asentamiento de la calificación final. Evidencia: p. 11: «Es requisito para la acreditación de la Residencia Profesional se cumplan con los dos puntos:»; p. 11: «El asesor interno debe asentar la calificación final, con base en lo establecido en el numeral 12.4.7.4.»
- **Aval y autorización de propuesta de proyecto del estudiante** (RULE) —CONSTRAINS→ **Condiciones de tiempo y asesoría para periodos intermedios** (CONDITION), chunk, confianza 0.85. Las condiciones de tiempo y asesoría limitan o condicionan la viabilidad de la propuesta y asignación de proyectos presentados por los estudiantes. Evidencia: p. 6: «quedando sujeto a que se tenga el tiempo suficiente para no afectar su desempeño y se cuente con asesor interno disponible que tenga las competencias profesionales acordes al proyecto»; p. 6: «Si existe una propuesta de un proyecto por parte del estudiante al (a la) coordinador(a) de carrera, debe ser avalado por la Academia y autorizado por el (la) Jefe(a) del Departamento Académico.»

Grafo completo en la base: nodos {'CONDITION': 29, 'ENTITY': 48, 'EXCEPTION': 3, 'PROCESS': 68, 'RULE': 34}; relaciones {'CONSTRAINS': 8, 'INVOLVES': 84, 'PART_OF': 19, 'PRECEDES': 10, 'REQUIRES': 5, 'TRIGGERS': 6}.
