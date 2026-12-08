# Sinapsia: reporte final

Fecha de corte: 8 de diciembre de 2026. Las decisiones están en `docs/DECISIONS.md` (manda sobre este reporte); los números salen de los reportes citados en cada sección.

## 1. Problema y qué se construyó

Los documentos normativos y operativos (reglamentos, normas, guías de trámites) esconden sus reglas en párrafos largos. Sinapsia lee un PDF o texto pegado y arma un **grafo de conocimiento explorable**: reglas, condiciones, procesos, excepciones y entidades, con sus relaciones y, para cada una, la **evidencia** (cita textual, documento y página). Se puede preguntar en lenguaje natural y la respuesta cita la página, o dice «No encontré evidencia» en vez de inventar.

Debe generalizar a cualquier dominio. Por eso la prueba tiene una parte **fuera de dominio** (trámites aduanales y fiscales) que nunca entró al entrenamiento.

Piezas: backend FastAPI (SQLite + ChromaDB), una **red neuronal propia** (MLP en PyTorch sobre embeddings e5) que clasifica oraciones, Gemini para extraer nodos y relaciones, y una app Android (Kotlin + Compose) con el grafo en Cytoscape.js.

## 2. Arquitectura

```
PDF / texto → limpieza → oraciones y fragmentos → embeddings e5 → red neuronal (5 clases)
   → filtro por fragmento (umbral 0.80) → Gemini extrae nodos y relaciones por fragmento
   → motor: verifica la cita, valida tipos, fusiona nodos, segunda pasada entre fragmentos,
            paso de condiciones → SQLite + ChromaDB → API → app
```

- **Clases de oración:** RULE, CONDITION, PROCESS, EXCEPTION, OTHER. **Relaciones:** REQUIRES, CONSTRAINS, TRIGGERS, EXCEPTION_TO, INVOLVES, PART_OF, PRECEDES, con una tabla de combinaciones válidas.
- **Reglas del motor:** toda salida del modelo se valida con Pydantic; todo entra como `PROPOSED` (la persona acepta o rechaza); la similitud semántica nunca crea una relación por sí sola; una relación sin cita verificada contra el fragmento (similitud ≥ 0.9) se descarta; la confianza la calcula el motor desde la evidencia, no el modelo.
- **Gemini:** todas las llamadas pasan por una caché en disco (versionada, 1.2 MB, plan B de la demo) y un límite de solicitudes por minuto. El desarrollo usa Flash-Lite; Flash (20 solicitudes al día gratis) se reserva para referencias y la demo.
- **API congelada como v1** (`docs/API_CONTRACT.md`): documentos, jobs, grafo, nodos, impacto, relaciones (aceptar/rechazar) y `/ask`.

## 3. Dataset

- **Fuentes:** 34 PDFs oficiales de dominios `academic`, `legal`, `commerce`, `administrative` y `standards` (normas de salud y seguridad laboral). Lista en `backend/data/sources.yaml`.
- **Etiquetado por destilación:** el maestro es **Claude por lotes de 100** (Gemini Flash gratis solo permite 20 llamadas al día). La guía de etiquetado se validó contra Flash: 95.7 % de acuerdo en 70 oraciones (kappa 0.94); en 350 oraciones etiquetadas por Flash antes del cambio de plan, 86.6 %.
- **Entrenamiento:** 4,716 filas (3,393 reales + sintéticas generadas con Flash-Lite y filtradas por consistencia). Los sintéticos se distinguen de los reales con AUC 0.99; por eso las métricas se miden solo con oraciones reales.
- **Limpieza:** 1,247 copias quitadas antes de muestrear (684 textos repetidos) y 8 oraciones de train quitadas por estar en la prueba. Validación cruzada sin fuga por documento (`StratifiedGroupKFold`).
- **Prueba (180 oraciones):** 80 en dominio (TecNM, capítulo 12, residencia profesional) y 100 fuera de dominio (SAT, Carta Porte). **Verdad de la prueba: revisión humana a ciegas del dueño** (`backend/data/review/REVISION_MANUAL.md`). Está prohibido generar sintéticos o entrenar con logística, transporte o fiscal.

