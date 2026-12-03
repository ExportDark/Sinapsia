# Resultados del día 3: red neuronal sobre el dataset ampliado

Clasificador del sistema: **ensamble de 3 semillas de `mlp_lex_syn1.0`** (MLP 401→256→128→5 sobre e5 + 17 banderas léxicas, sintéticos con peso 1.0, 25 épocas), guardado en `trained_models/classifier_v1.pt`. Dataset: 3393 oraciones reales de 5 dominios (academic 674, administrative 791, commerce 283, legal 836, standards 809), clases reales {'OTHER': 1124, 'RULE': 1307, 'PROCESS': 582, 'CONDITION': 310, 'EXCEPTION': 70}.

## Resumen frente a la primera ronda

| medida | primera ronda (LR + banderas, 4 dominios) | ensamble final | LR + banderas, peso 0 (elegido por empate) | LR + banderas, peso 1 |
|---|---|---|---|---|
| F1 macro, validación cruzada | 0.758 | 0.730 | 0.721 | 0.723 |
| F1 macro con dominio excluido, 4 dominios originales | 0.637 | 0.622 | 0.625 | 0.641 |
| F1 macro con dominio excluido, 5 dominios | - | 0.595 | 0.596 | 0.608 |
| recall de CONDITION (validación cruzada) | 0.48 | 0.51 | 0.59 | 0.51 |
| puntaje de selección (CV y dominio excluido de 5) | - | 0.663 | 0.658 | 0.666 |

Con una semilla, la red elegida queda a 0.002 de LR + banderas (peso 0) en el puntaje de selección (por debajo); el ensamble de 3 semillas llega a 0.663. Contra LR con peso 1, que tiene el puntaje más alto de todas las configuraciones (0.666), la diferencia es de -0.003. Todo cae dentro del margen de 0.02 que fijó el dueño; la red es el clasificador de todos modos (regla 0 de DECISIONS §3).

**Lectura honesta.** Ampliar el dataset no subió el F1 con dominio excluido en los 4 dominios originales (0.622 contra 0.637): el número cambia de dataset, de cabeza (red en lugar de LR) y de semillas a la vez, y `standards` (dominio nuevo) es el más difícil de predecir sin haberlo visto. El recall de CONDITION sube de 0.48 a 0.51, poco. Ni Wide & Deep ni el MLP regularizado superan al MLP de la primera ronda.

## F1 macro con dominio excluido por dominio (ensamble)

| dominio excluido | oraciones | F1 macro |
|---|---|---|
| academic | 674 | 0.700 |
| administrative | 791 | 0.658 |
| commerce | 283 | 0.526 |
| legal | 836 | 0.603 |
| standards | 809 | 0.489 |

## Por clase (validación cruzada, ensamble)

| clase | precisión | recall | F1 | soporte |
|---|---|---|---|---|
| RULE | 0.76 | 0.79 | 0.77 | 1307 |
| CONDITION | 0.59 | 0.51 | 0.55 | 310 |
| PROCESS | 0.80 | 0.81 | 0.80 | 582 |
| EXCEPTION | 0.69 | 0.87 | 0.77 | 70 |
| OTHER | 0.77 | 0.75 | 0.76 | 1124 |

## Búsqueda (3 semillas, 5 pliegues y dominio excluido; ordenada por puntaje)

