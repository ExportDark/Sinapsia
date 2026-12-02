# Informe de ingesta

## Por documento

| id | split | dominio | págs | oraciones | ruido | % ruido | listas unidas | fragmentos |
|---|---|---|---:|---:|---:|---:|---:|---:|
| tecnm_cap12_residencia | test_in | academic | 13 | 86 | 4 | 4.7 % | 0 | 18 |
| sat_cartaporte_faq_aereo | test_out | logistics_tax | 31 | 510 | 165 | 32.4 % | 28 | 96 |
| sat_cartaporte_faq_maritimo | test_out | logistics_tax | 37 | 589 | 166 | 28.2 % | 35 | 113 |
| sat_cartaporte_infografia_1 | test_out | logistics_tax | 2 | 7 | 1 | 14.3 % | 0 | 1 |
| sat_cartaporte_infografia_2 | test_out | logistics_tax | 2 | 12 | 2 | 16.7 % | 0 | 2 |
| sat_cartaporte_infografia_3 | test_out | logistics_tax | 2 | 14 | 1 | 7.1 % | 0 | 2 |
| sat_cartaporte_infografia_4 | test_out | logistics_tax | 2 | 10 | 1 | 10.0 % | 0 | 1 |
| sat_cartaporte_infografia_5 | test_out | logistics_tax | 2 | 10 | 1 | 10.0 % | 0 | 3 |
| sat_cartaporte_infografia_6 | test_out | logistics_tax | 2 | 11 | 2 | 18.2 % | 0 | 1 |
| sat_cartaporte_infografia_7 | test_out | logistics_tax | 2 | 9 | 1 | 11.1 % | 0 | 2 |
| sat_cartaporte_infografia_8 | test_out | logistics_tax | 2 | 8 | 1 | 12.5 % | 0 | 1 |
| sat_cartaporte_infografia_9 | test_out | logistics_tax | 2 | 15 | 1 | 6.7 % | 0 | 2 |
| fonacot_recursos_materiales | train | administrative | 73 | 696 | 215 | 30.9 % | 11 | 67 |
| ley_lfpc | train | legal | 119 | 1267 | 41 | 3.2 % | 249 | 361 |
| ley_lft_titulo3 | train | legal | 457 | 174 | 0 | 0.0 % | 44 | 43 |
| profeco_acuerdo_nacional_consumidores | train | commerce | 9 | 298 | 151 | 50.7 % | 255 | 90 |
| profeco_contrato_empeno | train | commerce | 9 | 157 | 6 | 3.8 % | 42 | 52 |
| profeco_distintivo_digital | train | commerce | 4 | 79 | 1 | 1.3 % | 39 | 28 |
| profeco_etica_ecommerce | train | commerce | 5 | 91 | 4 | 4.4 % | 34 | 34 |
| se_ingreso_personal | train | administrative | 205 | 1987 | 312 | 15.7 % | 207 | 311 |
| se_tramites_pago | train | administrative | 310 | 2961 | 638 | 21.5 % | 297 | 440 |
| tecnm_cap05_evaluacion | train | academic | 16 | 153 | 4 | 2.6 % | 0 | 24 |
| tecnm_cap08_movilidad | train | academic | 7 | 51 | 3 | 5.9 % | 0 | 9 |
| tecnm_cap16_distancia | train | academic | 15 | 88 | 1 | 1.1 % | 0 | 23 |
| tecnm_cap19_especialidades | train | academic | 9 | 57 | 1 | 1.8 % | 0 | 14 |
| tecnm_cap20_investigacion | train | academic | 13 | 85 | 3 | 3.5 % | 6 | 20 |

## Totales sin ruido por split y dominio

| split | dominio | documentos | oraciones sin ruido | ruido |
|---|---|---:|---:|---:|
| test_in | academic | 1 | 82 | 4 |
| test_out | logistics_tax | 11 | 853 | 342 |
| train | academic | 5 | 422 | 12 |
| train | administrative | 3 | 4479 | 1165 |
| train | commerce | 4 | 463 | 162 |
| train | legal | 2 | 1400 | 41 |

## Motivos de ruido

| motivo | oraciones |
|---|---:|
| too_short | 839 |
| no_verb_no_closing | 632 |
| proper_names | 200 |
| digits_symbols | 48 |
| table_row | 7 |

## 15 ejemplos de ruido al azar (¿se tiró alguna regla real?)

- `sat_cartaporte_faq_maritimo` p. 8 **[too_short]**: CP Ubicación
- `sat_cartaporte_faq_maritimo` p. 8 **[too_short]**: Número estación
- `sat_cartaporte_faq_maritimo` p. 9 **[too_short]**: Matrícula
- `sat_cartaporte_faq_maritimo` p. 9 **[too_short]**: Nombre Estación
- `fonacot_recursos_materiales` p. 28 **[no_verb_no_closing]**: Calendario de eventos FO-CON-06,
- `fonacot_recursos_materiales` p. 62 **[too_short]**: Organización de documentos
- `fonacot_recursos_materiales` p. 70 **[too_short]**: Finiquito.
- `sat_cartaporte_faq_aereo` p. 9 **[too_short]**: Placa de vehículo
- `se_tramites_pago` p. 94 **[no_verb_no_closing]**: Tipo de procedimiento: Sustantivo de operación Alto Impacto: Si No X
- `se_tramites_pago` p. 148 **[too_short]**: Para modificación interna
- `se_tramites_pago` p. 199 **[too_short]**: Objetivo
- `se_tramites_pago` p. 252 **[too_short]**: Resultado.
- `se_tramites_pago` p. 307 **[too_short]**: Fin del procedimiento.
- `se_tramites_pago` p. 308 **[no_verb_no_closing]**: Correo electrónico con la notificación que emite el MASCP de la Resolución de la SHCP Gestión de Autorizaciones Presupuestarias Presupuestarias
- `se_tramites_pago` p. 308 **[too_short]**: 2 Resultado

