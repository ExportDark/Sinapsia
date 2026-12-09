# Reporte del dataset (paso B, maestro: Claude)

## Validación de la guía (Claude vs. Flash, criterio ≥ 90 %)

| conjunto | oraciones | acuerdos | acuerdo Claude vs. Flash | kappa |
|---|---|---|---|---|
| 50 nuevas | 50 | 47 | 94.0 % | 0.903 |
| 20 de excepción | 20 | 20 | 100.0 % | 1.000 |
| las 70 | 70 | 67 | 95.7 % | 0.939 |

## Claude vs. Flash en las 350 oraciones que Flash etiquetó antes del cambio de plan

Acuerdo: 298/344 = 86.6 % (filas = Flash, columnas = Claude; solo se reporta, no se usa para entrenar).

| Flash \ Claude | RULE | CONDITION | PROCESS | EXCEPTION | OTHER |
|---|---|---|---|---|---|
| RULE | 97 | 5 | 7 | 0 | 4 |
| CONDITION | 4 | 19 | 0 | 0 | 13 |
| PROCESS | 3 | 0 | 101 | 0 | 1 |
| EXCEPTION | 0 | 0 | 0 | 6 | 0 |
| OTHER | 1 | 0 | 8 | 0 | 75 |

## Duplicados quitados antes de muestrear

- Textos repetidos: 684; copias quitadas: 1247; de train por estar en la prueba: 8

| documento conservado | documento de la copia quitada | copias |
|---|---|---|
| sat_cartaporte_faq_aereo | sat_cartaporte_faq_maritimo | 309 |
| inegi_mp_2011 | inegi_mp_2011 | 212 |
| se_tramites_pago | se_tramites_pago | 183 |
| se_ingreso_personal | se_ingreso_personal | 121 |
| inegi_mp_2014 | inegi_mp_2014 | 111 |
| se_ingreso_personal | se_tramites_pago | 72 |
| nom035_stps_2018 | nom035_stps_2018 | 53 |
| fonacot_recursos_materiales | fonacot_recursos_materiales | 35 |
| sat_cartaporte_faq_aereo | sat_cartaporte_faq_aereo | 32 |
| inegi_mp_2011 | inegi_mp_2014 | 31 |
| ley_lfpc | ley_lfpc | 28 |
| nom004_ssa3_2012 | nom004_ssa3_2012 | 11 |

## Basura (garbled, excluida de train y prueba) por documento

| documento | garbled |
|---|---|
| fonacot_recursos_materiales | 2 |
| inegi_mp_2011 | 6 |
| ley_lfpc | 1 |
| nom030_stps_2009 | 4 |
| nom035_stps_2018 | 20 |
| nom251_ssa1_2009 | 5 |
| profeco_acuerdo_nacional_consumidores | 8 |
| profeco_contrato_empeno | 6 |
| sat_cartaporte_faq_aereo | 12 |
| sat_cartaporte_faq_maritimo | 3 |
| sat_cartaporte_infografia_1 | 5 |
| sat_cartaporte_infografia_2 | 2 |
| sat_cartaporte_infografia_3 | 1 |
| sat_cartaporte_infografia_4 | 1 |
| sat_cartaporte_infografia_5 | 1 |
| sat_cartaporte_infografia_6 | 1 |
| sat_cartaporte_infografia_7 | 1 |
| sat_cartaporte_infografia_8 | 1 |
| sat_cartaporte_infografia_9 | 1 |
| se_ingreso_personal | 36 |
| se_tramites_pago | 58 |
| tecnm_cap05_evaluacion | 6 |
| unam_reglamento_examenes | 2 |

## Train: oraciones por clase y origen

| clase | claude (real) | claude_mined (real) | synthetic | total | % real |
|---|---|---|---|---|---|
| RULE | 1205 | 48 | 145 | 1398 | 90 % |
| CONDITION | 263 | 49 | 371 | 683 | 46 % |
| PROCESS | 567 | 37 | 137 | 741 | 82 % |
| EXCEPTION | 72 | 8 | 552 | 632 | 13 % |
| OTHER | 1135 | 9 | 118 | 1262 | 91 % |

Reales por clase tras minar (claude + claude_mined): {'RULE': 1253, 'CONDITION': 312, 'PROCESS': 604, 'EXCEPTION': 80, 'OTHER': 1144}


## Auditorías (`audit_day3.jsonl`, `audit_day7.jsonl`, `audit_day8.jsonl`, `audit_day8c.jsonl` y `audit_day8d.jsonl`, aplicadas al construir)

| de | a | oraciones |
|---|---|---|
| CONDITION | EXCEPTION | 1 |
| CONDITION | OTHER | 4 |
| CONDITION | PROCESS | 3 |
| CONDITION | RULE | 29 |
| OTHER | CONDITION | 11 |
| OTHER | EXCEPTION | 1 |
| OTHER | PROCESS | 14 |
| OTHER | RULE | 3 |
| PROCESS | CONDITION | 1 |
| PROCESS | OTHER | 3 |
| PROCESS | RULE | 11 |
| RULE | CONDITION | 23 |
| RULE | EXCEPTION | 8 |
| RULE | OTHER | 44 |
| RULE | PROCESS | 20 |

Total: 176 etiquetas cambiadas; los JSONL de Claude no se reescriben.

Cambio neto por clase: {'RULE': -52, 'CONDITION': -2, 'PROCESS': 22, 'EXCEPTION': 10, 'OTHER': 22}