## 4. Red neuronal

### 4.1. Evolución

| Versión | Entrada | F1 macro CV | F1 macro dominio excluido (5) | Prueba en dominio / fuera (vs. humano) |
|---|---|---|---|---|
| v1 (día 3) | e5-small (384) + 17 banderas léxicas | 0.730 | 0.595 | 0.539 / 0.400 |
| **v2 (día 7, en uso)** | e5-large (1,024) + 17 banderas | 0.782 | 0.658 | **0.548 / 0.512** |

v2 es un ensamble de 3 semillas (MLP con banderas, MLP regularizado y regresión logística con peso 0.3), 1,041 dimensiones de entrada. Filtro por fragmento con umbral 0.80: **0 de 1,137 fragmentos con oración útil se pierden** (fuga 0.00 %) y se omite el 13.7 % de los fragmentos (302 de 2,210). Cuesta 125 ms por oración en CPU contra 14.5 ms de v1: sirve para ingestar documentos, no para uso interactivo oración por oración.

### 4.2. Resultados negativos (documentados a propósito)

- **Atención sobre tokens** (día 3): no ayudó.
- **Ampliar el dataset** no subió el F1 con dominio excluido en los 4 dominios originales (0.622 contra 0.637).
- **Día 8, ronda A** (`reports/day8/RESULTS.md`): estandarizar la entrada (−0.051), agregar la oración anterior y la siguiente (−0.019) y sesgos por clase con búsqueda anidada (+0.002) no pasan el criterio de +0.02 sobre el puntaje de selección.
- **Día 8, ronda B:** el dueño etiquetó a ciegas 150 oraciones de train (60 candidatas CONDITION y 90 en fronteras). Difiere de Claude en 56 (37 %; kappa 0.50). Con esas correcciones el puntaje sube +0.003: no pasa y no se construye una v3. Las correcciones quedan aplicadas al dataset.
- **Criterio de selección** (fijado antes de medir): puntaje = promedio del F1 macro de CV y del F1 con dominio excluido de 5, mismas particiones, semillas 42-44, solo oraciones reales; un cambio entra solo con ≥ +0.02 y fuga del filtro ≤ 2 %. **La prueba nunca se usó para elegir.**

### 4.3. Contra la revisión humana (180 oraciones)

| Prueba | Red v2 | LR + banderas | Claude (maestro) | Gemini Flash |
|---|---|---|---|---|
| En dominio (80), F1 macro | 0.548 | 0.559 | 0.664 | 0.666 |
| Fuera de dominio (100), F1 macro | 0.512 | 0.385 | 0.824 | 0.740 |

Fuente: `backend/reports/final/RESULTS.md` (con matrices de confusión y F1 por clase).

Lectura honesta:

- **No se cumple la meta de DECISIONS §12** (F1 macro ≥ 0.75 en dominio): 0.548. La meta de «fuera de dominio no más de ~10 puntos abajo» sale cumplida (4 puntos), pero solo porque el resultado en dominio es bajo.
- En dominio la regresión logística con banderas (0.559) queda por encima de la red; con 80 oraciones la diferencia no es significativa, pero no hay evidencia de que la red gane ahí. Fuera de dominio la red sí gana a la logística (+0.127).
- **La red no supera a Claude ni a Gemini Flash** (Flash 0.666 / 0.740). Su ventaja es práctica: corre local, sin red, sin costo y sin cuota; y filtra fragmentos antes de gastar llamadas.
- **CONDITION es la clase más débil** (F1 0.296 en dominio, 0.205 fuera). El diagnóstico es que el techo lo marcan las etiquetas (el maestro mismo saca 0.664 contra el humano), no la cabeza del modelo.
- Claude como maestro y Claude como evaluador no son independientes; por eso la verdad es la revisión humana y no la de Claude (contra la de Claude, v2 sacaba 0.617 / 0.507).

## 5. Extracción y grafo

Documento de la demo: `tecnm_cap12_residencia` (13 páginas, 86 oraciones, 18 fragmentos, ninguno omitido por el filtro). Con Flash-Lite y caché: **74 nodos y 52 relaciones** (reporte `reports/day4/e2e_tecnm_cap12_residencia.md`).

