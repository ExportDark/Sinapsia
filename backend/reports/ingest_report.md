# Informe de ingesta

## Por documento

| id | split | dominio | págs | oraciones | ruido | % ruido | listas unidas | fragmentos |
|---|---|---|---:|---:|---:|---:|---:|---:|
| tecnm_cap12_residencia | test_in | academic | 13 | 86 | 6 | 7.0 % | 0 | 18 |
| sat_cartaporte_faq_aereo | test_out | logistics_tax | 31 | 510 | 169 | 33.1 % | 28 | 96 |
| sat_cartaporte_faq_maritimo | test_out | logistics_tax | 37 | 589 | 171 | 29.0 % | 35 | 113 |
| sat_cartaporte_infografia_1 | test_out | logistics_tax | 2 | 7 | 1 | 14.3 % | 0 | 1 |
| sat_cartaporte_infografia_2 | test_out | logistics_tax | 2 | 12 | 2 | 16.7 % | 0 | 2 |
| sat_cartaporte_infografia_3 | test_out | logistics_tax | 2 | 14 | 1 | 7.1 % | 0 | 2 |
| sat_cartaporte_infografia_4 | test_out | logistics_tax | 2 | 10 | 1 | 10.0 % | 0 | 1 |
| sat_cartaporte_infografia_5 | test_out | logistics_tax | 2 | 10 | 1 | 10.0 % | 0 | 3 |
| sat_cartaporte_infografia_6 | test_out | logistics_tax | 2 | 11 | 2 | 18.2 % | 0 | 1 |
| sat_cartaporte_infografia_7 | test_out | logistics_tax | 2 | 9 | 1 | 11.1 % | 0 | 2 |
| sat_cartaporte_infografia_8 | test_out | logistics_tax | 2 | 8 | 1 | 12.5 % | 0 | 1 |
| sat_cartaporte_infografia_9 | test_out | logistics_tax | 2 | 15 | 1 | 6.7 % | 0 | 2 |
| fonacot_recursos_materiales | train | administrative | 73 | 696 | 282 | 40.5 % | 11 | 67 |
| inegi_mp_2011 | train | administrative | 230 | 2464 | 952 | 38.6 % | 37 | 185 |
| inegi_mp_2014 | train | administrative | 83 | 1113 | 577 | 51.8 % | 5 | 74 |
| ley_lfpc | train | legal | 119 | 1267 | 91 | 7.2 % | 249 | 361 |
| ley_lft_titulo3 | train | legal | 457 | 174 | 0 | 0.0 % | 44 | 43 |
| nom004_ssa3_2012 | train | standards | 18 | 449 | 184 | 41.0 % | 0 | 47 |
| nom030_stps_2009 | train | standards | 13 | 257 | 39 | 15.2 % | 51 | 65 |
| nom035_stps_2018 | train | standards | 41 | 759 | 156 | 20.6 % | 183 | 173 |
| nom251_ssa1_2009 | train | standards | 28 | 590 | 102 | 17.3 % | 84 | 90 |
| profeco_acuerdo_nacional_consumidores | train | commerce | 9 | 298 | 155 | 52.0 % | 255 | 90 |
| profeco_contrato_empeno | train | commerce | 9 | 157 | 14 | 8.9 % | 42 | 52 |
| profeco_distintivo_digital | train | commerce | 4 | 79 | 2 | 2.5 % | 39 | 28 |
| profeco_etica_ecommerce | train | commerce | 5 | 91 | 5 | 5.5 % | 34 | 34 |
| se_ingreso_personal | train | administrative | 205 | 1987 | 520 | 26.2 % | 207 | 311 |
| se_tramites_pago | train | administrative | 310 | 2961 | 830 | 28.0 % | 297 | 440 |
| tecnm_cap05_evaluacion | train | academic | 16 | 153 | 4 | 2.6 % | 0 | 24 |
| tecnm_cap08_movilidad | train | academic | 7 | 51 | 3 | 5.9 % | 0 | 9 |
| tecnm_cap16_distancia | train | academic | 15 | 88 | 1 | 1.1 % | 0 | 23 |
| tecnm_cap19_especialidades | train | academic | 9 | 57 | 1 | 1.8 % | 0 | 14 |
| tecnm_cap20_investigacion | train | academic | 13 | 85 | 3 | 3.5 % | 6 | 20 |
| unam_reglamento_examenes | train | academic | 17 | 186 | 3 | 1.6 % | 34 | 38 |
| unam_reglamento_inscripciones | train | academic | 11 | 113 | 10 | 8.8 % | 18 | 22 |

