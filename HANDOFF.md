# Sinapsia: guía de relevo

> Para quien continúe el proyecto (persona o Claude Code).
> Léelo junto con `CLAUDE.md` y `docs/DECISIONS.md`. **DECISIONS.md manda** sobre cualquier otro documento.
> Los resultados detallados están en `backend/reports/day3/RESULTS.md`.

---

## 1. Qué es

App Android + backend en FastAPI que lee documentos (PDF o texto pegado), clasifica cada oración con una **red neuronal propia**, extrae reglas, condiciones, procesos, entidades y excepciones con **Gemini**, y arma un **grafo de conocimiento** con evidencia (cita, documento y página) que se puede explorar y consultar con preguntas.

Plan de 7 días (ver `docs/ROADMAP.md`). **Días 1 a 3 terminados. Faltan los días 4 a 7.**

---

## 2. Estado actual

### Hecho

- **Ingesta (día 1):** fuentes oficiales descargadas con `download_sources.py` (lista en `backend/data/sources.yaml`). La limpieza quita encabezados repetidos, notas de reforma y guiones de corte. La segmentación respeta abreviaturas y une cada inciso con su introducción. También hay filtro de ruido, deduplicación y metadatos (`section_ref`, `section_title`, `list_intro`).
- **Dataset (día 2):**
  - Etiquetado por destilación. **El maestro es Claude**: Gemini Flash gratis solo da 20 llamadas al día.
  - Sintéticos generados con Gemini Flash-Lite y filtrados por consistencia.
  - Validación cruzada sin fuga (StratifiedGroupKFold).
  - Prueba de 180 oraciones: 80 en dominio (TecNM cap. 12, residencia) y 100 fuera de dominio (SAT Carta Porte).
- **Embeddings:** `intfloat/multilingual-e5-small`. Las oraciones están en `storage/embeddings/` y los fragmentos en ChromaDB. Ambos están fuera de git y se regeneran con los scripts `build_*`.
- **Red neuronal (día 3):**
  - **Arquitectura:** MLP sobre e5-small (384) más 17 banderas léxicas, con sintéticos a peso 1. Es el clasificador del sistema por requisito de la materia.
  - **Baseline:** la regresión logística con banderas queda solo como referencia.
  - **Resultados:**
    - F1 macro: 0.73 en validación cruzada y ~0.60 con dominio excluido.
    - En la prueba: 0.66 en dominio y 0.42 fuera de dominio. Esta prueba está medida contra las etiquetas de Claude.
  - **Resultados negativos documentados:** la atención sobre tokens no ayudó, y los sintéticos se distinguen de los reales con AUC 0.99.
  - **Filtro por fragmento:** umbral 0.80, fuga de 0.18 % y ahorro de ~8 % de llamadas. Un fragmento se omite solo si todas sus oraciones son ruido u OTHER con probabilidad ≥ 0.80. Si pasa, va completo a Gemini.

### Problemas abiertos

1. **Caída fuera de dominio** (0.66 → 0.42). Causa probable: la prueba del SAT es un FAQ en segunda persona ("Si transportas…, no estás obligado…"), un género que no existe en train.
2. **La prueba no tiene revisión humana**, así que hoy no hay una medida independiente. Además, las banderas léxicas reproducen parte del criterio de etiquetado.
3. **CONDITION sigue débil** (recall ~0.51). El dominio `standards` (NOMs) es el más difícil.
4. Hay 12 fragmentos de más de 512 tokens que se truncan al generar su embedding.
5. Un pliegue de la validación cruzada es mucho más grande que los demás (1,271 oraciones contra ~530) por un grupo de casi duplicados.

---

## 3. Arranque para un compañero nuevo

```powershell
git clone https://github.com/ExportDark/Sinapsia
cd Sinapsia\backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
copy .env.example .env      # y pon tu GEMINI_API_KEY
python scripts\download_sources.py
python scripts\ingest_corpus.py
python scripts\build_embeddings.py
pytest
```

Si PowerShell bloquea la activación: `Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass`.

**API key de Gemini:** pídele una a ExportDark. Nunca la subas al repo, ni a chats de grupo, ni en capturas. La cuota es **por proyecto y compartida**:
- **Flash (`gemini-3.5-flash`): 20 llamadas al día.** Resérvalas para la demo y la corrida final.
- **Flash-Lite (`gemini-3.5-flash-lite`):** úsalo para todo el desarrollo.
- Todas las respuestas quedan en caché: reprocesar no gasta cuota.

---

## 4. Reglas de trabajo

- **$0:** sin facturación. Nada que requiera pago.
- **DECISIONS.md manda.** Si cambias una decisión, actualízala ahí primero, en el mismo PR.
- **Ramas y PR:** trabaja en `feature/...` y abre un pull request; ExportDark revisa. Usa Conventional Commits, y `ruff` y `pytest` deben pasar (el CI lo verifica).
- **Datos prohibidos en train:** nada fiscal, de logística o de transporte. Es el dominio reservado para la prueba fuera de dominio.
- **Procesos largos** (descargas, embeddings, entrenamiento): lánzalos en una ventana nueva de PowerShell (`Start-Process`), no como tarea en segundo plano de Claude Code.
- **Con Claude Code:** pega los prompts de abajo en **Plan mode** (`Shift+Tab`) y con `/model opusplan`.