## 5 ejemplos con section_ref de artículo (de 641)

- `profeco_distintivo_digital` p. 3 **[Art. 8]**: Además de contar con la solicitud de registro mencionada en el artículo anterior, el proveedor deberá cumplir con los siguientes requisitos: Copia de la constancia vigente de su inscripción en el registro del Sistema de Información Empresarial Mexicano (SIEM), de la Secretaría de Economía;
- `profeco_distintivo_digital` p. 3 **[Art. 8]**: Además de contar con la solicitud de registro mencionada en el artículo anterior, el proveedor deberá cumplir con los siguientes requisitos: Haberse adherido al Código de Ética en materia de Comercio Electrónico implementado por la Procuraduría o, en su caso, presentar el código de ética que lo rige…
- `ley_lfpc` p. 5 **[Art. 11]**: El consumidor que al adquirir un bien haya entregado una cantidad como depósito por su envase o empaque, tendrá derecho a recuperar, en el momento de su devolución, la suma íntegra que haya erogado por ese concepto.
- `ley_lfpc` p. 22 **[Art. 63 QUATER]**: Serán causas de revocación de la autorización otorgada al proveedor, las siguientes: Por cambio de objeto social, liquidación, concurso mercantil o disolución del proveedor.
- `ley_lfpc` p. 46 **[Art. 113]**: Previo reconocimiento de la personalidad y de la relación contractual entre las partes el conciliador expondrá a las partes un resumen de la reclamación y del informe presentado, señalando los elementos comunes y los puntos de controversia, y las exhortará para llegar a un arreglo.

## 3 ejemplos con section_title (de 9372 oraciones con título)

- `se_ingreso_personal` p. 153 **[4. FUNDAMENTO JURÍDICO]**: Numeral 325, 326, 327, 330, 333, 336, 337, 339, 371, 372 y 373 de las Disposiciones en las materias de Recursos Humanos y del Servicio Profesional de Carrera, a…
- `sat_cartaporte_faq_aereo` p. 17 **[CFDI (PCCFDI)?]**: Fundamento: Artículos 29 y 29-A del CFF, reglas 2.7.1.8., 2.7.7.1.1. y 2.7.7.1.2. de la RMF para 2024, reglas 2.4.12. y 3.1.33. de las RGCE para 2024.
- `ley_lfpc` p. 28 **[Capítulo VII De las operaciones a crédito]**: El vendedor que hubiera entregado la cosa tendrá derecho a exigir por el uso de ella el pago de un alquiler o renta y, en su caso, una compensación por el demér…

## Unidades de lista elegibles para muestreo (máx. 3 por introducción)

| documento | unidades de lista | introducciones distintas | elegibles |
|---|---:|---:|---:|
| sat_cartaporte_faq_aereo | 27 | 9 | 21 |
| sat_cartaporte_faq_maritimo | 34 | 11 | 26 |
| fonacot_recursos_materiales | 11 | 6 | 11 |
| ley_lfpc | 248 | 47 | 132 |
| ley_lft_titulo3 | 44 | 9 | 24 |
| profeco_acuerdo_nacional_consumidores | 105 | 3 | 8 |
| profeco_contrato_empeno | 41 | 9 | 23 |
| profeco_distintivo_digital | 39 | 7 | 20 |
| profeco_etica_ecommerce | 34 | 5 | 15 |
| se_ingreso_personal | 206 | 56 | 135 |
| se_tramites_pago | 235 | 55 | 130 |
| tecnm_cap20_investigacion | 6 | 1 | 3 |

## 3 ejemplos de unidades de lista con introducción recortada (de 186)

- `profeco_acuerdo_nacional_consumidores` p. 3 (191 car. de introducción): estatal y municipal; órganos constitucionalmente autónomos; universidades y múltiples integrantes de la sociedad civil que a hasta marzo de 2018 suman 243 instrumentos jurídicos formalizados: Gobierno del Estado de Jalisco
- `profeco_acuerdo_nacional_consumidores` p. 8 (155 car. de introducción): responsable e inteligente de los productos y servicios, así como de los programas y aplicaciones implementados por la PROFECO, entre los que se encuentran: Registro Público para Evitar Publicidad.
- `ley_lfpc` p. 60 (243 car. de introducción): podrá autorizar la salida voluntaria de los sistemas de ahorro para el retiro de las instituciones de crédito que por ministerio de ley participen en los sistemas de ahorro para el retiro, siempre y cuando se cumplan los siguientes requisitos: Que exista solicitud por escrito de la persona interesada dirigida a la Comisión, en la cual aquélla exponga las causas o motivos por los cuales solicita la autorización para dejar de participar en los sist…