- **Verificación de citas:** de 73 relaciones propuestas por el modelo en la extracción, 8 (11 %) se descartaron por cita inexistente; 6 por tipo no permitido. Ninguna relación sin cita llega al grafo.
- **Segunda pasada entre fragmentos:** 60 pares propuestos, 6 relacionados según el modelo, 5 relaciones creadas.
- **Paso de condiciones** (nuevo en el día 8): relaciona CONDITION aislados con los nodos de su fragmento; +4 relaciones con cita verificada (3 `REQUIRES`, 1 `TRIGGERS`).
- **Limitación conocida:** con Flash-Lite el 83 % de las relaciones del capítulo 12 son `INVOLVES` (el modelo ignora la guía del prompt que la reserva para actores que ejecutan algo) y **10 de 12 condiciones quedan sin relación**; son requisitos autocontenidos («tener aprobado el 80 % de créditos») sin un nodo al que la ontología permita unirlas. Se hicieron 2 iteraciones (tope acordado) y no se llegó a la meta de INVOLVES < 50 %. **No se probó la extracción con Flash completo**: el 8 de diciembre devolvió HTTP 503 y luego agotó la cuota diaria (429).
- **Preguntas** (`reports/day5/ask_test.md`): 7 de 8 con evidencia y cita verificada; la que no tiene respuesta en el documento contesta «No encontré evidencia…» a propósito. En la app se verificó de punta a punta la pregunta «duración de la residencia» con su cita (p. 2).

## 6. App Android

Kotlin + Compose + Retrofit + Material 3, tema sobrio índigo/gris (claro y oscuro). Pantallas: documentos (estado por ícono y texto), procesamiento con barra de avance, grafo (WebView con Cytoscape.js empaquetado, nodos dimensionados por conexiones, relaciones en español, leyenda de estados), detalle con evidencias y aceptar/rechazar, y preguntas con citas. Modo demo sin backend en Ajustes.

**Verificado en el emulador contra el backend real (8 de diciembre):** lista de documentos, grafo, detalle de un nodo, aceptar una relación (PATCH 200 y se ve verde y sólida en el grafo), pregunta con respuesta citada, y todo en modo oscuro. Capturas en `backend/reports/day8/app/`. **Falta:** probar el APK en un celular real en la misma red Wi-Fi.

## 7. Qué se puede y no se puede afirmar

| Se puede afirmar | No se puede afirmar |
|---|---|
| El flujo completo funciona de punta a punta, con evidencia verificada en cada relación y respuestas que citan o declinan. | Que la red clasifica bien: F1 macro 0.548 / 0.512 contra humano, por debajo de la meta (0.75). |
| La red es propia, reproducible y evaluada con criterio fijado de antemano, con resultados negativos documentados. | Que la red supera a un LLM: Claude y Flash sacan más en la misma prueba. |
| El filtro por fragmento no pierde fragmentos útiles (fuga 0.00 %) y ahorra el 13.7 % de las llamadas. | Que el grafo del capítulo 12 es rico en tipos de relación: 83 % son `INVOLVES` con Flash-Lite. |
| La app se ve y funciona en claro y oscuro contra el backend real (emulador). | Que se probó en un celular real ni con Flash completo en la extracción. |

## 8. Pendientes y mejoras futuras

1. Probar la extracción de la demo con Gemini Flash cuando haya cuota: `GEMINI_MODEL=gemini-3.5-flash python scripts/day4_e2e.py --source tecnm_cap12_residencia` (≈ 8 de las 20 solicitudes diarias; la caché distingue por modelo).
2. Ensayo de la demo en un celular real (`docs/DEMO.md`).
3. Partir los ~12 fragmentos de más de 512 tokens (hoy se truncan al calcular su embedding). Se dejó fuera porque cambia los `id` de los fragmentos e invalida la caché de extracción.
4. Más etiquetas humanas de train (cientos, no 150) si se quiere mover la clase CONDITION.
5. Aprobación formal de la API congelada y etiqueta `v1.0` (decide el dueño).