## Filtro por fragmento (umbral 0.80; se omite un fragmento si todas sus oraciones son ruido u OTHER con p ≥ umbral)

| id | split | fragmentos | omitidos | % omitidos |
|---|---|---:|---:|---:|
| tecnm_cap12_residencia | test_in | 18 | 0 | 0.0 % |
| sat_cartaporte_faq_aereo | test_out | 96 | 2 | 2.1 % |
| sat_cartaporte_faq_maritimo | test_out | 113 | 2 | 1.8 % |
| sat_cartaporte_infografia_1 | test_out | 1 | 0 | 0.0 % |
| sat_cartaporte_infografia_2 | test_out | 2 | 0 | 0.0 % |
| sat_cartaporte_infografia_3 | test_out | 2 | 0 | 0.0 % |
| sat_cartaporte_infografia_4 | test_out | 1 | 0 | 0.0 % |
| sat_cartaporte_infografia_5 | test_out | 3 | 0 | 0.0 % |
| sat_cartaporte_infografia_6 | test_out | 1 | 0 | 0.0 % |
| sat_cartaporte_infografia_7 | test_out | 2 | 0 | 0.0 % |
| sat_cartaporte_infografia_8 | test_out | 1 | 0 | 0.0 % |
| sat_cartaporte_infografia_9 | test_out | 2 | 0 | 0.0 % |
| fonacot_recursos_materiales | train | 67 | 22 | 32.8 % |
| inegi_mp_2011 | train | 185 | 9 | 4.9 % |
| inegi_mp_2014 | train | 74 | 10 | 13.5 % |
| ley_lfpc | train | 361 | 73 | 20.2 % |
| ley_lft_titulo3 | train | 43 | 0 | 0.0 % |
| nom004_ssa3_2012 | train | 47 | 5 | 10.6 % |
| nom030_stps_2009 | train | 65 | 2 | 3.1 % |
| nom035_stps_2018 | train | 173 | 26 | 15.0 % |
| nom251_ssa1_2009 | train | 90 | 8 | 8.9 % |
| profeco_acuerdo_nacional_consumidores | train | 90 | 45 | 50.0 % |
| profeco_contrato_empeno | train | 52 | 3 | 5.8 % |
| profeco_distintivo_digital | train | 28 | 3 | 10.7 % |
| profeco_etica_ecommerce | train | 34 | 7 | 20.6 % |
| se_ingreso_personal | train | 311 | 8 | 2.6 % |
| se_tramites_pago | train | 440 | 36 | 8.2 % |
| tecnm_cap05_evaluacion | train | 24 | 0 | 0.0 % |
| tecnm_cap08_movilidad | train | 9 | 0 | 0.0 % |
| tecnm_cap16_distancia | train | 23 | 0 | 0.0 % |
| tecnm_cap19_especialidades | train | 14 | 0 | 0.0 % |
| tecnm_cap20_investigacion | train | 20 | 4 | 20.0 % |
| unam_reglamento_examenes | train | 38 | 0 | 0.0 % |
| unam_reglamento_inscripciones | train | 22 | 0 | 0.0 % |
| **total** | | 2452 | 265 | 10.8 % |

## Totales sin ruido por split y dominio

