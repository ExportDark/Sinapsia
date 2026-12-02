# Reporte de embeddings (día 2)

- Modelo: `intfloat/multilingual-e5-small` (384 dims, prefijo `passage: `, normalizados, CPU).
- Total: 228 s; memoria máxima del proceso (RSS): 1466 MB.

## Oraciones (`storage/embeddings/sentences.npy` + `sentences_index.json`)

- Filas: 3873 (train + test_in + test_out); 47 s (82 oraciones/s); archivo 5.7 MB.
- Norma L2 de los vectores: mín 1.0000, máx 1.0000 (deben ser 1).

## Fragmentos (ChromaDB, colección `chunks`, coseno)

- Fragmentos: 1758 (guardados en Chroma: 1758); 126 s.
- Fragmentos que superan 512 tokens (se truncan al embeber): 12.
- Metadatos: `document_id, document, title, page_start, page_end, section_title, section_ref`.

