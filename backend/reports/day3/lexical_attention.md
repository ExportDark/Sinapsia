# Rasgos léxicos y red con atención (día 3, segunda ronda)

Mismos pliegues sin fuga (5, agrupados) y dominio excluido, 3 semillas (la regresión logística es determinista: una sola corrida), pesos por clase, Adam y early stopping con el 10 % interno de las reales. Los sintéticos solo entran al entrenamiento, con peso 0, 0.3 o 1. Evaluación solo con oraciones reales de train. Puntaje = promedio de F1 CV y F1 dominio excluido.

## Comparación

| configuración | F1 macro CV | F1 macro dominio excluido | puntaje | recall EXCEPTION | recall CONDITION | AUC real vs. sintético |
|---|---|---|---|---|---|---|
| logreg_lex_syn1.0 | 0.758 ± 0.000 | 0.637 ± 0.000 | 0.698 | 0.95 | 0.48 | 0.994 |
| logreg_lex_syn0.3 | 0.746 ± 0.000 | 0.622 ± 0.000 | 0.684 | 0.95 | 0.54 | 0.994 |
| logreg_lex_syn0.0 | 0.736 ± 0.000 | 0.606 ± 0.000 | 0.671 | 0.95 | 0.58 | 0.994 |
| mlp_lex_syn1.0 | 0.714 ± 0.008 | 0.609 ± 0.020 | 0.662 | 0.80 | 0.51 | 0.994 |
| mlp_lex_syn0.3 | 0.704 ± 0.003 | 0.608 ± 0.007 | 0.656 | 0.86 | 0.58 | 0.994 |
| mlp_lex_syn0.0 | 0.686 ± 0.021 | 0.599 ± 0.005 | 0.642 | 0.77 | 0.63 | 0.994 |
| attn_lex_syn1.0 | 0.596 ± 0.002 | 0.475 ± 0.010 | 0.536 | 0.38 | 0.30 | 0.994 |
| attn_lex_syn0.3 | 0.596 ± 0.004 | 0.467 ± 0.006 | 0.531 | 0.40 | 0.36 | 0.994 |
| logreg_syn1.0 | 0.582 ± 0.000 | 0.461 ± 0.000 | 0.522 | 0.39 | 0.26 | 0.993 |
| logreg_syn0.0 | 0.591 ± 0.000 | 0.449 ± 0.000 | 0.520 | 0.49 | 0.43 | 0.993 |
| attn_syn1.0 | 0.585 ± 0.008 | 0.448 ± 0.006 | 0.517 | 0.38 | 0.32 | 0.993 |
| attn_lex_syn0.0 | 0.564 ± 0.012 | 0.468 ± 0.008 | 0.516 | 0.49 | 0.39 | 0.994 |
| attn_syn0.3 | 0.585 ± 0.003 | 0.445 ± 0.011 | 0.515 | 0.46 | 0.36 | 0.993 |
| logreg_syn0.3 | 0.568 ± 0.000 | 0.440 ± 0.000 | 0.504 | 0.42 | 0.37 | 0.993 |
| attn_syn0.0 | 0.553 ± 0.006 | 0.439 ± 0.010 | 0.496 | 0.38 | 0.37 | 0.993 |
| mlp_syn1.0 | 0.552 ± 0.008 | 0.426 ± 0.006 | 0.489 | 0.29 | 0.27 | 0.993 |
| mlp_syn0.3 | 0.549 ± 0.014 | 0.429 ± 0.007 | 0.489 | 0.37 | 0.28 | 0.993 |
| mlp_syn0.0 | 0.544 ± 0.007 | 0.425 ± 0.011 | 0.485 | 0.53 | 0.35 | 0.993 |

Referencia de la primera ronda (sin banderas, mismas semillas, early stopping con 1/8): regresión logística 0.58 / 0.46, mejor MLP 0.54 / 0.43 (CV / dominio excluido); `reports/nn_cv.md`.

### AUC real vs. sintético por representación

Un clasificador (regresión logística, validación cruzada agrupada) intenta distinguir una oración real de una sintética usando solo la representación de entrada de la red. 0.5 = indistinguibles; cerca de 1 = el estilo sintético se reconoce y la red podría aprenderlo en vez de la clase. No depende del peso de los sintéticos; el vector de atención sale de una cabeza entrenada con `attn_syn1.0`.

| representación | todas | solo EXCEPTION | solo CONDITION |
|---|---|---|---|
| e5 (promedio) | 0.993 | 0.993 | 0.993 |
| e5 + banderas | 0.994 | 0.991 | 0.994 |
| atención (vector agrupado) | 0.993 | 0.992 | 0.992 |
| atención + banderas | 0.994 | 0.991 | 0.993 |

### F1 macro por dominio excluido