| split | dominio | documentos | oraciones sin ruido | ruido |
|---|---|---:|---:|---:|
| test_in | academic | 1 | 80 | 6 |
| test_out | logistics_tax | 11 | 844 | 351 |
| train | academic | 7 | 708 | 25 |
| train | administrative | 5 | 6060 | 3161 |
| train | commerce | 4 | 449 | 176 |
| train | legal | 2 | 1350 | 91 |
| train | standards | 4 | 1574 | 481 |

## Motivos de ruido

| motivo | oraciones |
|---|---:|
| too_short | 1881 |
| title_only | 1181 |
| no_verb_no_closing | 912 |
| proper_names | 200 |
| digits_symbols | 68 |
| form_remnant | 27 |
| table_row | 22 |

## 15 ejemplos de ruido al azar (¿se tiró alguna regla real?)

- `nom035_stps_2018` p. 22 **[title_only]**: Instituto Nacional de Seguridad e Higiene en el Trabajo, Ministerio del Trabajo y Asuntos Sociales.
- `sat_cartaporte_faq_maritimo` p. 8 **[too_short]**: Estado
- `sat_cartaporte_faq_maritimo` p. 9 **[too_short]**: Unidad Peso Mercancía
- `sat_cartaporte_faq_maritimo` p. 9 **[too_short]**: Origen
- `inegi_mp_2014` p. 25 **[too_short]**: Devuelve la propuesta.
- `inegi_mp_2014` p. 34 **[title_only]**: ACTIVIDAD DOCUMENTOS INVOLUCRADOS No.
- `inegi_mp_2014` p. 49 **[title_only]**: Descripción Narrativa.- RESPONSABLE ACTIVIDAD DOCUMENTOS INVOLUCRADOS No.
- `inegi_mp_2014` p. 60 **[too_short]**: SSCCUE.
- `se_ingreso_personal` p. 17 **[no_verb_no_closing]**: Procedimiento: Apertura e integración de expediente
- `se_tramites_pago` p. 281 **[too_short]**: Firmas
- `inegi_mp_2011` p. 9 **[title_only]**: Dirección General de Estadísticas Económicas.
- `inegi_mp_2011` p. 29 **[too_short]**: Oficio ó Nota.
- `inegi_mp_2011` p. 39 **[too_short]**: Fin del Procedimiento.
- `inegi_mp_2011` p. 55 **[title_only]**: Oficio y/o Atenta Nota, Expediente del Siniestro Finiquitado.
- `inegi_mp_2011` p. 108 **[no_verb_no_closing]**: DESCRIPCIÓN Subdirección de Servicios de Soporte a TICS en Aguascalientes, Subdirección de Procesamiento e Infraestructura de TICS en el Distrito Federal Subdirección de Servicios de Soporte a TICS en Aguascalientes, Subdirección de Procesamiento e Infraestructura de TICS en

## 5 ejemplos con section_ref de artículo (de 764)

- `unam_reglamento_examenes` p. 10 **[Art. 22]**: (Con motivo de las reformas realizadas en la sesión del Consejo Universitario del 7 de julio de 2004, publicadas en Gaceta UNAM el 28 de octubre del mismo año, el texto original fue suprimido y se retoma el del anterior artículo 24, para quedar como sigue):
- `ley_lft_titulo3` p. 30 **[Art. 119]**: La Comisión Nacional podrá revisar el porcentaje que hubiese fijado, de conformidad con lo dispuesto en el artículo 587 y siguientes.
- `ley_lfpc` p. 2 **[Art. 2]**: Para los efectos de esta ley, se entiende por: Consumidor: la persona física o moral que adquiere, realiza o disfruta como destinatario final bienes, productos o servicios. Se entiende también por consumidor a la persona física o moral que adquiera, almacene, utilice o consuma bienes o servicios con…
- `ley_lfpc` p. 48 **[Art. 115]**: Los acuerdos de trámite que emita el conciliador no admitirán recurso alguno.
- `ley_lfpc` p. 52 **[Art. 131]**: Las sanciones por infracciones a esta ley y disposiciones derivadas de ellas, serán impuestas indistintamente con base en: Cualquier otro elemento o circunstancia que sirva como prueba para determinar el incumplimiento u omisión para aplicar la sanción.

