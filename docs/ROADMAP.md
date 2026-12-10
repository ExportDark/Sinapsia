# Roadmap (7 días)

> Fuente: `DECISIONS.md` §13. Marca las casillas al cerrar cada tarea.

## Día 1 — Base
- [x] Docs: `ARCHITECTURE`, `DATA_MODEL`, `API_CONTRACT`, `ROADMAP`; huecos resueltos en DECISIONS §15
- [x] `CLAUDE.md`
- [x] Esqueleto del backend: FastAPI + `/health`, `core/config.py`, `requirements.txt`, `.env.example`, `.gitignore`, test de `/health`
- [x] `backend/.env` con `GEMINI_API_KEY` (la pone el usuario)
- [x] Descarga y verificación de fuentes (DECISIONS §9; si una URL falla, preguntar) — las 3 fuentes con 404 (`tecnm_cap14_titulacion`, `profeco_mp610`, `fonacot_supervision_operaciones`) se quitaron y se añadieron 2 (`tecnm_cap20_investigacion`, `profeco_acuerdo_nacional_consumidores`)
- [x] Filtro de ruido `is_noise` (marca sin borrar), prefijo de artículo → `section_ref`, `section_title`, guiones con `wordfreq`, encabezados con prefijo repetido (DECISIONS §2)
- [x] Ingesta: PyMuPDF con página, limpieza (encabezados/pies, nº de página, notas de reforma, guiones)
- [x] Segmentación en oraciones (abreviaturas, listas, `section_ref`) y chunks (800–1,200 car., solape de 1 oración)
- [x] SQLite: modelos SQLAlchemy y `create_all` (`documents`, `sentences`, `chunks`; el resto de tablas llega con su día)

## Día 2 — Dataset
- [x] `LLMProvider` + `GeminiProvider` (salida JSON validada, backoff, RPM, caché en disco) — modelo `gemini-3.5-flash-lite` (el `2.5-flash` ya no admite cuentas nuevas)
- [x] Piloto de etiquetado: 100 oraciones, Gemini vs. segundo anotador → acuerdo 80 %, kappa 0.726 (`data/pilot/comparison.md`)
- [x] Etiquetado con Claude como maestro, lotes de 100 (tope ~800 por dominio); validación Claude vs. Flash 95.7 % (≥ 90 %)
- [x] Sintéticos con Lite (1,445 candidatas, 1,323 conservadas, 15 sectores, sin logística/fiscal; ≥ 300 por clase en train; filtro de consistencia con Claude)
- [x] Selección de la prueba (80 de cap. 12 + 100 fuera de dominio) y CSV a ciegas para revisión del usuario (`data/review/test_review.csv`)
- [x] Reales minadas de EXCEPTION/CONDITION (`claude_mined`) y validación cruzada de 5 particiones en vez de val fijo
- [x] Referencia Flash para la prueba (`build_dataset.py flash-test`, 8 dic.): 180 oraciones etiquetadas; F1 macro contra la revisión humana 0.666 en dominio y 0.740 fuera
- [x] Herramienta de revisión en terminal (`scripts/review_cli.py`)
- [x] El usuario revisa 180 etiquetas (8 dic., en `backend/data/review/REVISION_MANUAL.md`; 27 difieren de la revisión de Claude)
- [x] Embeddings e5: oraciones a `.npy` y fragmentos a ChromaDB (`chunks`; `nodes` llega con el motor de conocimiento, día 4)

## Día 3 — Red neuronal
- [x] Folds sin fuga (grupos por ventana, introducción de lista y casi duplicados; `make_folds.py`)
- [x] MLP (384→256→128→5) y baseline de regresión logística; comparación de 8 configuraciones (CV + dominio excluido, 3 semillas): `reports/nn_cv.md`
- [x] Métricas por clase, F1 macro, matriz de confusión; recall y 10 errores de EXCEPTION/CONDITION: `reports/nn_report.md`, `reports/nn_errors.md`
- [x] Curva de aprendizaje (25/50/75/100 %)
- [x] En dominio vs. fuera de dominio
- [x] Comparación MLP vs. logística vs. Gemini (`reports/final/RESULTS.md`): red 0.548 / 0.512, LR 0.559 / 0.385, Claude 0.664 / 0.824, Flash 0.666 / 0.740 (en dominio / fuera); la red no supera a Flash
- [x] Reentrenamiento final de la primera ronda (`trained_models/mlp_final.pt`; las métricas salen de `mlp_eval.pt`); lo sustituye `classifier_v1.pt`
- [x] Auditoría ciega de etiquetas EXCEPTION/CONDITION: `reports/day3/label_audit.md` (el dueño decide los cambios)
- [x] Rasgos léxicos y red con atención sobre tokens: LR + banderas F1 macro 0.76 CV / 0.64 dominio excluido; la atención no supera: `reports/day3/lexical_attention.md`
- [x] Rumbo decidido por el dueño: la red neuronal es el clasificador (LR + banderas solo baseline); Wide & Deep, MLP regularizado y ensamble; DECISIONS §3 "Decisiones del día 3"
- [x] Fuentes nuevas con las URL verificadas y aprobadas: `standards` (4 NOM), UNAM (Reglamento General de Inscripciones y de Exámenes) y 2 manuales de procedimientos del INEGI
- [x] Aclaración 12 (nodos de decisión de flujo = CONDITION) en la guía, `REVIEW_GUIDE` y DECISIONS; auditoría `data/labels/audit_day3.jsonl`; muestreo estable; `build` conserva `human_label`
- [x] Etiquetar lo nuevo con Claude (lotes de 100) y reconstruir embeddings y pliegues (3,393 reales de 5 dominios; pruebas sin cambios)
- [x] Búsqueda Wide & Deep / MLP regularizado / ensamble sobre el dataset ampliado; peso de los sintéticos; F1 con dominio excluido con 4 (0.622) y con 5 dominios (0.595); recall de CONDITION 0.51. Ninguna variante nueva supera al MLP de la primera ronda
- [x] Filtro por fragmento: umbral 0.80 con fuga 0.18 % (8.1 % de fragmentos omitidos)
- [x] Modelo final `trained_models/classifier_v1.pt` con metadatos + baseline; `classify_document` integrado a la ingesta (`ingest_corpus.py --classify`); tests
- [x] `reports/day3/RESULTS.md` (metas de §12 no cumplidas: 0.664 en dominio, 0.420 fuera de dominio con etiquetas de Claude)