| configuración | academic | administrative | commerce | legal |
|---|---|---|---|---|
| logreg_lex_syn1.0 | 0.684 | 0.685 | 0.561 | 0.617 |
| logreg_lex_syn0.3 | 0.692 | 0.663 | 0.525 | 0.609 |
| logreg_lex_syn0.0 | 0.713 | 0.630 | 0.538 | 0.542 |
| mlp_lex_syn1.0 | 0.685 | 0.605 | 0.534 | 0.615 |
| mlp_lex_syn0.3 | 0.684 | 0.620 | 0.524 | 0.604 |
| mlp_lex_syn0.0 | 0.700 | 0.667 | 0.549 | 0.478 |
| attn_lex_syn1.0 | 0.464 | 0.502 | 0.451 | 0.484 |
| attn_lex_syn0.3 | 0.464 | 0.527 | 0.442 | 0.433 |
| logreg_syn1.0 | 0.446 | 0.528 | 0.444 | 0.427 |
| logreg_syn0.0 | 0.529 | 0.462 | 0.372 | 0.434 |
| attn_syn1.0 | 0.464 | 0.482 | 0.424 | 0.424 |
| attn_lex_syn0.0 | 0.489 | 0.556 | 0.405 | 0.423 |
| attn_syn0.3 | 0.453 | 0.501 | 0.418 | 0.407 |
| logreg_syn0.3 | 0.428 | 0.536 | 0.392 | 0.405 |
| attn_syn0.0 | 0.447 | 0.532 | 0.383 | 0.395 |
| mlp_syn1.0 | 0.497 | 0.397 | 0.425 | 0.384 |
| mlp_syn0.3 | 0.468 | 0.453 | 0.423 | 0.373 |
| mlp_syn0.0 | 0.486 | 0.472 | 0.376 | 0.366 |

## Mejor configuración: `logreg_lex_syn1.0` (semilla 42, fuera de muestra)

Accuracy 0.804 · F1 macro 0.758

| clase | precisión | recall | F1 | soporte |
|---|---|---|---|---|
| RULE | 0.82 | 0.83 | 0.82 | 759 |
| CONDITION | 0.54 | 0.48 | 0.51 | 122 |
| PROCESS | 0.82 | 0.84 | 0.83 | 563 |
| EXCEPTION | 0.72 | 0.95 | 0.82 | 59 |
| OTHER | 0.82 | 0.79 | 0.81 | 867 |

## Atención: 10 ejemplos de EXCEPTION y 10 de CONDITION

Cabeza de atención: `attn_lex_syn1.0` (CV 0.595 con semilla 42), con las palabras de mayor atención de cada oración (modelo entrenado sin esa oración). 'Mejor' es la predicción de la configuración ganadora; 'atención', la de la cabeza con atención.

### EXCEPTION

| dominio | real | mejor | atención | 3 palabras con más atención | texto |
|---|---|---|---|---|---|
| legal | EXCEPTION | EXCEPTION | EXCEPTION | exceptuadas (8 %), utilidades: (8 %), creación, (7 %) | Quedan exceptuadas de la obligación de repartir utilidades: Las empresas de nueva creación, durante el primer año de funcionamiento; |
| legal | EXCEPTION | EXCEPTION | EXCEPTION | requisito, (8 %), existencia. (4 %), cuando (4 %) | Salvo cuando medie mandato judicial o disposición jurídica que exija el cumplimiento de algún requisito, ni el proveedor ni sus dependientes podrán negar al consumidor la venta, adquisición, renta o s… |
| academic | EXCEPTION | EXCEPTION | EXCEPTION | aquéllos (7 %), el (6 %), a (6 %) | Haber cursado al menos el 50% de créditos de su plan de estudios a excepción de aquéllos estudiantes que participan en cursos de verano. |
| legal | EXCEPTION | EXCEPTION | OTHER | Tribunal, (9 %), que (8 %), hubiese (8 %) | Lo anterior, a excepción de que el patrón hubiese obtenido del Tribunal, la suspensión del reparto adicional de utilidades. |
| legal | EXCEPTION | EXCEPTION | RULE | corresponda, (5 %), distribuidores, (5 %), deberá, (4 %) | Los productos que hayan sido repuestos por los proveedores o distribuidores, deberán serles repuestos a su vez contra su entrega, por la persona de quien los adquirieron o por el fabricante, quien deb… |
| legal | EXCEPTION | EXCEPTION | EXCEPTION | siguientes: (4 %), trabajadores, (4 %), salario. (4 %) | Los descuentos en los salarios de los trabajadores, están prohibidos salvo en los casos y con los requisitos siguientes: Pago de la renta a que se refiere el artículo 151 que no podrá exceder del quin… |
| legal | EXCEPTION | EXCEPTION | RULE | utilidades: (4 %), exceptuadas (4 %), funcionamiento. (3 %) | Quedan exceptuadas de la obligación de repartir utilidades: Las empresas de nueva creación, dedicadas a la elaboración de un producto nuevo, durante los dos primeros años de funcionamiento. La determi… |
| academic | EXCEPTION | EXCEPTION | EXCEPTION | escolarizada, (9 %), lineamiento. (7 %), Tienen (6 %) | Tienen los mismos derechos y obligaciones que los estudiantes de la modalidad escolarizada, salvo las excepciones que se especifican en este lineamiento. |
| legal | EXCEPTION | EXCEPTION | RULE | excepto (6 %), Cuando (5 %), consumidor, (5 %) | Cuando el cobro se haga mediante cargo directo a una cuenta de crédito, débito o similar del consumidor, el cargo no podrá efectuarse sino hasta la entrega del bien, o la prestación del servicio, exce… |
| legal | EXCEPTION | EXCEPTION | RULE | escindente, (6 %), deberá (5 %), oyendo (5 %) | La institución escindida deberá mantener el mismo grupo de control accionario de la escindente, salvo autorización que al efecto otorgue la Secretaría de Hacienda y Crédito Público, oyendo la opinión … |

