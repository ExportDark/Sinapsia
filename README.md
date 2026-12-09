# Sinapsia

Sinapsia convierte documentos (PDF con texto o texto pegado) en un **grafo de conocimiento explorable**: reglas, condiciones, procesos, excepciones y entidades, con sus relaciones y la evidencia textual de cada una.

- Una **red neuronal propia** (MLP en PyTorch sobre embeddings e5) clasifica oraciones y filtra lo irrelevante.
- **Gemini** extrae nodos y relaciones.
- Un backend **FastAPI** guarda todo en SQLite + ChromaDB.
- Una app **Android** (Kotlin + Compose) muestra el grafo.

Está pensado para **cualquier dominio** (normativo, contratos, procedimientos, políticas), no solo el académico. Todo lo que genera la IA entra como propuesta (`PROPOSED`) y cada relación guarda su cita, documento y página.

## Estado actual

Proyecto de 7 días más una ronda de cierre (día 8). **Funciona de punta a punta**; reporte completo en [`backend/reports/FINAL_REPORT.md`](backend/reports/FINAL_REPORT.md) y plan de la demo en [`docs/DEMO.md`](docs/DEMO.md).

| Listo | Pendiente |
|---|---|
| Ingesta: PDF → limpieza → oraciones → chunks → SQLite, con filtro de ruido | Probar el APK en un **celular real** (en el emulador ya se recorrió completo, claro y oscuro) |
| Dataset de 3,393 oraciones reales de 5 dominios (etiquetado por Claude) y sintéticos | Extracción de la demo con Gemini Flash completo (hoy Flash-Lite + caché; Flash dio 503 y luego se agotó la cuota) |
| Red neuronal `classifier_v2.pt` (MLP sobre e5-large, ensamble de 3 semillas) y filtro por fragmento | Partir los ~12 fragmentos de más de 512 tokens |
| Extracción con Gemini, motor de conocimiento (evidencia, fusión, segunda pasada, paso de condiciones) y jobs | Aprobación formal de la API congelada y etiqueta `v1.0` (decide el dueño) |
| API: `/documents`, `/jobs`, `/graph`, `/nodes`, `/relations`, `/ask` (RAG con citas verificadas) | |
| App Android con las 5 pantallas, tema sobrio claro/oscuro y modo demo | |
| Comparación red / regresión logística / Claude / Gemini Flash contra la revisión humana | |

**Clasificador (F1 macro contra la revisión humana a ciegas de 180 oraciones):** 0.548 en dominio y 0.512 fuera de dominio. Las metas de `docs/DECISIONS.md` §12 (0.75 en dominio) **no se cumplen**; la clase más débil es CONDITION. Resultados y limitaciones en [`backend/reports/day7/RESULTS.md`](backend/reports/day7/RESULTS.md) y `backend/reports/final/RESULTS.md`.

Las decisiones del proyecto viven en [`docs/DECISIONS.md`](docs/DECISIONS.md) y **mandan** sobre `docs/PRODUCT_SPEC.md`.

## Requisitos

- **Python 3.11 o 3.12** (el 3.14 puede no tener ruedas de PyTorch). CI usa 3.11.
- Git.
- Una **API key de Gemini** que te comparte ExportDark por mensaje privado (ver [`CONTRIBUTING.md`](CONTRIBUTING.md)). Sin ella funcionan la API, la ingesta y todos los tests; solo no podrás llamar a Gemini.
- Android Studio, solo para la app (trae el JDK que usa Gradle).

## Instalación

Los comandos son para PowerShell en Windows; en Linux/macOS usa `python3 -m venv .venv` y `source .venv/bin/activate`.

```powershell
git clone https://github.com/ExportDark/Sinapsia.git
cd Sinapsia\backend

# 1. Entorno virtual y dependencias
py -3.12 -m venv .venv          # o: py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt

# 2. Configuración: copia el ejemplo y pega tu key
Copy-Item .env.example .env
notepad .env                    # rellena GEMINI_API_KEY=<la key que te compartieron>

# 3. Descargar las fuentes (PDFs de data/sources.yaml a data/raw/, idempotente)
python scripts/download_sources.py

# 4. Ingestar el corpus a SQLite (escribe reports/ingest_report.md)
python scripts/ingest_corpus.py
```

> `backend/.env` está en `.gitignore`. **Nunca lo subas** ni pegues la key en chats, issues o capturas.
> Si una URL de `sources.yaml` falla, avisa en vez de buscar un sustituto.

