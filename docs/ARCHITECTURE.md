# Arquitectura de Sinapsia

> Derivado de `DECISIONS.md` (manda en caso de duda). Resumen técnico para construir y explicar el sistema.

## Vista general

```
App Android (Kotlin + Compose + Retrofit; grafo con Cytoscape.js en WebView)
        │  HTTP/JSON
        ▼
FastAPI  ── api/ ──► services/ ──► SQLite (estructura) + ChromaDB (vectores)
                        │
                        ├─ ingestion      PDF/texto → limpieza → oraciones → chunks
                        ├─ ai/embeddings  multilingual-e5-small (local)
                        ├─ ai/neural_network  MLP propio + baseline
                        ├─ ai/llm         LLMProvider → GeminiProvider (+ caché + RPM)
                        ├─ ai/knowledge   verificación, fusión, 2.ª pasada
                        └─ ai/rag         recuperación + respuesta con referencias
```

## Flujo de procesamiento (job asíncrono)

```
PDF o texto pegado
  → limpieza                 encabezados/pies repetidos, nº de página, notas de reforma, guiones
  → segmentación             oraciones (+ unidades de lista) y chunks de ~800–1,200 caracteres
  → embeddings (e5)          "passage: <texto>", normalizados (e5-large, 1024 dims, para el clasificador; e5-small, 384, para RAG y fusión)
  → clasificador (MLP)       RULE | CONDITION | PROCESS | EXCEPTION | OTHER
  → filtro (por fragmento)   se omite un fragmento solo si TODAS sus oraciones son ruido u OTHER con probabilidad ≥ umbral (0.80, en classifier_v2.pt)
  → extracción (Gemini)      por chunk, con la clase predicha como pista
  → motor de conocimiento    verificar evidencia → validar tipos → fusionar nodos → 2.ª pasada → paso de condiciones
  → SQLite + ChromaDB
```

El job corre en **un hilo dedicado con cola FIFO** (`JobQueue` en `pipeline.py`, iniciado en el `lifespan`; antes `BackgroundTasks`, que ocupaba hilos de la API mientras esperaban el candado) y tiene estado `pending | processing | done | error` y porcentaje. La app consulta `GET /jobs/{id}`.

| Etapa (`stage`) | Avance |
|---|---|
| `extracting` (PDF → texto con página) | 0–10 % |
| `segmenting` (limpieza, oraciones, chunks) | 10–20 % |
| `embedding` (oraciones y chunks) | 20–40 % |
| `classifying` (MLP + filtro) | 40–50 % |
| `extracting_knowledge` (Gemini por chunk) | 50–85 % |
| `linking` (fusión + 2.ª pasada) | 85–98 % |
| `saving` | 98–100 % |

Los porcentajes son orientativos; se ajustan al implementar.

## Decisiones de diseño clave

- **Embeddings antes de clasificar**: son la entrada de la red y se reutilizan para Chroma.
- **El filtro nunca pierde reglas en dominios desconocidos**: solo se omiten los fragmentos cuyas oraciones son todas `OTHER` con alta confianza; todo lo demás va a Gemini (los montos y vigencias llegan como contexto de la regla vecina). Lo peor que pasa es perder ahorro.
- **Filtro por fragmento, extracción por fragmento completo** (DECISIONS §15.1): si el fragmento pasa el filtro se envía completo, con cada oración numerada y su clase predicha como pista. La cita se verifica contra el texto completo del fragmento. RAG usa el mismo fragmento.
- **LLM detrás de una interfaz** (`LLMProvider`): `label_batch`, `generate_synthetic`, `extract_chunk`, `relate_pair`, `answer_question`. Salida con esquema JSON validada con Pydantic, reintentos con backoff, caché en disco por hash (modelo + prompt), límite de RPM.
- **La similitud no crea relaciones**: la 2.ª pasada propone pares con coseno ≥ 0.80 (top-k por nodo, tope de pares) y Gemini decide si hay relación, con evidencia de ambos lados. Todo entra como `PROPOSED`.
- **Fusión de nodos**: mismo tipo y (`normalized_name` igual, o coseno ≥ 0.92 sobre nombre + descripción con compatibilidad léxica de los nombres; DECISIONS §7). Se conservan alias y evidencias.
- **Evidencia verificada**: la cita debe existir en el chunk (normalizada y con similitud difusa ≥ 0.9, rapidfuzz). Si no, se descarta y se cuenta.

## Consultas

- **RAG**: `query: <pregunta>` → top‑k chunks de Chroma + nodos vinculados y vecinos a 1 salto → Gemini responde solo con ese contexto y marca los datos con citas numeradas `[1]`, `[2]`… (las fuentes con documento y página van aparte, en el mismo orden; DECISIONS §8). Sin evidencia, lo dice.
- **Estructurales**: BFS sobre el grafo con profundidad configurable (`/nodes/{id}/impact`).

## Almacenamiento

| Qué | Dónde |
|---|---|
| Documentos, jobs, oraciones, chunks, nodos, relaciones, evidencias | SQLite (`storage/sqlite/sinapsia.db`) vía SQLAlchemy 2.x, `create_all` |
| Vectores de chunks y de nodos | ChromaDB (`storage/chroma`), colecciones `chunks` y `nodes`, coseno |
| Caché de respuestas de Gemini | `data/cache/llm/` |
| PDFs descargados / subidos | `data/raw/`, `data/uploads/` |
| Dataset, modelos, reportes | `datasets/`, `trained_models/`, `reports/` |

Detalle de tablas en `DATA_MODEL.md`.

## Seguridad y configuración

`GEMINI_API_KEY` solo vive en `backend/.env` (leído por `core/config.py` como `SecretStr`); nunca en código, logs ni en la app. El backend arranca sin key (`/health` informa `llm_configured`).