---

## 5. Tareas pendientes, en orden

Cada tarea trae un prompt listo para pegar en Claude Code. Las tareas **A** y **E** pueden avanzar en paralelo con las demás.

### A. Revisión de la prueba (prioridad alta)

**Opción preferida (humana, unos 45 min):** etiquetar las 180 oraciones a ciegas siguiendo `backend/data/review/REVIEW_GUIDE.md`:

```powershell
cd backend
.\.venv\Scripts\python.exe scripts\review_cli.py
```

Teclas: 1 RULE · 2 CONDITION · 3 PROCESS · 4 EXCEPTION · 5 OTHER · n nota · u deshacer · q salir. Guarda solo y se puede retomar.

**Si nadie puede hacerla, prompt para Claude Code:**

```
Revisión de la prueba sin humano:
1. Corre scripts/build_dataset.py flash-test y luego build (1–2 llamadas a Flash), para tener la referencia de Gemini en las 180 oraciones.
2. Etiqueta tú, a ciegas y con REVIEW_GUIDE.md, las 180 filas de test_review.csv, sin ver ninguna etiqueta previa.
3. Gold: donde tu etiqueta a ciegas y la de Flash coinciden, esa; donde no, adjudica con la guía y marca adjudicated=true.
4. Crea scripts/evaluate_test.py (todavía no existe): carga trained_models/classifier_v1.pt (SentenceClassifier), evalúa test_in y test_out contra ese gold y reporta F1 macro y recall por clase (la evaluación con etiquetas de Claude ya está en scripts/day3_report.py). Reporta también el acuerdo entre tu etiqueta a ciegas y Flash.
5. Documenta en RESULTS.md que no hubo revisión humana, cómo se armó el gold y su limitación.
Commit y push.
```

### B. Mejorar la red (opcional; máximo medio día)

```
Objetivo: subir el F1 de la red, sobre todo fuera de dominio. Límite: medio día. Evalúa todo con los mismos pliegues sin fuga, dominio excluido y la prueba, con 3 semillas.

Escalera de experimentos; cada paso parte del mejor anterior:
1. Escalado: estandariza la entrada (StandardScaler ajustado solo con el entrenamiento de cada pliegue) para MLP y Wide & Deep.
2. Contexto: agrega como entrada los embeddings de la oración anterior y la siguiente (ceros si no hay) y el de section_title. Prueba con y sin.
3. Encoder congelado más grande: recalcula embeddings con intfloat/multilingual-e5-base y con intfloat/multilingual-e5-large (mismos prefijos, normalizados; si tarda, en una ventana nueva). Compáralos con la misma cabeza.
4. Ajuste fino: con el mejor encoder que quepa en CPU, entrena encoder + nuestra cabeza de punta a punta (lr 2e-5 para el encoder y 1e-3 para la cabeza, 3–4 épocas, max_len 128, pesos por clase, early stopping). Pruébalo primero en 1 pliegue y, si tarda más de ~20 min, detente y reporta el tiempo.
5. Género textual: propón 2 o 3 FAQs oficiales de dominios permitidos (nada fiscal ni de logística o transporte; p. ej. PROFECO, CONDUSEF o IMSS) y sintéticos en formato pregunta-respuesta y segunda persona. Muestra las URLs verificadas y detente antes de descargar.

Para cada paso reporta: F1 CV, F1 con dominio excluido, F1 de prueba en y fuera de dominio, recall de CONDITION y EXCEPTION, y tiempo de inferencia por oración. Recomienda una configuración (debe seguir siendo red neuronal propia). No reentrenes el modelo final ni toques el pipeline sin aprobación. Commit y push por etapas.
```

### C. Día 4: extracción y motor de conocimiento

```
Día 4: extracción y motor de conocimiento (DECISIONS §5–§7). Usa Lite con caché para el desarrollo; Flash solo para la corrida final de los documentos de la demo.
1. Parte los fragmentos de más de 512 tokens (hay ~12) y regenera sus embeddings.
2. Tarea extract_chunk en GeminiProvider. Entrada: el fragmento completo más la clase predicha de cada oración como pista. Salida JSON validada con Pydantic: elements [{id, type, name, description, attributes}] y relations [{source, target, type, explanation, evidence}]. Usa la ontología y los tipos permitidos del §6 (incluido PRECEDES). Manda varios fragmentos por llamada para ahorrar cuota.
3. Motor (§7): verificación de evidencia con rapidfuzz ≥ 0.9 sobre texto normalizado; validación de tipos; fusión de nodos (mismo tipo y nombre normalizado igual o coseno ≥ 0.92); todo entra como PROPOSED. Tablas SQLite de nodos, relaciones, evidencias y aliases según DATA_MODEL.
4. Segunda pasada entre fragmentos (relate_pair): pares de nodos de fragmentos distintos con coseno ≥ 0.80, top-k por nodo y tope total de pares, en lotes por llamada.
5. Jobs: POST /documents y POST /documents/text crean un job asíncrono (BackgroundTasks) con estado y avance; GET /jobs/{id}. El pipeline usa el filtro por fragmento (sent_to_llm).
6. Prueba de punta a punta con tecnm_cap12_residencia usando Lite. Reporta nodos y relaciones por tipo, % de relaciones descartadas por cita inexistente, llamadas usadas y 10 relaciones de ejemplo con su cita, en reports/day4/.
Tests con mocks (sin red ni API key). Commit y push por etapas.
```