## Correr la API

Desde `backend/` con el entorno activo:

```powershell
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

- API: http://localhost:8000 · documentación interactiva: http://localhost:8000/docs · salud: http://localhost:8000/health
- Desde el emulador Android: `http://10.0.2.2:8000`. Desde un celular: la IP local de tu PC.

## App Android

El proyecto está en `android/Sinapsia/`. Lo más simple es abrir esa carpeta en Android Studio y darle Run. Desde la terminal (PowerShell):

```powershell
cd android\Sinapsia
$env:JAVA_HOME = "C:\Program Files\Android\Android Studio\jbr"   # si falla (falta jvm.cfg), prueba la carpeta "Android Studio1"
.\gradlew assembleDebug        # APK en app\build\outputs\apk\debug\app-debug.apk
.\gradlew testDebugUnitTest    # pruebas unitarias
adb install -r app\build\outputs\apk\debug\app-debug.apk
```

- **Conectar el celular a la PC** (la PC es el backend): desde `backend/` corre `.\scripts\serve.ps1` (muestra las URLs y, si falta, el comando de firewall para el puerto 8000). Luego, en la app: Ajustes → «Buscar la PC automáticamente». Sirve en dos casos: (1) PC y celular en la misma Wi-Fi del router; (2) la PC comparte internet con el punto de acceso de Windows y el celular se conecta a esa Wi-Fi (la PC es `192.168.137.1`). Emulador: `http://10.0.2.2:8000`. Detalle en `docs/API_CONTRACT.md`.
- **Modo demo**: datos de ejemplo de la residencia (TecNM cap. 12) sin backend ni API key, para probar las pantallas.
- Pantallas (barra inferior: Documentos, Grafo, Preguntas, Ajustes): Documentos (subir PDF o pegar texto; buscar, ordenar, reintentar, borrar con «Deshacer»; el estado y el error de cada documento se ven en su tarjeta), Procesamiento (etapas y reintento), Grafo (toca un nodo o una flecha para ver su resumen; filtros por tipo, estado y confianza; búsqueda; «Ver impacto»), Detalle con evidencia y aceptar/rechazar, Revisar propuestas (en lote, con deshacer) y Preguntas (historial guardado en el celular, citas tocables).

## Tests y calidad

```powershell
pytest                       # todos los tests: sin API key ni internet (Gemini va con fakes)
pytest tests/test_llm.py -q  # un archivo
pytest -m integration        # llama a Gemini de verdad (necesita tu key); se salta por defecto
ruff check .                 # lint
ruff format .                # formato
pre-commit install           # una vez: corre ruff y otros hooks antes de cada commit
```

GitHub Actions corre `ruff` y `pytest` (Python 3.11) en cada push y pull request.

## Estructura del repo

```
README.md, CONTRIBUTING.md, CLAUDE.md
.github/workflows/ci.yml        CI: ruff + pytest
docs/                           PRODUCT_SPEC, DECISIONS (manda), ARCHITECTURE, DATA_MODEL, API_CONTRACT, ROADMAP
backend/
  app/
    main.py                     FastAPI
    api/                        routers
    core/                       configuración (lee backend/.env) y base de datos
    models/                     tablas SQLAlchemy
    schemas/                    esquemas Pydantic (API y salidas del LLM)
    services/
      ingestion/                PDF, limpieza, segmentación, chunks, ruido
      ai/llm/                   LLMProvider, GeminiProvider, caché, etiquetado
      ai/neural_network/        MLP, entrenamiento y filtro por fragmento
      ai/embeddings/            e5 (small para RAG y fusión; large para el clasificador)
      ai/knowledge/             verificación, fusión, validación
      ai/rag/                   recuperación y respuesta
  data/
    sources.yaml                fuentes oficiales (versionado)
    raw/manifest.json           hashes de los PDFs descargados (versionado)
    pilot/                      piloto de etiquetado (versionado)
    cache/llm/                  caché de respuestas de Gemini (versionada, < 20 MB)
  scripts/                      descarga, ingesta, piloto de etiquetado
  tests/                        pytest
  reports/  datasets/  trained_models/
android/Sinapsia/               app Android (Kotlin + Compose; grafo con Cytoscape.js en WebView)
```

**No se versionan** (se regeneran o son pesados): `backend/.env`, PDFs en `data/raw/`, `data/uploads/`, la base SQLite y ChromaDB (`storage/`), modelos de Hugging Face, entornos virtuales y archivos del IDE.