## Día 4 — Extracción y motor de conocimiento
- [x] Decisión: el fragmento que pasa el filtro va completo a Gemini, con la clase de cada oración como pista (DECISIONS §15.1)
- [x] Tablas `nodes`, `relations`, `evidences` y `jobs`
- [x] Extracción estructurada por chunk con atributos (`extract_chunk`, varios fragmentos por llamada)
- [x] Verificación de evidencia (rapidfuzz ≥ 0.9)
- [x] Validación de tipos y fusión de nodos (coseno ≥ 0.92 y compatibilidad léxica de los nombres, DECISIONS §7)
- [x] Segunda pasada entre chunks (coseno ≥ 0.80, top‑k, tope de pares)
- [x] Jobs asíncronos con estado y avance
- [x] `POST /documents`, `POST /documents/text`, `GET /jobs/{id}`
- [x] Prueba de punta a punta con `tecnm_cap12_residencia` y Lite (`python scripts/day4_e2e.py`): `reports/day4/e2e_tecnm_cap12_residencia.md`. 56 nodos y 25 relaciones (22 `INVOLVES`); 15.6 % de relaciones descartadas por cita inexistente. Pendiente de decidir: casi todas son `INVOLVES` y la confianza siempre sale 1.00. Las fusiones equivocadas ("Director(a) del Instituto" con "Director General del TecNM", "Jefe de Departamento" con "Asesor interno") se corrigieron con la compatibilidad léxica (DECISIONS §7); con ella el cap. 12 queda en 67 nodos y 39 relaciones
- [ ] Partir los ~12 fragmentos de más de 512 tokens (se truncan al generar su embedding)

## Día 5 — Consultas, cierre del backend, inicio de Android
- [x] RAG con referencias `[documento, p. N]` (citas verificadas; sin cita verificada, "sin evidencia")
- [x] Recorridos del grafo (`/nodes/{id}/impact`; dirección propuesta en DECISIONS §8, a validar)
- [x] Endpoints `/graph`, `/nodes`, `/relations` (+ PATCH), `/documents`, `/ask`
- [x] CORS configurable (`CORS_ORIGINS`) y acceso desde el celular documentado en `API_CONTRACT.md`
- [x] API congelada como v1 en `API_CONTRACT.md` (aprobada por el dueño el 8 dic.)
- [x] Prueba con 5 preguntas sobre la residencia y 3 sobre otros documentos: `reports/day5/ask_test.md` (7/8 con cita verificada; 1 "sin evidencia" correcto en la pregunta de qué pasa si no se acredita la residencia)
- [x] Proyecto Android: Retrofit, navegación, URL configurable

## Día 6 — App Android
- [x] Pantalla Documentos (subir PDF / pegar texto)
- [x] Pantalla Procesamiento (avance)
- [x] Pantalla Grafo (Cytoscape.js en WebView, asset local, puente JS → Kotlin)
- [x] Pantalla Detalle (evidencia, aceptar/rechazar)
- [x] Pantalla Preguntas (chat con referencias)
- [x] Ajustes (URL del backend, probar conexión) y modo demo sin backend
- [x] Probada en el emulador en modo demo (todas las pantallas)
- [x] Probada contra el backend real (8 dic., ver Día 8)