### CONDITION

| dominio | real | mejor | atención | 3 palabras con más atención | texto |
|---|---|---|---|---|---|
| administrative | CONDITION | OTHER | OTHER | Requisitos: (7 %), (artículo (5 %), Sindical, (4 %) | Requisitos: Días Económicos (artículo 77 de las CGT): Formato Único del personal acreedor con las firmas de la Coordinación Administrativa y Delegado Sindical, ser personal operativo de base, tener an… |
| legal | CONDITION | RULE | RULE | especifique: (7 %), o, (5 %), iniciarse (5 %) | La venta o preventa de un servicio de tiempo compartido sólo podrá iniciarse cuando el contrato respectivo esté registrado en la Procuraduría y cuando especifique: Nombre y domicilio del proveedor o, … |
| commerce | CONDITION | RULE | EXCEPTION | procederá (7 %), comprobarse (6 %), casos: (5 %) | La cancelación del Distintivo procederá en los siguientes casos: De comprobarse que el Distintivo fue obtenido con evidencias documentales falsas o que no correspondan a la actividad comercial del pro… |
| administrative | CONDITION | OTHER | OTHER | Cumple (21 %), los (15 %), con (13 %) | Cumple con los requisitos |
| administrative | CONDITION | CONDITION | OTHER | consistente (10 %), es (9 %), La (9 %) | La información no es consistente o no cumple con los requisitos normativos |
| academic | CONDITION | CONDITION | EXCEPTION | permanencia. (9 %), justifique (9 %), año, (8 %) | La ampliación de vigencia de una especialidad se autoriza solamente por un año, siempre que la academia correspondiente justifique su permanencia. |
| legal | CONDITION | RULE | RULE | especifique: (6 %), compradores, (4 %), iniciarse (4 %) | La venta o preventa de un servicio de tiempo compartido sólo podrá iniciarse cuando el contrato respectivo esté registrado en la Procuraduría y cuando especifique: Determinación clara de los derechos … |
| legal | CONDITION | CONDITION | CONDITION | previo, (4 %), lesionan (4 %), inscribir (4 %) | Los interesados podrán inscribir voluntariamente sus modelos de contrato de adhesión aunque no requieran registro previo, siempre y cuando la Procuraduría estime que sus efectos no lesionan el interés… |
| legal | CONDITION | CONDITION | RULE | $760,889.82. (5 %), adquieren, (4 %), almacenen, (3 %) | Cuando se trate de aquellas personas físicas o morales a que se refiere la fracción primera del artículo 2 de esta ley, que adquieren, almacenen, utilicen o consuman bienes o servicios con objeto de i… |
| legal | CONDITION | RULE | RULE | cuando (8 %), otorgará (6 %), intransmisible, (6 %) | La Secretaría otorgará la autorización para la operación de los referidos sistemas de comercialización, que en todos los casos será intransmisible, cuando se cumplan con los siguientes requisitos: Los… |

## Umbral del filtro (configuración ganadora, fuera de muestra)

| umbral | oraciones OTHER seguras | útiles llamadas OTHER | precisión de OTHER |
|---|---|---|---|
| 0.5 | 33.0 % | 7.7 % | 85.2 % |
| 0.6 | 27.9 % | 5.7 % | 87.0 % |
| 0.7 | 22.7 % | 3.8 % | 89.4 % |
| 0.8 | 17.9 % | 1.8 % | 93.6 % |
| 0.9 | 11.1 % | 0.5 % | 97.0 % |
| 0.95 | 6.4 % | 0.2 % | 98.0 % |

Con la regla anterior (menor umbral con fuga ≤ 3 %) el umbral sería **0.8**. Primera ronda: 0.9 con 19.1 % de ahorro y 2.5 % de fuga.

![umbral](threshold.png)

## Tiempo de inferencia por oración (CPU, una oración a la vez)

| paso | ms |
|---|---|
| e5-small (embedding de la oración) | 31.8 |
| banderas léxicas | 0.12 |
| cabeza `logreg_lex_syn1.0` | 0.21 |

Total aproximado: 32.1 ms por oración; lo domina e5, no la cabeza.
