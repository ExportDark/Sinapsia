# CLAUDE.md — Sinapsia

## Propósito
Sinapsia convierte documentos (PDF con texto o texto pegado) en un grafo de conocimiento explorable: reglas, condiciones, procesos, excepciones y entidades, con sus relaciones y evidencias. Una red neuronal propia (MLP en PyTorch sobre embeddings e5) clasifica oraciones y filtra lo irrelevante; Gemini extrae nodos y relaciones; el backend FastAPI guarda en SQLite + ChromaDB y una app Android (Kotlin + Compose) lo muestra. Debe **generalizar a cualquier dominio**, no solo al académico.

Proyecto de 7 días, una persona + Claude Code. Prioridad: flujo funcional de punta a punta.

## Regla de oro
**`docs/DECISIONS.md` manda sobre `docs/PRODUCT_SPEC.md`** donde se contradigan. Lee DECISIONS.md antes de tocar algo no trivial. Si algo no está decidido, no inventes: propón y pregunta.

## Estructura del repo
```
CLAUDE.md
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
  data/{raw,uploads,cache}   (ignorado) PDFs, subidas, caché LLM
  storage/{sqlite,chroma}    (ignorado)
  datasets/  trained_models/  reports/  scripts/  tests/
android/Sinapsia/    (día 5-6)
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
python scripts/download_sources.py      # baja los PDFs de data/sources.yaml a data/raw/ (idempotente; escribe manifest.json)
python scripts/ingest_corpus.py         # ingesta data/raw/ a SQLite y escribe reports/ingest_report.md
```
Emulador Android → `http://10.0.2.2:8000`; celular → IP local de la PC.

## Configuración y secretos
- `backend/.env` (copiar de `.env.example`): `GEMINI_API_KEY`, `GEMINI_MODEL`, `GEMINI_RPM`, rutas.
- **La API key nunca va en código, logs, tests, docs ni en la app.** Es `SecretStr`; no la imprimas ni la leas en voz alta. Para comprobar que existe, informa solo "presente / vacía".
- `.env` está en `.gitignore`. No lo commitees.

## Convenciones
- **Código, identificadores y commits en inglés. Docs y textos de la app en español.**
- **Toda salida del LLM se valida con Pydantic** antes de usarse; si no valida, se reintenta o se descarta y se cuenta.
- **No crear módulos que el MVP no use.** Nada de carpetas o abstracciones "por si acaso".
- **Ruido:** `is_noise(text, *, is_list_unit=False)` (`services/ingestion/noise.py`) es la única función de ruido: la usan igual la preparación del dataset y la inferencia. Marca (`sentences.is_noise`), nunca borra. Las oraciones con ruido no se etiquetan ni entran a train/val/test.
- Semillas fijas en todo lo de ML (`settings.seed`, por defecto 42): splits, muestreos, init, DataLoader.
- Todo lo generado por IA entra como `PROPOSED`. La similitud semántica nunca crea una relación por sí sola.
- Toda relación guarda su evidencia (cita textual, chunk, documento, página); la cita se verifica contra el fragmento.
- Las llamadas a Gemini pasan por la caché en disco y el límite de RPM; etiquetado en lotes de ~50 oraciones.
- Prompts neutrales al dominio. **Prohibido** generar sintéticos de logística, paquetería, transporte de carga o fiscal (es el dominio de prueba fuera de dominio). Los documentos de prueba nunca entran al entrenamiento.
- Si una URL de fuente falla, **no busques sustitutos sin preguntar**.
- Tests con `pytest`; los que tocan Gemini usan un `LLMProvider` falso, nunca la red.
- No hagas commits ni `git push` salvo que el usuario lo pida.

## Cómo actualizar los docs cuando cambia una decisión
1. Edita primero **`docs/DECISIONS.md`** (la sección correspondiente; los huecos resueltos viven en §15).
2. Propaga a los docs derivados que toque: `ARCHITECTURE.md` (flujo), `DATA_MODEL.md` (tablas, Chroma, dataset), `API_CONTRACT.md` (endpoints), `ROADMAP.md` (casillas).
3. Después cambia el código y los tests.
4. Toca este `CLAUDE.md` solo si cambian comandos, estructura o convenciones.
5. `PRODUCT_SPEC.md` no se edita: es el documento original.
6. Marca en `ROADMAP.md` lo terminado al cerrar cada día.

## Estado
Día 1 de 7 (ver `docs/ROADMAP.md`).
