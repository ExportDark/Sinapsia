# Día 4: prueba de punta a punta con `tecnm_cap12_residencia`

- Job: `done` (etapa `saving`, 100 %)
- Oraciones: 86; fragmentos: 18; omitidos por el filtro: 0.0 %; enviados a Gemini: 18; sin respuesta: 0.
- Llamadas al modelo: 8 solicitudes, 13 llamadas reales, 0 desde la caché, 0 respuestas inválidas.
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
| CONSTRAINS | 2 |
| INVOLVES | 43 |
| PART_OF | 3 |

## 10 relaciones de ejemplo

- **Residencia profesional en el extranjero** (RULE) —INVOLVES→ **Estudiante** (ENTITY), chunk, confianza 0.85. El estudiante realiza la residencia en el extranjero. Evidencia: p. 10: «Cuando el estudiante realice la Residencia Profesional en el extranjero»; p. 10: «Cuando el estudiante realice la Residencia Profesional»
- **Identificación de necesidades en empresas para proyectos** (PROCESS) —PART_OF→ **Promoción de proyectos de Residencia Profesional** (PROCESS), cross_chunk, confianza 0.85. La identificación de necesidades en empresas forma parte de la promoción de proyectos de Residencia Profesional. Evidencia: p. 2: «identifican necesidades en las empresas, organismos o dependencias para generar proyectos pertinentes a la Residencia Profesional.»; p. 5: «Es responsable de promover los proyectos de Residencia Profesional, a través de los Departamentos Académicos»
- **Asignación de calificación de Residencia Profesional** (PROCESS) —PART_OF→ **Revisión y evaluación de reporte** (PROCESS), cross_chunk, confianza 0.85. Asignar la calificación es una subactividad dentro del proceso de revisión y evaluación del reporte. Evidencia: p. 11: «la asignación de la calificación alcanzada, la realiza el asesor interno y externo con base al Anexo XXX.»; p. 8: «Los asesores interno y externo revisan el reporte de residencia profesional y lo evalúan de acuerdo con el formato de evaluación (ver Anexo XXX).»
- **Designación y evaluación del asesor externo** (PROCESS) —PART_OF→ **Revisión y evaluación de reporte** (PROCESS), cross_chunk, confianza 0.85. La designación y evaluación del asesor externo forma parte del proceso general de revisión y evaluación del reporte. Evidencia: p. 7: «La empresa, organismo o dependencia designa al asesor externo, quien participará en la evaluación de la Residencia Profesional»; p. 8: «Los asesores interno y externo revisan el reporte de residencia profesional y lo evalúan de acuerdo con el formato de evaluación (ver Anexo XXX).»
- **Competencias profesionales del asesor interno** (RULE) —CONSTRAINS→ **Asesor interno** (ENTITY), cross_chunk, confianza 0.85. La regla establece que el asesor interno debe tener las competencias profesionales acordes al proyecto asignado. Evidencia: p. 4: «Asigna al asesor interno con base en la lista de proyectos internos y externos propuestos por la Academia»; p. 7: «El asesor interno debe tener las competencias profesionales acordes al proyecto que se le asigne.»
- **Competencias profesionales del asesor interno** (RULE) —CONSTRAINS→ **Asignación del asesor interno** (PROCESS), cross_chunk, confianza 0.85. La regla sobre las competencias profesionales limita o condiciona el perfil requerido para la asignación del asesor interno. Evidencia: p. 4: «Asigna al asesor interno con base en la lista de proyectos internos y externos propuestos por la Academia»; p. 7: «El asesor interno debe tener las competencias profesionales acordes al proyecto que se le asigne.»
- **Revisión y evaluación de reporte** (PROCESS) —INVOLVES→ **Asesor externo** (ENTITY), chunk, confianza 0.70. El asesor externo revisa y evalúa. Evidencia: p. 8: «Los asesores interno y externo revisan el reporte»
- **Asesoría y supervisión a residentes** (PROCESS) —INVOLVES→ **Asesor externo** (ENTITY), chunk, confianza 0.70. El asesor externo ejecuta la asesoría. Evidencia: p. 7: «Los asesores interno y externo, asesoran y supervisan»
- **Análisis de situaciones no previstas** (RULE) —INVOLVES→ **Comité de ética** (ENTITY), chunk, confianza 0.70. El Comité Académico del Instituto analiza las situaciones no previstas. Evidencia: p. 12: «serán analizadas por el Comité Académico del Instituto»
- **Solicitud de cancelación y reasignación de proyecto** (PROCESS) —INVOLVES→ **División de Estudios Profesionales** (ENTITY), chunk, confianza 0.70. La solicitud se hace a la División de Estudios Profesionales. Evidencia: p. 10: «a la División de Estudios Profesionales o su equivalente en los Institutos Tecnológicos Descentralizados»

Grafo completo en la base: nodos {'CONDITION': 29, 'ENTITY': 48, 'EXCEPTION': 3, 'PROCESS': 68, 'RULE': 34}; relaciones {'CONSTRAINS': 6, 'INVOLVES': 84, 'PART_OF': 19, 'PRECEDES': 8, 'TRIGGERS': 5}.
