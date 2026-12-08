# Modelo de datos

> Derivado de `DECISIONS.md` §4, §6, §7 y §15. Los ids son UUID en texto salvo que se indique.

## SQLite (SQLAlchemy 2.x, `create_all`)

### `documents`
| Columna | Tipo | Nota |
|---|---|---|
| id | TEXT PK | |
| title | TEXT | |
| source_type | TEXT | `pdf` \| `text` |
| filename | TEXT NULL | |
| page_count | INT | 1 para texto pegado |
| stats | JSON | oraciones, chunks, % filtrado, nodos, relaciones, citas descartadas |
| created_at | DATETIME | |

### `jobs`
| Columna | Tipo | Nota |
|---|---|---|
| id | TEXT PK | |
| document_id | TEXT FK → documents | |
| status | TEXT | `pending` \| `processing` \| `done` \| `error` |
| stage | TEXT | ver `ARCHITECTURE.md` |
| progress | INT | 0–100 |
| error | TEXT NULL | mensaje, sin secretos |
| created_at, updated_at | DATETIME | |

### `sentences`
| Columna | Tipo | Nota |
|---|---|---|
| id | TEXT PK | |
| document_id | TEXT FK | |
| ordinal | INT | orden en el documento |
| text | TEXT | ya limpio; numerales y prefijo de artículo quitados |
| page | INT | |
| section_ref | TEXT NULL | numeral (`12.4.1.7`) o artículo propio (`Art. 61`) |
| section_title | TEXT NULL | título/capítulo vigente, p. ej. `CAPITULO III / Habitaciones para los trabajadores` (DECISIONS §2) |
| is_list_unit | BOOL | `true` si es frase introductoria + inciso (DECISIONS §15.14) |
| list_intro | TEXT NULL | introducción recortada (última oración/cláusula, ≤ ~250 car.) de la unidad de lista; agrupa para el tope de 3 por introducción (DECISIONS §2, §4) |
| is_noise | BOOL | `true` si `is_noise()` la marcó (tablas, filas, restos); no se borra (DECISIONS §2) |
| noise_reason | TEXT NULL | `too_short` \| `digits_symbols` \| `table_row` \| `no_verb_no_closing` \| `proper_names` (solo unidades de lista) |
| predicted_label | TEXT NULL | `RULE` \| `CONDITION` \| `PROCESS` \| `EXCEPTION` \| `OTHER`; las de ruido van directo a `OTHER` sin red |
| confidence | REAL NULL | |
| sent_to_llm | BOOL | `false` si es ruido; el filtro de OTHER se decide por fragmento (`chunks.sent_to_llm`) |

### `chunks`
| Columna | Tipo | Nota |
|---|---|---|
| id | TEXT PK | mismo id que en Chroma |
| document_id | TEXT FK | |
| ordinal | INT | |
| text | TEXT | chunk completo (para RAG), incluye oraciones con ruido |
| sent_to_llm | BOOL | `false` si todas sus oraciones son ruido u `OTHER` con probabilidad ≥ umbral (DECISIONS §3, filtro por fragmento); por defecto `true` |
| sentence_start, sentence_end | INT | rango de `ordinal` de oraciones |
| page_start, page_end | INT | |
| section_title | TEXT NULL | el de su primera oración nueva (no la de solape) |

### `nodes`
| Columna | Tipo | Nota |
|---|---|---|
| id | TEXT PK | |
| type | TEXT | `RULE` \| `CONDITION` \| `PROCESS` \| `ENTITY` \| `EXCEPTION` |
| name | TEXT | |
| normalized_name | TEXT | minúsculas, sin acentos, espacios colapsados |
| description | TEXT | |
| attributes | JSON | libre: montos, plazos, umbrales, unidades |
| aliases | JSON | lista de strings |

`DOCUMENT` no es nodo extraído: es la tabla `documents` (DECISIONS §15.2). Los nodos no tienen `status` en el MVP (§15.3).

### `relations`
| Columna | Tipo | Nota |
|---|---|---|
| id | TEXT PK | |
| type | TEXT | `REQUIRES` \| `CONSTRAINS` \| `TRIGGERS` \| `EXCEPTION_TO` \| `INVOLVES` \| `PART_OF` \| `PRECEDES` |
| source_id, target_id | TEXT FK → nodes | tipos permitidos según DECISIONS §6 |
| explanation | TEXT | |
| confidence | REAL | 0–1 |
| origin | TEXT | `chunk` \| `cross_chunk` (el paso de condiciones crea `chunk`) |
| status | TEXT | `PROPOSED` (defecto) \| `ACCEPTED` \| `REJECTED` |
| created_at, updated_at | DATETIME | |

### `evidences`
Relación 1‑N con nodos y relaciones; una relación `cross_chunk` guarda una evidencia por lado (§15.6).