## Día 7 — Integración
- [ ] Pruebas en celular real
- [ ] Ensayo de la demo (TecNM cap. 12)
- [x] Ronda de mejora del clasificador (`classifier_v2.pt`, e5-large + etiquetas auditadas): F1 macro 0.548 en dominio y 0.512 fuera de dominio contra la revisión humana (v1: 0.539 / 0.400); metas de §12 no cumplidas; `reports/day7/RESULTS.md`
- [x] Fuga del filtro por fragmento con v2: 0.00 % con umbral 0.80 (13.7 % de fragmentos omitidos); `reports/day7/threshold.json`
- [x] Día 8, ronda A del clasificador: estandarizar la entrada, contexto de vecinas y sesgos por clase no pasan el criterio (+0.02); se queda `classifier_v2.pt` (`reports/day8/RESULTS.md`)
- [x] Día 8, ronda B: el dueño etiquetó 150 oraciones de train (56 cambian, kappa 0.503); el puntaje sube solo 0.003, así que se queda `classifier_v2.pt`; las correcciones quedan en el dataset (`reports/day8/RESULTS.md`)
- [x] Día 8: recorrido de la app en el emulador contra el backend real (claro y oscuro; capturas en `reports/day8/app/`)
- [x] Día 8: paso de condiciones en el motor (DECISIONS §7) y `reports/FINAL_REPORT.md`; `HANDOFF.md` reescrito
- [x] App autónoma sin backend: construida y **descartada** el 8 dic. (DECISIONS §11); el backend en la PC es el único modo
- [x] Auditoría del 10 dic. (bugs, rendimiento, mejoras): citas más estrictas (negaciones, longitud), lotes de extracción que no tumban el documento, cuota diaria bien detectada, 422 en vez de 500 (sustitutos Unicode, `stats` nulo, ids de más), límite de cuerpo sin leer todo (413), cola de jobs con hilo dedicado, un solo job activo por documento (409), reintento que conserva las revisiones, CORS cerrado y `API_TOKEN` opcional, tope de 500 páginas; `NodeIndex` sin copias, pares de estructura por fragmento, caché de embeddings y progreso por pasos, índices compuestos; app: nulos de Gson, errores por tipo, compartir con confirmación (solo `content://`), token en Ajustes, grafo con estilos precalculados y JSON fuera del hilo principal. También: `/ask` con presupuesto de 45 s, revisiones conservadas aunque un reintento falle, descubrimiento de servidor cancelable y en paralelo (comprobación con 3-4 s y una segunda mirada antes del banner), chat guardado fuera del hilo principal, cargas del grafo en paralelo, vista «Ver como lista» del grafo para lectores de pantalla, plurales, reglas de extracción de datos del manifiesto. Las posiciones del grafo también se guardan en la carpeta de caché de la app. Pendiente de la auditoría: un solo WebView, `/nodes?q` filtrado en SQL (pide una columna con los alias normalizados), ETag en `/graph`, recorrido de la lista en el emulador
- [ ] Probar el APK en un celular real; extracción con Flash completo cuando haya cuota; etiqueta `v1.0` (decide el dueño)
- [x] Extracción del cap. 12 con Lite y el paso de condiciones (8 dic.): 58 relaciones, 74 % `INVOLVES`, 6 relaciones nuevas del paso de condiciones, 8 condiciones sin relación; límite documentado (DECISIONS §7). Pendiente opcional: probar con Flash cuando haya cuota (se agotó el 8 dic.)
- [x] Diseño de la app (tema índigo/gris, ícono, grafo con relaciones en español y leyenda de líneas, estados vacíos y chips de estado); pendiente: textos a `strings.xml` y recorrido en emulador/celular
- [x] Pulido visual y funciones (8 dic.): barra inferior (Documentos, Grafo global, Preguntas, Ajustes), tema con contraste ≥ 4.5:1, grafo con instancia única, detalle por zoom, hoja inferior al tocar un nodo, filtros/búsqueda, **impacto de un nodo** (`/nodes/{id}/impact`), **revisión en lote** con deshacer (`PATCH /relations/{id}` acepta `PROPOSED`), documentos con progreso/reintento/error visible (`job_id` en `GET /documents`), chat con historial y citas tocables, descubrimiento de la PC (`/health`, `serve.ps1`), banner sin conexión y recuperación. Recorrido completo en el emulador (claro, oscuro, rotación) con capturas en `reports/day9/app/`. Pendiente: celular real y punto de acceso de Windows, textos a `strings.xml`
- [x] Reporte de métricas en `reports/final/` (JSON + PNG) con v2, la revisión humana y Gemini Flash
- [x] `README.md` (estado actualizado el 8 dic.) y guion de la demo en `docs/DEMO.md`
- [ ] (Opcional) GPU: PyTorch con ROCm en la Radeon RX 6600 (gfx1032) en un venv aparte. Pospuesto: con estos volúmenes (e5-small procesa todo el corpus en ~1 min, la red entrena en segundos) la CPU basta, y ROCm de pruebas en gfx1032 puede costar horas

## Metas (DECISIONS §12)
- F1 macro ≥ 0.75 en dominio; fuera de dominio no más de ~10 puntos abajo.
- Toda respuesta con referencia.
