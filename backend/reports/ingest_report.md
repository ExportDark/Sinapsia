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
| ley_lfpc | train | legal | 119 | 1267 | 91 | 7.2 % | 249 | 361 |
| ley_lft_titulo3 | train | legal | 457 | 174 | 0 | 0.0 % | 44 | 43 |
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

## Totales sin ruido por split y dominio

| split | dominio | documentos | oraciones sin ruido | ruido |
|---|---|---:|---:|---:|
| test_in | academic | 1 | 80 | 6 |
| test_out | logistics_tax | 11 | 844 | 351 |
| train | academic | 5 | 422 | 12 |
| train | administrative | 3 | 4012 | 1632 |
| train | commerce | 4 | 449 | 176 |
| train | legal | 2 | 1350 | 91 |

## Motivos de ruido

| motivo | oraciones |
|---|---:|
| too_short | 839 |
| no_verb_no_closing | 632 |
| title_only | 519 |
| proper_names | 200 |
| digits_symbols | 48 |
| form_remnant | 23 |
| table_row | 7 |

## 15 ejemplos de ruido al azar (¿se tiró alguna regla real?)

- `se_ingreso_personal` p. 77 **[title_only]**: DRL: Dirección de Relaciones Laborales.
- `se_ingreso_personal` p. 89 **[title_only]**: La Dirección de Ingreso y Concursos del SPC registra anualmente los Programas de Servicio Social y/o Prácticas Profesionales, ante Instituciones Educativas Públicas y Privadas.
- `se_ingreso_personal` p. 110 **[too_short]**: Fin del procedimiento
- `se_ingreso_personal` p. 138 **[too_short]**: Fin del procedimiento.
- `se_ingreso_personal` p. 189 **[title_only]**: DESC: Departamento de Estructuras del Sector Coordinado.
- `sat_cartaporte_infografia_9` p. 1 **[too_short]**: http://omawww.sat.gob.mx/cartaporte
- `fonacot_recursos_materiales` p. 3 **[too_short]**: Usuarios Externos: ......................................................................................
- `fonacot_recursos_materiales` p. 12 **[digits_symbols]**: 27 de junio de 2017.
- `fonacot_recursos_materiales` p. 19 **[too_short]**: Envío de correspondencia
- `fonacot_recursos_materiales` p. 62 **[too_short]**: Transferencia primaria
- `sat_cartaporte_faq_aereo` p. 9 **[too_short]**: Cantidad
- `sat_cartaporte_faq_aereo` p. 9 **[too_short]**: Nombre Estación
- `sat_cartaporte_faq_aereo` p. 10 **[too_short]**: Valor Mercancía
- `se_tramites_pago` p. 205 **[too_short]**: Firmas
- `ley_lfpc` p. 93 **[too_short]**: Primero.

## 5 ejemplos con section_ref de artículo (de 641)

- `profeco_distintivo_digital` p. 2 **[Art. 8]**: Además de contar con la solicitud de registro mencionada en el artículo anterior, el proveedor deberá cumplir con los siguientes requisitos: No tener adeudos de pago de multas impuestas por esta Procuraduría, derivado de los procedimientos desahogados y por resolución definitiva dictada por esta Pro…
- `ley_lft_titulo3` p. 22 **[Art. 60]**: Jornada nocturna es la comprendida entre las veinte y las seis horas.
- `ley_lft_titulo3` p. 27 **[Art. 97]**: Los salarios mínimos no podrán ser objeto de compensación, descuento o reducción, salvo en los casos siguientes: Pago de abonos para cubrir créditos otorgados o garantizados por el Instituto a que se refiere el artículo 103 Bis de esta Ley, destinados a la adquisición de bienes de consumo duradero o…
- `ley_lft_titulo3` p. 31 **[Art. 124]**: Para los efectos de este capítulo, se entiende por salario la cantidad que perciba cada trabajador en efectivo por cuota diaria.
- `ley_lfpc` p. 18 **[Art. 56]**: Tratándose de servicios, lo anterior no será aplicable si la fecha de prestación del servicio se encuentra a diez días hábiles o menos de la fecha de la orden de compra.

## 3 ejemplos con section_title (de 9372 oraciones con título)

- `se_ingreso_personal` p. 129 **[Dirección de Relaciones Laborales]**: Recibe de la Oficina del Abogado General la validación de los expedientes.
- `se_tramites_pago` p. 269 **[DIAGRAMA DE FLUJO / Dirección de Organización y / Subdirección de Seguimiento a la]**: Notifica a la Subdirección de Seguimiento a la Mejora Envía a través del SICODIC la notificación del las observaciones sea congruente con el dictamen dictamen a…
- `ley_lfpc` p. 90 **[TRANSITORIO]**: México, D.F., a 8 de diciembre de 2011.- El Procurador Federal del Consumidor, Bernardo Altamirano Rodríguez.- Rúbrica.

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

- `profeco_acuerdo_nacional_consumidores` p. 4 (191 car. de introducción): estatal y municipal; órganos constitucionalmente autónomos; universidades y múltiples integrantes de la sociedad civil que a hasta marzo de 2018 suman 243 instrumentos jurídicos formalizados: H. Ayuntamiento de Río Bravo, Tamaulipas
- `profeco_acuerdo_nacional_consumidores` p. 6 (191 car. de introducción): estatal y municipal; órganos constitucionalmente autónomos; universidades y múltiples integrantes de la sociedad civil que a hasta marzo de 2018 suman 243 instrumentos jurídicos formalizados: Sistema para el Desarrollo Integral de la Familia del Estado de Guerrero
- `sat_cartaporte_faq_aereo` p. 30 (200 car. de introducción): debe emitir la factura electrónica de tipo ingreso con complemento Carta Porte; por otro lado, si dicha empresa contrata a la línea aérea para el traslado de tus mercancías se debe hacer lo siguiente: La aerolínea que realiza el traslado será la que emita la factura electrónica de tipo ingreso con el complemento Carta Porte.