## 3 ejemplos con section_title (de 15290 oraciones con título)

- `profeco_contrato_empeno` p. 1 **[ACUERDO POR EL QUE LA PROCURADURÍA FEDERAL DEL CONSUMIDOR DA A CONOCER EL MODELO DE / CONTRATO DE ADHESIÓN DE MUTUO CON …]**: Que el 1 de noviembre de 2007 se publicó en el Diario Oficial de la Federación la Norma Oficial Mexicana NOM-179-SCFI-2007, Servicios de mutuo con interés y gar…
- `se_tramites_pago` p. 74 **[10. POLÍTICAS DE OPERACIÓN]**: En caso de que exista rechazo en el proceso de pago de nómina por dispersión de recursos a través de la Tesorería de la Federación, se recibe notificación y sol…
- `se_tramites_pago` p. 259 **[7. DEFINICIONES]**: Carpeta electrónica: Expediente que se ubica en la red de cómputo en donde se almacenan los documentos recibidos y generados durante la ejecución de este proced…

## Unidades de lista elegibles para muestreo (máx. 3 por introducción)

| documento | unidades de lista | introducciones distintas | elegibles |
|---|---:|---:|---:|
| sat_cartaporte_faq_aereo | 27 | 9 | 21 |
| sat_cartaporte_faq_maritimo | 34 | 11 | 26 |
| fonacot_recursos_materiales | 11 | 6 | 11 |
| inegi_mp_2011 | 33 | 5 | 15 |
| inegi_mp_2014 | 5 | 1 | 3 |
| ley_lfpc | 248 | 47 | 132 |
| ley_lft_titulo3 | 44 | 9 | 24 |
| nom030_stps_2009 | 51 | 12 | 31 |
| nom035_stps_2018 | 183 | 49 | 129 |
| nom251_ssa1_2009 | 84 | 19 | 54 |
| profeco_acuerdo_nacional_consumidores | 105 | 3 | 8 |
| profeco_contrato_empeno | 41 | 9 | 23 |
| profeco_distintivo_digital | 39 | 7 | 20 |
| profeco_etica_ecommerce | 34 | 5 | 15 |
| se_ingreso_personal | 206 | 56 | 135 |
| se_tramites_pago | 235 | 55 | 130 |
| tecnm_cap20_investigacion | 6 | 1 | 3 |
| unam_reglamento_examenes | 34 | 10 | 28 |
| unam_reglamento_inscripciones | 18 | 8 | 18 |

## 3 ejemplos de unidades de lista con introducción recortada (de 231)

- `se_ingreso_personal` p. 7 (211 car. de introducción): alta en nómina y en el ISSSTE y de más seguros que le correspondan una vez regularizada la eventualidad se procederá a continuar con la aplicación de los plazos establecidos; los casos excepcionales podrían ser: Cambios en la imagen institucional que afecten la entrega de la credencial.
- `profeco_acuerdo_nacional_consumidores` p. 3 (191 car. de introducción): estatal y municipal; órganos constitucionalmente autónomos; universidades y múltiples integrantes de la sociedad civil que a hasta marzo de 2018 suman 243 instrumentos jurídicos formalizados: H. Ayuntamiento de Ciudad Valles, San Luis Potosí
- `profeco_acuerdo_nacional_consumidores` p. 4 (191 car. de introducción): estatal y municipal; órganos constitucionalmente autónomos; universidades y múltiples integrantes de la sociedad civil que a hasta marzo de 2018 suman 243 instrumentos jurídicos formalizados: H. Ayuntamiento de Ojinaga, Chihuahua
