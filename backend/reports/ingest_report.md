# Informe de ingesta

## Por documento

| id | split | dominio | págs | oraciones | ruido | % ruido | listas unidas | fragmentos |
|---|---|---|---:|---:|---:|---:|---:|---:|
| tecnm_cap12_residencia | test_in | academic | 13 | 86 | 4 | 4.7 % | 0 | 18 |
| sat_cartaporte_faq_aereo | test_out | logistics_tax | 31 | 510 | 165 | 32.4 % | 28 | 96 |
| sat_cartaporte_faq_maritimo | test_out | logistics_tax | 37 | 589 | 168 | 28.5 % | 35 | 113 |
| sat_cartaporte_infografia_1 | test_out | logistics_tax | 2 | 7 | 1 | 14.3 % | 0 | 1 |
| sat_cartaporte_infografia_2 | test_out | logistics_tax | 2 | 12 | 2 | 16.7 % | 0 | 2 |
| sat_cartaporte_infografia_3 | test_out | logistics_tax | 2 | 14 | 1 | 7.1 % | 0 | 2 |
| sat_cartaporte_infografia_4 | test_out | logistics_tax | 2 | 10 | 1 | 10.0 % | 0 | 1 |
| sat_cartaporte_infografia_5 | test_out | logistics_tax | 2 | 10 | 1 | 10.0 % | 0 | 3 |
| sat_cartaporte_infografia_6 | test_out | logistics_tax | 2 | 11 | 2 | 18.2 % | 0 | 1 |
| sat_cartaporte_infografia_7 | test_out | logistics_tax | 2 | 9 | 1 | 11.1 % | 0 | 2 |
| sat_cartaporte_infografia_8 | test_out | logistics_tax | 2 | 8 | 1 | 12.5 % | 0 | 1 |
| sat_cartaporte_infografia_9 | test_out | logistics_tax | 2 | 15 | 1 | 6.7 % | 0 | 2 |
| fonacot_recursos_materiales | train | administrative | 73 | 696 | 217 | 31.2 % | 11 | 67 |
| ley_lfpc | train | legal | 119 | 1267 | 38 | 3.0 % | 249 | 361 |
| ley_lft_titulo3 | train | legal | 457 | 174 | 0 | 0.0 % | 44 | 43 |
| profeco_acuerdo_nacional_consumidores | train | commerce | 9 | 298 | 144 | 48.3 % | 255 | 90 |
| profeco_contrato_empeno | train | commerce | 9 | 157 | 5 | 3.2 % | 42 | 52 |
| profeco_distintivo_digital | train | commerce | 4 | 79 | 1 | 1.3 % | 39 | 28 |
| profeco_etica_ecommerce | train | commerce | 5 | 91 | 5 | 5.5 % | 34 | 34 |
| se_ingreso_personal | train | administrative | 205 | 1987 | 320 | 16.1 % | 207 | 310 |
| se_tramites_pago | train | administrative | 310 | 2961 | 598 | 20.2 % | 297 | 440 |
| tecnm_cap05_evaluacion | train | academic | 16 | 153 | 4 | 2.6 % | 0 | 24 |
| tecnm_cap08_movilidad | train | academic | 7 | 51 | 3 | 5.9 % | 0 | 9 |
| tecnm_cap16_distancia | train | academic | 15 | 88 | 1 | 1.1 % | 0 | 23 |
| tecnm_cap19_especialidades | train | academic | 9 | 57 | 1 | 1.8 % | 0 | 14 |
| tecnm_cap20_investigacion | train | academic | 13 | 85 | 3 | 3.5 % | 6 | 20 |

## Totales sin ruido por split y dominio

| split | dominio | documentos | oraciones sin ruido | ruido |
|---|---|---:|---:|---:|
| test_in | academic | 1 | 82 | 4 |
| test_out | logistics_tax | 11 | 851 | 344 |
| train | academic | 5 | 422 | 12 |
| train | administrative | 3 | 4509 | 1135 |
| train | commerce | 4 | 470 | 155 |
| train | legal | 2 | 1403 | 38 |

## Motivos de ruido

| motivo | oraciones |
|---|---:|
| too_short | 839 |
| no_verb_no_closing | 805 |
| digits_symbols | 33 |
| table_row | 11 |