| Columna | Tipo | Nota |
|---|---|---|
| id | TEXT PK | |
| node_id | TEXT NULL FK | exactamente uno de `node_id` / `relation_id` |
| relation_id | TEXT NULL FK | |
| document_id | TEXT FK | |
| chunk_id | TEXT FK | |
| page | INT | |
| quote | TEXT | cita textual verificada contra el chunk |

## ChromaDB (`storage/chroma`, espacio coseno, embeddings propios)

| Colección | Documento | Metadatos | Embedding |
|---|---|---|---|
| `chunks` | texto del chunk | `document_id, chunk_id, page_start, page_end` | e5 con prefijo `passage: ` |
| `nodes` | `nombre + descripción` | `node_id, type` | e5 con prefijo `passage: ` |

Las consultas usan el prefijo `query: `. El id en Chroma es el id de SQLite.

## Dataset (JSONL, `datasets/`)

Una línea por oración:

```json
{"id": "tecnm_cap05_evaluacion-0042", "text": "El estudiante deberá cursar la asignatura en modalidad presencial.",
 "label": "RULE", "label_source": "claude", "domain": "academic",
 "doc_id": "tecnm_cap05_evaluacion", "page": 7, "section_ref": "5.2.1", "split": "train", "fold": 3}
```

| Campo | Valores |
|---|---|
| `label` | `RULE`, `CONDITION`, `PROCESS`, `EXCEPTION`, `OTHER` |
| `label_source` | `claude` \| `claude_mined` \| `human` \| `synthetic` (las etiquetas de Gemini Flash son solo de referencia y viven en `data/labels/`) |
| `domain` | reales: `academic`, `legal`, `commerce`, `administrative`, `standards`; sintéticos: el sector (`banking`, `insurance`, `health`, …); fuera de dominio: `logistics_tax` |
| `split` | `train` \| `test_in` \| `test_out` (no hay `val` fijo: se usa validación cruzada) |
| `fold` | 0-4 en las reales de `train` (`claude`, `claude_mined`); `null` en sintéticos y pruebas |
| `doc_id`, `page`, `section_ref` | `null` en sintéticos |

Reglas:
- Validación cruzada estratificada de 5 particiones sobre las oraciones **reales** de `train` (campo `fold`, semilla fija). En cada pliegue los sintéticos se agregan solo al entrenamiento, nunca a la evaluación; el modelo final se entrena con todo.
- `claude_mined`: reales que quedaron fuera del tope de ~800 por dominio y tienen marcadores de excepción o requisito (DECISIONS §4).
- Solo oraciones con `is_noise = false`: las marcadas no se etiquetan ni entran a ningún split.
- Deduplicación por texto normalizado antes de muestrear; los textos presentes en la prueba se quitan de train (DECISIONS §4).
- Máx. 3 unidades de lista por misma `list_intro` (por documento) en el muestreo de train y de prueba; el resto queda en SQLite pero fuera del dataset.
- Máx. ~800 oraciones reales por dominio (muestreo estratificado por documento). ≥ 300 ejemplos por clase en entrenamiento.
- Los documentos de prueba (`tecnm_cap12_residencia`, `sat_cartaporte_*`) nunca entran a entrenamiento ni a sintéticos.
- Archivos: `datasets/train.jsonl`, `datasets/test_in.jsonl`, `datasets/test_out.jsonl` (con `human` en `label_source` tras la revisión).

### Embeddings de oraciones (`storage/embeddings/`)
`sentences.npy` (float32, N×384, e5 con `passage: `, normalizados) y `sentences_index.json` (misma longitud y orden: `id, split, label_source`) para todas las filas de `train`, `test_in` y `test_out` (reales, minadas y sintéticas). Se regeneran con `python scripts/build_embeddings.py`; no se versionan. Los fragmentos viven en la colección `chunks` de Chroma con metadatos `document_id, document, title, page_start, page_end, section_title, section_ref`.

### CSV de revisión humana (prueba)
Columnas: `id, split, domain, page, text, human_label, notes`, **sin etiquetas de modelo** (revisión a ciegas; §15.11). Filas: **todas** las oraciones sin ruido de TecNM cap. 12 (en dominio) + **100** de SAT Carta Porte (fuera de dominio, estratificadas, hasta ~20 por clase). El usuario rellena `human_label`; luego se fusiona de vuelta al JSONL.

### Modelos entrenados (`trained_models/`)
- `classifier_v1.pt`: **el clasificador del sistema.** Ensamble de 3 semillas (state dicts) y metadatos: configuración, umbral del filtro por fragmento, banderas (nombres y versión), hash de la guía, modelo de embeddings, semillas y métricas fuera de muestra. Lo carga `SentenceClassifier`.
- `baseline_logreg_lex.joblib`: regresión logística + banderas, solo de referencia.
- `mlp_eval.pt`, `mlp_final.pt`, `baseline_logreg.joblib`: primera ronda (sin banderas); históricos.