| configuración | peso sintéticos | F1 CV | F1 dominio excl. (5) | F1 dominio excl. (4) | puntaje | recall CONDITION | peso elegido |
|---|---|---|---|---|---|---|---|
| logreg_lex_syn1.0 | 1.0 | 0.723 | 0.608 | 0.641 | 0.666 | 0.51 |  |
| logreg_lex_syn0.3 | 0.3 | 0.722 | 0.602 | 0.633 | 0.662 | 0.57 |  |
| logreg_lex_syn0.0 | 0.0 | 0.721 | 0.596 | 0.625 | 0.658 | 0.59 | sí |
| mlp_lex_syn1.0 | 1.0 | 0.719 | 0.593 | 0.619 | 0.656 | 0.50 | sí |
| mlpreg_wd1e-3_syn1.0 | 1.0 | 0.712 | 0.592 | 0.618 | 0.652 | 0.47 | sí |
| mlpreg_wd1e-4_syn1.0 | 1.0 | 0.709 | 0.594 | 0.623 | 0.652 | 0.46 | sí |
| widedeep_h128_d0.3_syn1.0 | 1.0 | 0.708 | 0.589 | 0.617 | 0.648 | 0.46 | sí |
| widedeep_h64_d0.3_syn1.0 | 1.0 | 0.701 | 0.591 | 0.619 | 0.646 | 0.44 |  |
| mlp_lex_syn0.3 | 0.3 | 0.714 | 0.577 | 0.601 | 0.645 | 0.54 |  |
| widedeep_h128_d0.5_syn1.0 | 1.0 | 0.701 | 0.589 | 0.617 | 0.645 | 0.43 |  |
| widedeep_h64_d0.5_syn1.0 | 1.0 | 0.700 | 0.589 | 0.615 | 0.645 | 0.45 |  |
| mlp_lex_syn0.0 | 0.0 | 0.707 | 0.579 | 0.602 | 0.643 | 0.56 |  |
| widedeep_h64_d0.3_syn0.3 | 0.3 | 0.700 | 0.577 | 0.604 | 0.638 | 0.53 | sí |
| widedeep_h64_d0.5_syn0.0 | 0.0 | 0.701 | 0.573 | 0.605 | 0.637 | 0.57 | sí |
| widedeep_h64_d0.5_syn0.3 | 0.3 | 0.700 | 0.574 | 0.603 | 0.637 | 0.54 |  |
| widedeep_h128_d0.5_syn0.3 | 0.3 | 0.700 | 0.573 | 0.603 | 0.636 | 0.51 | sí |
| mlpreg_wd1e-3_syn0.3 | 0.3 | 0.694 | 0.576 | 0.606 | 0.635 | 0.55 |  |
| widedeep_h64_d0.3_syn0.0 | 0.0 | 0.696 | 0.573 | 0.604 | 0.635 | 0.55 |  |
| widedeep_h128_d0.3_syn0.0 | 0.0 | 0.700 | 0.569 | 0.599 | 0.635 | 0.56 |  |
| mlpreg_wd1e-4_syn0.3 | 0.3 | 0.695 | 0.573 | 0.602 | 0.634 | 0.59 |  |
| widedeep_h128_d0.5_syn0.0 | 0.0 | 0.695 | 0.572 | 0.603 | 0.633 | 0.55 |  |
| widedeep_h128_d0.3_syn0.3 | 0.3 | 0.697 | 0.569 | 0.596 | 0.633 | 0.50 |  |
| mlpreg_wd1e-4_syn0.0 | 0.0 | 0.632 | 0.486 | 0.497 | 0.559 | 0.65 |  |
| mlpreg_wd1e-3_syn0.0 | 0.0 | 0.619 | 0.496 | 0.507 | 0.557 | 0.63 |  |

Puntaje = promedio del F1 macro de validación cruzada y del F1 macro con dominio excluido (5 dominios). Peso de los sintéticos: el menor cuyo puntaje queda a ≤ 0.01 del mejor de su arquitectura. Pesos elegidos: {'logreg_lex': 0.0, 'mlp_lex': 1.0, 'widedeep_h64_d0.3': 0.3, 'widedeep_h64_d0.5': 0.0, 'widedeep_h128_d0.3': 1.0, 'widedeep_h128_d0.5': 0.3, 'mlpreg_wd1e-4': 1.0, 'mlpreg_wd1e-3': 1.0}.

## Auditoría de etiquetas (aclaración 12 y 5 cambios del dueño)

| de | a | oraciones |
|---|---|---|
| CONDITION | OTHER | 1 |
| CONDITION | RULE | 3 |
| EXCEPTION | OTHER | 1 |

Cambio neto por clase: {'CONDITION': -4, 'OTHER': 2, 'RULE': 3, 'EXCEPTION': -1}. Los nodos de decisión de un flujo se etiquetan CONDITION desde el etiquetado del lote nuevo (aclaración 12). Los archivos de Claude no se reescriben: la auditoría se aplica al construir el dataset.

## Filtro por fragmento

Un fragmento va a Gemini si al menos una oración no es ruido ni OTHER con p ≥ umbral; se omite solo si todas lo son. El umbral parte de 0.8 y sube de 0.05 en 0.05 hasta que la fuga sea ≤ 2 %. Fuga = fragmentos con una oración útil etiquetada que se omitirían, entre los fragmentos con alguna.

| umbral | fuga | fragmentos con oración útil perdidos | fragmentos omitidos | % omitido |
|---|---|---|---|---|
| 0.80 | 0.18 % | 2/1125 | 179/2210 | 8.1 % |

