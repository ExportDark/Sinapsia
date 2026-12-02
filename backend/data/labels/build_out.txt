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

- Textos repetidos: 504; copias quitadas: 813; de train por estar en la prueba: 8

| documento conservado | documento de la copia quitada | copias |
|---|---|---|
| sat_cartaporte_faq_aereo | sat_cartaporte_faq_maritimo | 309 |
| se_tramites_pago | se_tramites_pago | 183 |
| se_ingreso_personal | se_ingreso_personal | 121 |
| se_ingreso_personal | se_tramites_pago | 72 |
| fonacot_recursos_materiales | fonacot_recursos_materiales | 35 |
| sat_cartaporte_faq_aereo | sat_cartaporte_faq_aereo | 32 |
| ley_lfpc | ley_lfpc | 28 |
| profeco_contrato_empeno | profeco_contrato_empeno | 3 |
| profeco_distintivo_digital | profeco_etica_ecommerce | 2 |
| sat_cartaporte_infografia_1 | sat_cartaporte_infografia_3 | 2 |
| sat_cartaporte_infografia_1 | sat_cartaporte_infografia_4 | 2 |
| sat_cartaporte_infografia_1 | sat_cartaporte_infografia_6 | 2 |

## Basura (garbled, excluida de train y prueba) por documento

| documento | garbled |
|---|---|
| fonacot_recursos_materiales | 4 |
| ley_lfpc | 1 |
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
| se_ingreso_personal | 33 |
| se_tramites_pago | 58 |
| tecnm_cap05_evaluacion | 6 |

## Train: oraciones por clase y origen (split `train`; la validación va aparte)

| clase | claude (real) | synthetic | total train | val (real) |
|---|---|---|---|---|
| RULE | 605 | 145 | 750 | 107 |
| CONDITION | 65 | 371 | 436 | 11 |
| PROCESS | 431 | 137 | 568 | 76 |
| EXCEPTION | 31 | 552 | 583 | 6 |
| OTHER | 722 | 118 | 840 | 128 |

Por dominio (reales):

| dominio | train | val |
|---|---|---|
| academic | 333 | 69 |
| administrative | 604 | 101 |
| commerce | 242 | 34 |
| legal | 675 | 124 |

Por clase y dominio (train real + val):

| clase | academic | administrative | commerce | legal |
|---|---|---|---|---|
| RULE | 126 | 34 | 139 | 413 |
| CONDITION | 22 | 9 | 13 | 32 |
| PROCESS | 132 | 343 | 8 | 24 |
| EXCEPTION | 6 | 1 | 2 | 28 |
| OTHER | 116 | 318 | 114 | 302 |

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

Flash etiquetó 80 de 180 oraciones de la prueba; acuerdo con Claude: 59/80 = 73.8 %.

## Llamadas a Gemini (suma de todas las corridas; Claude etiqueta sin API)

| comando | modelo | solicitudes | llamadas reales | aciertos de caché | reintentos | segundos |
|---|---|---|---|---|---|---|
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

