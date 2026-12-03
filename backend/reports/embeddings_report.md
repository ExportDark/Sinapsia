# Reporte de embeddings (día 2)

- Modelo: `intfloat/multilingual-e5-small` (384 dims, prefijo `passage: `, normalizados, CPU).
- Total: 277 s; memoria máxima del proceso (RSS): 1491 MB.

## Oraciones (`storage/embeddings/sentences.npy` + `sentences_index.json`)

- Filas: 4896 (train + test_in + test_out); 55 s (88 oraciones/s); archivo 7.2 MB.
- Norma L2 de los vectores: mín 1.0000, máx 1.0000 (deben ser 1).

## Fragmentos (ChromaDB, colección `chunks`, coseno)

- Fragmentos: 2452 (guardados en Chroma: 2452); 186 s.
- Fragmentos que superan 512 tokens (se truncan al embeber): 13.
- Metadatos: `document_id, document, title, page_start, page_end, section_title, section_ref`.

