# CLAUDE.md — Sinapsia

## Propósito
Sinapsia convierte documentos (PDF con texto o texto pegado) en un grafo de conocimiento explorable: reglas, condiciones, procesos, excepciones y entidades, con sus relaciones y evidencias. Una red neuronal propia (MLP en PyTorch sobre embeddings e5) clasifica oraciones y filtra lo irrelevante; Gemini extrae nodos y relaciones; el backend FastAPI guarda en SQLite + ChromaDB y una app Android (Kotlin + Compose) lo muestra. Debe **generalizar a cualquier dominio**, no solo al académico.

Proyecto de 7 días. Prioridad: flujo funcional de punta a punta.

**Colaboradores:** el repo es público (https://github.com/ExportDark/Sinapsia). ExportDark (dueño) trabaja directo en `main`; los compañeros usan ramas `feature/...` y pull requests que él revisa. Ver `CONTRIBUTING.md`.

## Regla de oro
**`docs/DECISIONS.md` manda sobre `docs/PRODUCT_SPEC.md`** donde se contradigan. Lee DECISIONS.md antes de tocar algo no trivial. Si algo no está decidido, no inventes: propón y pregunta.

## Estructura del repo
```
CLAUDE.md, README.md, CONTRIBUTING.md
.github/workflows/ci.yml   CI (ruff + pytest, Python 3.11)
docs/            PRODUCT_SPEC, DECISIONS (manda), ARCHITECTURE, DATA_MODEL, API_CONTRACT, ROADMAP
backend/
  app/
    main.py            FastAPI
    api/               routers (health, y los de DECISIONS §10 cuando toquen)
    core/config.py     Settings (pydantic-settings, lee backend/.env)
    models/            tablas SQLAlchemy
    schemas/           esquemas Pydantic (API y salidas del LLM)
    services/
      ingestion/       PDF, limpieza, segmentación, chunks
      ai/neural_network/  MLP, entrenamiento, baseline
      ai/embeddings/      e5-small
      ai/llm/             LLMProvider + GeminiProvider + caché
      ai/knowledge/       verificación, fusión, validación, 2.ª pasada
      ai/rag/             recuperación en Chroma + respuesta
  data/{raw,uploads}   (ignorado) PDFs y subidas
  data/cache/llm       (VERSIONADA, ~0.5 MB; mantenerla bajo 20 MB: es el plan B de la demo y evita gastar cuota; si pasa de 20 MB, ignorarla y avisar al dueño)
  storage/{sqlite,chroma,embeddings}    (ignorado)
  datasets/  trained_models/  reports/  scripts/  tests/
android/Sinapsia/    app: data/ (Retrofit, ajustes, demo), ui/ (pantallas Compose), assets/graph/ (Cytoscape.js)
```
Ruta de cada cosa en disco: DECISIONS §15.7.

## Comandos (Windows, PowerShell, desde `backend/`)
```
py -3.12 -m venv .venv                 # Python 3.12 a propósito (el 3.14 puede no tener ruedas de torch)
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000   # API en http://localhost:8000 (docs en /docs)
pytest                                  # todos los tests
pytest tests/test_health.py -q          # un archivo
pytest -m integration                   # llama a Gemini de verdad (necesita la key); se salta por defecto
ruff check . ; ruff format .            # lint y formato (config en backend/pyproject.toml)
pre-commit install                      # una vez: corre ruff y otros hooks en cada commit
python scripts/download_sources.py      # baja los PDFs de data/sources.yaml a data/raw/ (idempotente; escribe manifest.json)
python scripts/ingest_corpus.py         # ingesta data/raw/ a SQLite y escribe reports/ingest_report.md
python scripts/build_dataset.py build   # datasets/*.jsonl, CSV de revisión y reports/dataset_report.md (también: synthetic, flash-test)
python scripts/build_dataset.py review-train        # día 8: data/review/train_review.md (150 oraciones de train a etiquetar a mano, a ciegas)
python scripts/build_dataset.py apply-train-review  # lee el .md -> data/labels/audit_day8.jsonl + reports/day8/train_review.md
python scripts/build_dataset.py review-train-c      # día 8, ronda C: data/review/train_review_c.md (~450 oraciones a etiquetar a mano, a ciegas)
python scripts/build_dataset.py apply-train-review-c  # lee el .md (admite respuestas parciales) -> data/labels/audit_day8c.jsonl + reports/day8/train_review_c.md
python scripts/build_dataset.py review-train-d      # ronda D (~600 oraciones, lo mejor de cada grupo primero; se puede contestar por partes)
python scripts/build_dataset.py apply-train-review-d  # -> data/labels/audit_day8d.jsonl + reports/day8/train_review_d.md
python scripts/claude_label.py SET show|save|status   # etiquetado por lotes de Claude (SET: real, mined, synthetic, validation)
python scripts/review_cli.py            # etiquetado humano a ciegas de la prueba en la terminal (reanudable)
python scripts/build_embeddings.py      # e5: oraciones a storage/embeddings y fragmentos a ChromaDB
python scripts/make_folds.py            # asigna los folds sin fuga de train.jsonl (después de los embeddings)
python scripts/build_token_embeddings.py  # estados por token de e5 (float16) para la cabeza con atención
python scripts/train_nn.py cv [--only a,b] [--tag _x]   # busca la cabeza (LR, MLP, MLP regularizado, Wide & Deep) -> reports/day3/cv_results_ext*.json
python scripts/train_nn.py select       # puntaje, ganador y ensamble de 3 semillas -> reports/day3/selection_ext.json
python scripts/build_classifier.py      # entrena el ensamble final, umbral por fragmento -> trained_models/classifier_v1.pt
python scripts/ingest_corpus.py --classify   # ingesta y además clasifica oraciones y filtra fragmentos (chunks.sent_to_llm)
python scripts/day3_report.py           # reports/day3/RESULTS.md
python scripts/day4_e2e.py [--source ID]  # un PDF por el pipeline completo (Gemini Lite + caché) -> reports/day4/e2e_ID.md
python scripts/final_report.py          # día 7: red, LR y Claude contra la revisión humana -> reports/final/ (JSON, PNG, RESULTS.md)
```
Android (desde `android/Sinapsia/`, con `$env:JAVA_HOME = "C:\Program Files\Android\Android Studio\jbr"`; en la PC del dueño el JBR completo está en `...\Android Studio1\jbr`, el otro no trae `jvm.cfg`):
```
.\gradlew assembleDebug                 # APK en app/build/outputs/apk/debug/
.\gradlew testDebugUnitTest             # pruebas unitarias
```
Emulador Android → `http://10.0.2.2:8000`; celular → IP local de la PC (misma Wi-Fi) o `192.168.137.1` si la PC comparte internet con el punto de acceso de Windows; `backend/scripts/serve.ps1` arranca la API para la red y muestra las URLs. En Ajustes hay un modo demo sin backend.

## Configuración y secretos
- `backend/.env` (copiar de `.env.example`): `GEMINI_API_KEY`, `GEMINI_MODEL`, `GEMINI_MODEL_LABEL`, `GEMINI_MODEL_GENERATE`, `GEMINI_RPM`, rutas.
- **La API key nunca va en código, logs, tests, docs ni en la app.** Es `SecretStr`; no la imprimas ni la leas en voz alta. Para comprobar que existe, informa solo "presente / vacía".
- `.env` está en `.gitignore`. No lo commitees.

## Convenciones
- **Código, identificadores y commits en inglés. Docs y textos de la app en español.**
- **Toda salida del LLM se valida con Pydantic** antes de usarse; si no valida, se reintenta o se descarta y se cuenta.
- **No crear módulos que el MVP no use.** Nada de carpetas o abstracciones "por si acaso".
- **Ruido:** `is_noise(text, *, is_list_unit=False, list_intro=None)` (`services/ingestion/noise.py`) es la única función de ruido: la usan igual la preparación del dataset y la inferencia. Marca (`sentences.is_noise`), nunca borra. Las oraciones con ruido no se etiquetan ni entran a train/val/test.
- Semillas fijas en todo lo de ML (`settings.seed`, por defecto 42): splits, muestreos, init, DataLoader.
- Todo lo generado por IA entra como `PROPOSED`. La similitud semántica nunca crea una relación por sí sola.
- Toda relación guarda su evidencia (cita textual, chunk, documento, página); la cita se verifica contra el fragmento.
- Las llamadas a Gemini pasan por la caché en disco y el límite de RPM. **El etiquetado de train lo hace Claude** (lotes de 100, `label_source=claude`); Gemini Flash (20 solicitudes/día gratis) se reserva para la referencia de la prueba, la extracción de la demo y la demo; el desarrollo usa Lite + caché (DECISIONS §4 y §5).
- Prompts neutrales al dominio. **Prohibido** generar sintéticos de logística, paquetería, transporte de carga o fiscal (es el dominio de prueba fuera de dominio). Los documentos de prueba nunca entran al entrenamiento.
- Si una URL de fuente falla, **no busques sustitutos sin preguntar**.
- Tests con `pytest`; los que tocan Gemini usan un `LLMProvider` falso, nunca la red. Los únicos que llaman a la API real llevan `@pytest.mark.integration` y se saltan por defecto. CI (Python 3.11) corre ruff y pytest sin key ni red.
- Commits en formato Conventional Commits. No hagas commits salvo que el usuario lo pida.
- **Después de cada commit, haz push a origin (nunca force push).**
- `docs/PRODUCT_SPEC.md` no se toca (los hooks de pre-commit lo excluyen).

## Cómo actualizar los docs cuando cambia una decisión
1. Edita primero **`docs/DECISIONS.md`** (la sección correspondiente; los huecos resueltos viven en §15).
2. Propaga a los docs derivados que toque: `ARCHITECTURE.md` (flujo), `DATA_MODEL.md` (tablas, Chroma, dataset), `API_CONTRACT.md` (endpoints), `ROADMAP.md` (casillas).
3. Después cambia el código y los tests.
4. Toca este `CLAUDE.md` solo si cambian comandos, estructura o convenciones.
5. `PRODUCT_SPEC.md` no se edita: es el documento original.
6. Marca en `ROADMAP.md` lo terminado al cerrar cada día.

## Estado
Día 8 (cierre) hecho; ver `docs/ROADMAP.md` y `backend/reports/FINAL_REPORT.md`. Clasificador v2 (`classifier_v2.pt`, e5-large, ensamble de 3 semillas, umbral 0.80) con F1 macro 0.548 en dominio y 0.512 fuera de dominio contra la revisión humana a ciegas; las metas de §12 siguen sin cumplirse, y Claude (0.664 / 0.824) y Gemini Flash (0.666 / 0.740) sacan más en la misma prueba. Las rondas del día 8 (palancas técnicas y 150 etiquetas del dueño) no pasaron el criterio de +0.02: no hay v3. Motor: `INVOLVES` restringida, confianza desde la evidencia y paso de condiciones (DECISIONS §7); el cap. 12 con Lite sigue en 83 % `INVOLVES`. La app se recorrió completa en el emulador contra el backend real. La app autónoma sin backend (8 dic.) se descartó el mismo día: el backend en la PC es el único modo de procesamiento (DECISIONS §11). Pendientes: celular real, extracción con Flash completo (sin cuota el 8 dic.), partir fragmentos de más de 512 tokens, aprobación de la API y etiqueta `v1.0` (decide el dueño).