Minadas: 178 candidatas con marcadores; etiquetadas por Claude: {'CONDITION': 39, 'garbled': 27, 'PROCESS': 38, 'RULE': 55, 'OTHER': 11, 'EXCEPTION': 8}.

## Validación cruzada

Los pliegues (`fold`) los asigna `scripts/make_folds.py` después de los embeddings; ver `reports/folds_report.md`.


Por dominio (reales):

| dominio | claude | claude_mined |
|---|---|---|
| academic | 672 | 2 |
| administrative | 724 | 67 |
| commerce | 276 | 7 |
| legal | 799 | 37 |
| standards | 771 | 38 |

Por clase y dominio (reales):

| clase | academic | administrative | commerce | legal | standards |
|---|---|---|---|---|---|
| RULE | 244 | 46 | 137 | 412 | 414 |
| CONDITION | 79 | 77 | 18 | 68 | 70 |
| PROCESS | 137 | 406 | 16 | 21 | 24 |
| EXCEPTION | 12 | 5 | 3 | 51 | 9 |
| OTHER | 202 | 257 | 109 | 284 | 292 |

## Sintéticos: filtro de consistencia (lo aplica Claude)

- Descartados antes de etiquetar (longitud, tema prohibido, duplicado): {'banned_topic': 64, 'duplicate': 6}
- Candidatas etiquetadas por Claude: 1445 de 1445; conservadas: 1323

| clase pedida | candidatas | conservadas | descartadas | motivos |
|---|---|---|---|---|
| RULE | 147 | 145 | 2 | {'etiquetada_CONDITION': 2} |
| CONDITION | 465 | 371 | 94 | {'etiquetada_RULE': 94} |
| PROCESS | 137 | 137 | 0 | {} |
| EXCEPTION | 553 | 552 | 1 | {'garbled': 1} |
| OTHER | 143 | 118 | 25 | {'garbled': 23, 'etiquetada_PROCESS': 2} |

## Prueba (etiquetas de Claude; la revisión humana a ciegas las contrastará)

| split | RULE | CONDITION | PROCESS | EXCEPTION | OTHER | total |
|---|---|---|---|---|---|---|
| test_in | 29 | 6 | 25 | 0 | 20 | 80 |
| test_out | 27 | 7 | 11 | 23 | 32 | 100 |

`test_out` sale de 449 oraciones sin ruido ni basura del documento SAT, estratificadas con las etiquetas de Claude (hasta 20 por clase; CONDITION y PROCESS tienen pocas, así que el resto se completa al azar hasta 100). `test_in` son todas las oraciones sin ruido ni basura del capítulo 12.

### Referencia de Flash en la prueba

Flash etiquetó 180 de 180 oraciones de la prueba; acuerdo con Claude: 141/180 = 78.3 %.

## Llamadas a Gemini (suma de todas las corridas; Claude etiqueta sin API)

| comando | modelo | solicitudes | llamadas reales | aciertos de caché | reintentos | segundos |
|---|---|---|---|---|---|---|
| flash-test | gemini-3.5-flash | 1 | 4 | 0 | 3 | 84 |
| label | gemini-3.5-flash | 6 | 14 | 0 | 8 | 489 |
| synthetic | gemini-3.5-flash-lite | 105 | 107 | 0 | 2 | 646 |

## Ejemplos sintéticos (3 por clase, al azar con semilla fija)

**RULE**

- (ecommerce) El proveedor reembolsará el importe íntegro mediante el mismo método de pago utilizado en la transacción original.
- (banking) El área de análisis de crédito turnará el expediente completo al comité para su dictamen final en un plazo no mayor a cinco días hábiles.
- (hr) Las solicitudes de vacaciones anuales serán presentadas por escrito ante el departamento de recursos humanos con quince días naturales de anticipación a la fecha propuesta.

**CONDITION**

- (energy) Para solicitar la reconexión del servicio eléctrico, el titular debe presentar su identificación oficial y el comprobante del pago correspondiente.
- (energy) Para la instalación de generación distribuida, el solicitante debe contar con el dictamen técnico de interconexión aprobado.
- (ecommerce) Para calificar al programa de devoluciones exprés, el comprador debe mantener un historial sin reportes de uso indebido de la plataforma.

**PROCESS**

- (ecommerce) El departamento de soporte técnico actualiza el estatus del ticket de devolución una vez concluida la revisión.
- (ecommerce) El área de control de calidad revisa físicamente el artículo devuelto y dictamina su estado operativo.
- (restaurants) El recepcionista recibe la llamada de reservación y anota la fecha y el número de comensales en el sistema.

**EXCEPTION**

- (banking) Salvo instrucción por escrito del comitente, la institución reinvertirá automáticamente el capital al término del plazo.
- (banking) Queda prohibida la cancelación de pagarés bancarios antes de su fecha de vencimiento, a menos que medie una resolución judicial.
- (ecommerce) Salvo que medie un acuerdo por escrito entre las partes, ninguna devolución será procesada si faltan los manuales y accesorios incluidos de fábrica.

**OTHER**

- (energy) Para efectos de este documento, se entiende por medidor inteligente al dispositivo de medición bidireccional capaz de registrar el consumo de energía en intervalos horarios.
- (energy) Se derogan todas las disposiciones administrativas de carácter general que se opongan a los presentes lineamientos operativos.
- (insurance) El presente acuerdo de aseguramiento surtirá efectos legales a partir del día siguiente de su publicación en el portal oficial.

