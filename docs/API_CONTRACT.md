# Contrato de la API

> Basado en `DECISIONS.md` §10 y §15.10. Borrador hasta el congelamiento del día 5. Base: `http://<host>:8000`. JSON en UTF-8.
> Errores: formato de FastAPI `{"detail": "mensaje"}` (404 no existe, 413 PDF > 20 MB, 422 validación, 409 estado inválido).

## GET /health
```json
{"status": "ok", "version": "0.1.0", "llm_configured": true}
```
Nunca expone la API key. **Implementado (día 1).**

## POST /documents
`multipart/form-data`: `file` (PDF con texto seleccionable, máx. 20 MB), `title` (opcional).
```json
// 202
{"document_id": "d1f0…", "job_id": "9a3c…"}
```
422 si el archivo no empieza como PDF; 413 si pasa de 20 MB. El PDF se guarda en `data/uploads/<document_id>.pdf`. **Implementado (día 4).**

## POST /documents/text
```json
// request
{"title": "Política de reembolsos", "text": "El cliente podrá solicitar reembolso dentro de 30 días…"}
// 202
{"document_id": "d1f0…", "job_id": "9a3c…"}
```
422 si `text` está vacío. **Implementado (día 4).**

## GET /documents
```json
[{"id": "d1f0…", "title": "TecNM cap. 12 Residencia Profesional", "source_type": "pdf",
  "page_count": 24, "created_at": "2026-12-01T10:30:00Z", "job_status": "done"}]
```

## GET /documents/{id}
```json
{"id": "d1f0…", "title": "TecNM cap. 12 Residencia Profesional", "source_type": "pdf", "page_count": 24,
 "stats": {"sentences": 412, "chunks": 58, "filtered_pct": 31.5, "nodes": 96, "relations": 140,
           "relations_dropped_bad_quote": 12},
 "created_at": "2026-12-01T10:30:00Z"}
```

## GET /jobs/{id}
```json
{"id": "9a3c…", "document_id": "d1f0…", "status": "processing", "stage": "extracting_knowledge",
 "progress": 62, "error": null}
```
`status`: `pending | processing | done | error`. Si es `error`, `error` trae el mensaje (sin secretos). `stage` y sus rangos de `progress` están en `ARCHITECTURE.md`. 404 si no existe. **Implementado (día 4).** Los jobs se procesan de uno en uno.

## GET /graph?document_id=
`document_id` opcional; sin él se devuelve el grafo completo. Formato Cytoscape:
```json
{"elements": {
  "nodes": [{"data": {"id": "n1", "type": "RULE", "label": "Duración mínima de la residencia",
                      "document_ids": ["d1f0…"]}}],
  "edges": [{"data": {"id": "r1", "source": "n1", "target": "n2", "type": "REQUIRES",
                      "status": "PROPOSED", "confidence": 0.86}}]}}
```
El nodo raíz sintético del documento, si se incluye, usa `type: "DOCUMENT"` (§15.2).

## GET /nodes/{id}
```json
{"id": "n1", "type": "RULE", "name": "Duración mínima de la residencia", "description": "…",
 "attributes": {"plazo": "4 meses"}, "aliases": ["residencia mínima"],
 "evidences": [{"document_id": "d1f0…", "document_title": "TecNM cap. 12", "page": 5,
                "quote": "La residencia tendrá una duración mínima de cuatro meses."}],
 "relations": [{"id": "r1", "type": "REQUIRES", "direction": "out", "other_node_id": "n2",
                "other_node_name": "Haber aprobado el 80 % de los créditos", "status": "PROPOSED"}]}
```

## GET /nodes/{id}/impact?depth=2&direction=both
`direction`: `dependents` (qué depende de esto) | `affected` (qué se afecta si cambia) | `both`. Recorrido BFS.
```json
{"node_id": "n1", "depth": 2,
 "dependents": [{"id": "n5", "name": "Registro del anteproyecto", "type": "PROCESS", "distance": 1,
                 "path": ["n1", "n5"]}],
 "affected": []}
```

## GET /relations/{id}
```json
{"id": "r1", "type": "REQUIRES", "source": {"id": "n1", "name": "…", "type": "RULE"},
 "target": {"id": "n2", "name": "…", "type": "CONDITION"},
 "explanation": "La residencia exige haber cubierto el 80 % de los créditos.",
 "confidence": 0.86, "origin": "chunk", "status": "PROPOSED",
 "evidences": [{"document_id": "d1f0…", "chunk_id": "c12", "page": 5,
                "quote": "haber aprobado el 80 % de los créditos"}]}
```

## PATCH /relations/{id}
```json
// request
{"status": "ACCEPTED"}      // ACCEPTED | REJECTED
// 200: la relación completa (como GET /relations/{id})
```

## POST /ask
```json
// request
{"question": "¿Qué requisitos hay para iniciar la residencia?", "document_id": "d1f0…"}
// 200
{"answer": "Se requiere haber aprobado el 80 % de los créditos [TecNM cap. 12, p. 5] …",
 "references": [{"document_id": "d1f0…", "document_title": "TecNM cap. 12", "page": 5,
                 "chunk_id": "c12", "quote": "haber aprobado el 80 % de los créditos"}],
 "nodes": ["n1", "n2"],
 "has_evidence": true}
```
`document_id` es opcional (sin él se busca en todo). Si no hay evidencia: `has_evidence: false`, `references: []` y la respuesta lo dice.
