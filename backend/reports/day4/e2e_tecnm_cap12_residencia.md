# Día 4: prueba de punta a punta con `tecnm_cap12_residencia`

- Job: `done` (etapa `saving`, 100 %)
- Oraciones: 86; fragmentos: 18; omitidos por el filtro: 0.0 %; enviados a Gemini: 18; sin respuesta: 0.
- Llamadas al modelo: 8 solicitudes, 4 llamadas reales, 4 desde la caché, 0 respuestas inválidas.
- Elementos propuestos: 95; descartados por cita inexistente: 0; nodos nuevos: 65; fusionados: 30.
- Relaciones propuestas por el modelo: 56; creadas: 27; descartadas por cita inexistente: 7 (12.5 %)
- Otras descartadas: tipo no permitido 5, elemento desconocido 0, a sí mismo 0; segunda pasada: 60 pares, 13 relacionados según el modelo.

## Nodos del documento por tipo

| Tipo | Nodos |
|---|---|
| CONDITION | 7 |
| ENTITY | 14 |
| PROCESS | 20 |
| RULE | 26 |

## Relaciones del documento por tipo

| Tipo | Relaciones |
|---|---|
| CONSTRAINS | 4 |
| INVOLVES | 27 |
| PART_OF | 2 |
| PRECEDES | 3 |
| REQUIRES | 3 |

## 10 relaciones de ejemplo

- **Promoción de registro de propiedad intelectual** (RULE) —INVOLVES→ **Asesores interno y externo** (ENTITY), chunk, confianza 1.00. La regla involucra al asesor interno. Evidencia: p. 8: «El asesor interno debe promover»
- **Entrevista con asesores** (PROCESS) —INVOLVES→ **Estudiante** (ENTITY), chunk, confianza 1.00. El proceso involucra al estudiante. Evidencia: p. 10: «el estudiante debe entrevistarse»
- **Asignación de calificación de residencia profesional** (PROCESS) —INVOLVES→ **Asesores interno y externo** (ENTITY), chunk, confianza 1.00. El proceso de asignación de calificación involucra a los asesores. Evidencia: p. 11: «la realiza el asesor interno y externo»; p. 11: «la asignación de la calificación alcanzada, la realiza el asesor interno y externo»
- **Análisis de situaciones no previstas** (RULE) —INVOLVES→ **Director del Instituto** (ENTITY), chunk, confianza 1.00. La regla involucra al Director del Instituto. Evidencia: p. 12: «presentadas como recomendaciones al (a la) Director(a) del Instituto para su dictamen.»
- **Propuesta de contenido de propiedad intelectual** (PROCESS) —INVOLVES→ **Jefe del Departamento Académico** (ENTITY), chunk, confianza 1.00. El proceso involucra al Jefe de Departamento Académico. Evidencia: p. 8: «propone al (a la) Jefe(a) de Departamento Académico»
- **Plazo de entrega del reporte de residencia** (RULE) —INVOLVES→ **Residentes** (ENTITY), chunk, confianza 1.00. La regla de entrega de reporte involucra al residente. Evidencia: p. 10: «El residente dispone de quince días naturales»
- **Asesoría y supervisión de residentes** (PROCESS) —INVOLVES→ **Residentes** (ENTITY), chunk, confianza 1.00. El proceso de asesoría involucra a los residentes. Evidencia: p. 7: «asesoran y supervisan a los residentes»
- **Promoción de registro de propiedad intelectual** (RULE) —INVOLVES→ **Residentes** (ENTITY), chunk, confianza 1.00. La regla involucra a los residentes. Evidencia: p. 8: «promover entre los residentes»
- **Comunicación en cuatro momentos** (RULE) —INVOLVES→ **Asesores interno y externo** (ENTITY), chunk, confianza 1.00. La regla de comunicación involucra a los asesores. Evidencia: p. 7: «Los asesores interno y externo deben comunicarse»
- **Asentar calificación final** (RULE) —INVOLVES→ **Asesores interno y externo** (ENTITY), chunk, confianza 1.00. La regla obliga al asesor interno. Evidencia: p. 11: «El asesor interno debe asentar la calificación final»

Grafo completo en la base: nodos {'CONDITION': 24, 'ENTITY': 46, 'EXCEPTION': 3, 'PROCESS': 64, 'RULE': 37}; relaciones {'CONSTRAINS': 8, 'INVOLVES': 68, 'PART_OF': 18, 'PRECEDES': 11, 'REQUIRES': 3, 'TRIGGERS': 5}.