### D. Día 5: consultas y cierre del backend

```
Día 5: consultas y cierre del backend (DECISIONS §8 y §10).
1. POST /ask: embedding de "query: <pregunta>" → top-k fragmentos de ChromaDB + nodos vinculados y sus vecinos a 1 salto → answer_question en Gemini, solo con ese contexto y con citas [documento, p. N]. Si no hay evidencia, debe decirlo. Con caché.
2. Endpoints:
   - GET /graph?document_id=, en formato Cytoscape (nodes y edges con tipo y estado);
   - GET /nodes/{id};
   - GET /nodes/{id}/impact (BFS con profundidad configurable);
   - GET /relations/{id};
   - PATCH /relations/{id} (ACCEPTED o REJECTED);
   - GET /documents y GET /documents/{id}.
3. Actualiza docs/API_CONTRACT.md con ejemplos reales y congela la API como v1. A partir de aquí, cualquier cambio solo entra por un PR que actualice el contrato.
4. CORS y host 0.0.0.0 configurables, para que el celular acceda por la red local. Documenta cómo encontrar la IP de la PC en Windows.
5. Prueba con 5 preguntas sobre la residencia y 3 sobre otros documentos; guarda respuestas y citas en reports/day5/.
Tests con mocks. Commit y push.
```

### E. App Android (puede empezar ya, en paralelo)

```
App Android de Sinapsia (DECISIONS §11) en android/Sinapsia, contra docs/API_CONTRACT.md. Kotlin + Jetpack Compose + Retrofit + Material 3.
1. Proyecto Gradle (minSdk 26). La URL del backend se configura en una pantalla de ajustes (por defecto http://10.0.2.2:8000 para el emulador). Permite HTTP en la red local con un network security config.
2. Pantallas:
   - Documentos: lista, subir PDF con el selector del sistema y pegar texto.
   - Procesamiento: consulta periódica a /jobs/{id} con barra de avance.
   - Grafo: WebView con Cytoscape.js empaquetado en assets (sin CDN), con datos de /graph y colores por tipo de nodo. Al tocar un nodo, un puente JS→Kotlin abre Detalle.
   - Detalle: atributos, evidencias con documento y página, y relaciones con botones Aceptar/Rechazar (PATCH).
   - Preguntas: chat contra /ask que muestra las citas.
3. Mientras el backend no esté listo, usa un modo demo con respuestas JSON de ejemplo tomadas de API_CONTRACT.md (interruptor en ajustes).
4. Errores visibles (sin conexión, job con error) y todos los textos en español.
5. Compila con gradlew assembleDebug y explica cómo instalar el APK en un celular.
Trabaja en la rama feature/android y abre un PR.
```

### F. Día 7: integración y entrega

```
Día 7: integración y entrega.
1. Demo completa en el celular contra el backend en la PC: subir el capítulo de residencia, ver el grafo, revisar 3 relaciones y hacer 3 preguntas; después, un documento del SAT para mostrar la generalización. Usa Flash solo en esta corrida y deja todo en caché.
2. docs/DEMO.md: guion paso a paso, con un plan B si falla la red (respuestas desde la caché).
3. reports/FINAL_REPORT.md en español: problema, arquitectura, dataset (fuentes, destilación, sintéticos, limpieza), red neuronal (experimentos, resultados y resultados negativos como la atención), métricas en y fuera de dominio, limitaciones y trabajo futuro.
4. Actualiza el README con el estado final. Commit, push y etiqueta v1.0.
```

---

## 6. Documentos clave

| Archivo | Para qué |
|---|---|
| `CLAUDE.md` | Comandos y convenciones (Claude Code lo lee solo) |
| `docs/DECISIONS.md` | Todas las decisiones; manda sobre lo demás |
| `docs/PRODUCT_SPEC.md` | Especificación original |
| `docs/ROADMAP.md` | Plan de 7 días con casillas |
| `docs/DATA_MODEL.md` / `docs/API_CONTRACT.md` | Datos y API |
| `backend/reports/day3/RESULTS.md` | Resultados de la red |
| `backend/data/review/REVIEW_GUIDE.md` | Guía de etiquetado (las 5 clases y sus reglas) |