Umbral elegido: **0.80**. Las oraciones etiquetadas usan la probabilidad fuera de muestra del ensamble; las demás, la del modelo final (no las vio). Con `ingest_corpus.py --classify` sobre todos los documentos se omite 10.8 % de los fragmentos, pero en los de entrenamiento el modelo final ya vio sus oraciones etiquetadas: las cifras honestas son las de los documentos de prueba (TecNM cap. 12: 0 % omitido; SAT, fuera de dominio: ≈ 2 %). El ahorro es modesto porque casi todo fragmento mezcla alguna oración útil.

## Pruebas (etiquetas de Claude; la revisión humana a ciegas sigue pendiente)

| prueba | oraciones | F1 macro (clases presentes) | exactitud | recall RULE | recall CONDITION | recall PROCESS | recall EXCEPTION | recall OTHER |
|---|---|---|---|---|---|---|---|---|
| test_in | 80 | 0.664 | 0.675 | 0.69 | 0.83 | 0.68 | - | 0.60 |
| test_out | 100 | 0.420 | 0.410 | 0.33 | 0.71 | 0.64 | 0.17 | 0.50 |

## Atención sobre tokens (resultado negativo)

La mejor cabeza con atención (`attn_lex_syn1.0`) quedó en el último lugar entre las redes con banderas (F1 macro CV 0.596 y 0.475 con dominio excluido en la primera ronda, contra 0.714 y 0.609 del MLP). Sus pesos son casi uniformes: la palabra más atendida recibe en promedio 0.076 de los pesos, contra 0.049 que le tocaría con pesos iguales (20 ejemplos de EXCEPTION y CONDITION). La explicación probable es que los estados por token de e5 ya llevan el contexto de toda la oración, así que promediarlos con pesos iguales pierde poco y aprender pesos no aporta. Es un resultado negativo: no se usa.

## Sintéticos

Un clasificador sencillo separa oraciones reales de sintéticas con AUC ≈ 0.99 (primera ronda, `lexical_attention.md`): son fáciles de reconocer y no se confunden con texto real. Peso elegido por el criterio del dueño (puntaje; empate a ≤ 0.01 → el menor): MLP 1.0; LR + banderas 0 (sus tres pesos quedan a 0.008). El MLP regularizado sin sintéticos (peso 0) se desploma (puntaje 0.56 contra 0.65 con peso 1): sin los sintéticos de EXCEPTION y CONDITION esa red pequeña no aprende esas clases dentro de la paciencia del entrenamiento.

## Metas de DECISIONS §12

- F1 macro ≥ 0.75 en dominio: **no se cumple** (validación cruzada 0.730; prueba en dominio 0.664 con etiquetas de Claude).
- Fuera de dominio no más de ~10 puntos abajo: **no se cumple** (prueba SAT 0.420, 24 puntos por debajo de la prueba en dominio). En SAT, EXCEPTION y RULE son las clases que más se pierden; la revisión humana dirá cuánto de esto es del modelo y cuánto de las etiquetas de Claude.

## Advertencias

- Las banderas léxicas reproducen parte del criterio con que Claude etiquetó (palabras como «salvo», «siempre que»). Por eso el F1 en validación cruzada sobre etiquetas de Claude sobrestima: la medida independiente es la prueba revisada a mano (0 de 180 etiquetas revisadas hasta hoy) y la referencia de Gemini Flash (pendiente).
- Los pliegues sin fuga (casi duplicados con coseno ≥ 0.95) quedan desbalanceados: un grupo de 1,158 oraciones (34 % de las reales, encadenado entre leyes, NOM y reglamentos UNAM) cae entero en el pliegue 0 (1,271 oraciones; los otros, ≈ 530). Subir el umbral de casi duplicado a 0.96 equilibra los pliegues pero deja fuga (2.3 % de las filas con vecino en otro pliegue; 5.5 % con 0.97): se mantuvo 0.95.
- Hipótesis sin probar sobre por qué las redes no superan a LR: los 384 valores de e5 normalizado son pequeños frente a las banderas 0/1 y la red aprende lento; escalar la entrada (por ejemplo × √384) o estandarizar podría ayudar. No se corrió porque queda fuera de la lista de candidatos acordada.
- El filtro de OTHER por fragmento omite poco (≈ 8 %): el ahorro de llamadas a Gemini es chico con este umbral.