## 15 ejemplos de ruido al azar (¿se tiró alguna regla real?)

- `sat_cartaporte_faq_maritimo` p. 8 **[too_short]**: Transporte internacional Ubicación
- `sat_cartaporte_faq_maritimo` p. 8 **[too_short]**: Número estación
- `sat_cartaporte_faq_maritimo` p. 9 **[too_short]**: Clave unidad
- `sat_cartaporte_faq_maritimo` p. 9 **[too_short]**: Número Estación
- `fonacot_recursos_materiales` p. 27 **[no_verb_no_closing]**: Solicitud de cotización FO-CON-04,
- `fonacot_recursos_materiales` p. 62 **[too_short]**: Correspondencia entregada.
- `fonacot_recursos_materiales` p. 70 **[too_short]**: Productos
- `profeco_acuerdo_nacional_consumidores` p. 1 **[no_verb_no_closing]**: estatal y municipal; órganos constitucionalmente autónomos; universidades y múltiples integrantes de la sociedad civil que a hasta marzo de 2018 suman 243 instrumentos jurídicos formalizados: Asociación Nacional de Universidades e Instituciones de Educación Superior de la República Mexicana, A.C. (A…
- `profeco_acuerdo_nacional_consumidores` p. 2 **[no_verb_no_closing]**: estatal y municipal; órganos constitucionalmente autónomos; universidades y múltiples integrantes de la sociedad civil que a hasta marzo de 2018 suman 243 instrumentos jurídicos formalizados: Comisión Federal de Electricidad (CFE)
- `profeco_acuerdo_nacional_consumidores` p. 2 **[no_verb_no_closing]**: estatal y municipal; órganos constitucionalmente autónomos; universidades y múltiples integrantes de la sociedad civil que a hasta marzo de 2018 suman 243 instrumentos jurídicos formalizados: Comisión Federal para la Protección contra Riesgos Sanitarios (COFEPRIS)
- `sat_cartaporte_faq_aereo` p. 9 **[too_short]**: Peso Neto Total
- `se_tramites_pago` p. 92 **[too_short]**: Procedimiento: Adecuaciones presupuestarias.
- `se_tramites_pago` p. 156 **[no_verb_no_closing]**: Auxiliares de cuentas contables
- `se_tramites_pago` p. 206 **[too_short]**: Objetivo
- `se_tramites_pago` p. 265 **[too_short]**: 1 Insumos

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
| sat_cartaporte_faq_aereo | 24 | 9 | 20 |
| sat_cartaporte_faq_maritimo | 29 | 11 | 25 |
| fonacot_recursos_materiales | 9 | 6 | 9 |
| ley_lfpc | 249 | 47 | 132 |
| ley_lft_titulo3 | 44 | 9 | 24 |
| profeco_acuerdo_nacional_consumidores | 112 | 3 | 9 |
| profeco_contrato_empeno | 42 | 9 | 23 |
| profeco_distintivo_digital | 39 | 7 | 20 |
| profeco_etica_ecommerce | 33 | 5 | 14 |
| se_ingreso_personal | 194 | 56 | 133 |
| se_tramites_pago | 272 | 57 | 138 |
| tecnm_cap20_investigacion | 6 | 1 | 3 |

## 3 ejemplos de unidades de lista con introducción recortada (de 195)

- `profeco_acuerdo_nacional_consumidores` p. 2 (191 car. de introducción): estatal y municipal; órganos constitucionalmente autónomos; universidades y múltiples integrantes de la sociedad civil que a hasta marzo de 2018 suman 243 instrumentos jurídicos formalizados: Cámara Nacional de Comercio, Servicios y Turismo de Colima (CANACO-SERVYTUR Colima)
- `profeco_acuerdo_nacional_consumidores` p. 7 (221 car. de introducción): principalmente a las siguientes instituciones públicas, cámaras, grupos empresariales y organizaciones de la sociedad civil, que tienen un papel importante en la promoción y protección de los derechos de los consumidores: Instituto Politécnico Nacional (IPN)
- `ley_lfpc` p. 42 (146 car. de introducción): las cuales podrán presentarse en forma escrita, oral, telefónica, electrónica o por cualquier otro medio cumpliendo con los siguientes requisitos: Señalar el lugar o forma en que solicita se desahogue su reclamación;
