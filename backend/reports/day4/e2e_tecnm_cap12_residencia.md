# Día 4: prueba de punta a punta con `tecnm_cap12_residencia`

- Job: `done` (etapa `saving`, 100 %)
- Oraciones: 86; fragmentos: 18; omitidos por el filtro: 0.0 %; enviados a Gemini: 18; sin respuesta: 0.
- Llamadas al modelo: 8 solicitudes, 0 llamadas reales, 8 desde la caché, 0 respuestas inválidas.
- Elementos propuestos: 95; descartados por cita inexistente: 0; nodos nuevos: 56; fusionados: 39.
- Relaciones propuestas por el modelo: 45; creadas: 24; descartadas por cita inexistente: 7 (15.6 %)
- Otras descartadas: tipo no permitido 5, elemento desconocido 0, a sí mismo 1; segunda pasada: 60 pares, 2 relacionados según el modelo.

## Nodos del documento por tipo

| Tipo | Nodos |
|---|---|
| CONDITION | 7 |
| ENTITY | 11 |
| PROCESS | 15 |
| RULE | 23 |

## Relaciones del documento por tipo

| Tipo | Relaciones |
|---|---|
| INVOLVES | 22 |
| PART_OF | 1 |
| REQUIRES | 2 |

## 10 relaciones de ejemplo

- **Plazo de entrega del reporte de residencia** (RULE) —INVOLVES→ **Estudiante** (ENTITY), chunk, confianza 1.00. La regla de entrega de reporte involucra al residente. Evidencia: p. 10: «El residente dispone de quince días naturales»
- **Promoción de registro de propiedad intelectual** (RULE) —INVOLVES→ **Asesores interno y externo** (ENTITY), chunk, confianza 1.00. La regla involucra al asesor interno. Evidencia: p. 8: «El asesor interno debe promover»; p. 8: «promover entre los residentes»
- **Entrega de informe semestral** (RULE) —INVOLVES→ **Asesores interno y externo** (ENTITY), chunk, confianza 1.00. La regla de entrega de informe involucra al asesor interno. Evidencia: p. 8: «El asesor interno debe entregar un informe»
- **Asignación de calificación de residencia profesional** (PROCESS) —INVOLVES→ **Asesores interno y externo** (ENTITY), chunk, confianza 1.00. El proceso de asignación de calificación involucra a los asesores. Evidencia: p. 11: «la realiza el asesor interno y externo»
- **Asignación de calificación de residencia profesional** (PROCESS) —INVOLVES→ **Asesor externo** (ENTITY), chunk, confianza 1.00. El proceso de asignación involucra al asesor externo. Evidencia: p. 11: «la asignación de la calificación alcanzada, la realiza el asesor interno y externo»
- **Emisión de relación de proyectos internos y externos** (PROCESS) —INVOLVES→ **Estudiante** (ENTITY), chunk, confianza 1.00. El proceso involucra al estudiante. Evidencia: p. 10: «el estudiante debe entrevistarse»
- **Entrega de reporte en formato digital** (PROCESS) —INVOLVES→ **Subdirección Académica** (ENTITY), chunk, confianza 1.00. El proceso de entrega involucra al Departamento Académico. Evidencia: p. 11: «Entrega del reporte de Residencia Profesional en formato digital al Departamento Académico.»
- **Análisis de situaciones no previstas** (RULE) —INVOLVES→ **Director General del TecNM** (ENTITY), chunk, confianza 1.00. La regla involucra al Director del Instituto. Evidencia: p. 12: «presentadas como recomendaciones al (a la) Director(a) del Instituto para su dictamen.»
- **Análisis de situaciones no previstas** (RULE) —INVOLVES→ **Comité Académico del Instituto** (ENTITY), chunk, confianza 1.00. La regla involucra al Comité Académico del Instituto. Evidencia: p. 12: «serán analizadas por el Comité Académico del Instituto»
- **Entrega de informe semestral** (RULE) —INVOLVES→ **Jefe de Departamento Académico** (ENTITY), chunk, confianza 1.00. La regla de entrega de informe involucra al Jefe de Departamento. Evidencia: p. 8: «entregar un informe semestral al (a la) Jefe(a) de Departamento Académico»

Grafo completo en la base: nodos {'CONDITION': 7, 'ENTITY': 11, 'PROCESS': 15, 'RULE': 23}; relaciones {'INVOLVES': 22, 'PART_OF': 1, 'REQUIRES': 2}.
