# Contrato de la API

> Basado en `DECISIONS.md` §10 y §15.10. Todos los endpoints están implementados (días 4 y 5); la API está **congelada como v1** (aprobada por el dueño el 8 de diciembre de 2026): cualquier cambio entra solo por un PR que actualice este contrato. Los ejemplos son ilustrativos: los reales saldrán de la prueba con la API key. Base: `http://<host>:8000`. JSON en UTF-8.
> Errores: formato de FastAPI `{"detail": "mensaje"}` (404 no existe, 413 PDF > 20 MB o texto > 2 MB, 422 validación, 503 el modelo de lenguaje no respondió: sin key, cuota agotada o respuestas inválidas).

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
422 si el archivo no empieza como PDF o el título pasa de 300 caracteres; 413 si pasa de 20 MB. El PDF se guarda en `data/uploads/<document_id>.pdf`. **Implementado (día 4).**

## POST /documents/text
```json
// request
{"title": "Política de reembolsos", "text": "El cliente podrá solicitar reembolso dentro de 30 días…"}
// 202
{"document_id": "d1f0…", "job_id": "9a3c…"}
```
El texto se guarda en `data/uploads/<document_id>.txt` para poder reintentarlo. 422 si `text` está vacío o el título pasa de 300 caracteres; 413 si el texto pasa de 2 MB (en UTF-8). **Implementado (día 4).**

## POST /documents/{id}/retry
Sin cuerpo. Vuelve a procesar el documento con su fuente guardada (`data/uploads/<id>.pdf`, o `<id>.txt` para el texto pegado), por ejemplo después de un job con error.
```json
// 202
{"document_id": "d1f0…", "job_id": "b7e2…"}
```
404 si no existe; 409 si su último job sigue `pending` o `processing`, o si no se guardó la fuente (textos subidos antes de este cambio). **Implementado (día 7).**

## GET /documents
```json
[{"id": "d1f0…", "title": "TecNM cap. 12 Residencia Profesional", "source_type": "pdf",
  "page_count": 24, "created_at": "2026-12-01T10:30:00Z", "job_status": "done"}]
```
Del más nuevo al más viejo; `job_status` es el del último job del documento. **Implementado (día 5).**

## GET /documents/{id}
```json
{"id": "d1f0…", "title": "TecNM cap. 12 Residencia Profesional", "source_type": "pdf",
 "filename": "residencia.pdf", "page_count": 24,
 "stats": {"sentences": 412, "chunks": 58, "filtered_pct": 31.5, "nodes": 96, "relations": 140,
           "relations_dropped_bad_quote": 12},
 "created_at": "2026-12-01T10:30:00Z", "job_status": "done"}
```
Una estadística que todavía no existe (job sin terminar) va en `null`. 404 si no existe. **Implementado (día 5).**

## DELETE /documents/{id}
Sin cuerpo; 204 sin contenido. Borra el documento con sus oraciones, fragmentos, jobs y evidencias; los nodos y relaciones que solo sostenía ese documento (los que tienen evidencia en otros se quedan, con sus otras evidencias); sus vectores en Chroma y el archivo subido. 404 si no existe; 409 si su último job sigue `pending` o `processing`, o mientras se procesa cualquier otro documento (el grafo es compartido). **Implementado (día 7).**

## GET /jobs/{id}
```json
{"id": "9a3c…", "document_id": "d1f0…", "status": "processing", "stage": "extracting_knowledge",
 "progress": 62, "error": null}
```
`status`: `pending | processing | done | error`. Si es `error`, `error` trae el mensaje (sin secretos). `stage` y sus rangos de `progress` están en `ARCHITECTURE.md`. 404 si no existe. **Implementado (día 4).** Los jobs se procesan de uno en uno. Los jobs corren dentro del proceso del servidor (uno solo, sin `--workers`): si se reinicia a mitad de un documento, al arrancar ese job pasa a `error` con el mensaje "El servidor se reinició mientras se procesaba el documento; vuelve a subirlo".

## GET /graph?document_id=
`document_id` opcional; sin él se devuelve el grafo completo. Formato Cytoscape:
```json
{"elements": {
  "nodes": [{"data": {"id": "n1", "type": "RULE", "label": "Duración mínima de la residencia",
                      "document_ids": ["d1f0…"]}}],
  "edges": [{"data": {"id": "r1", "source": "n1", "target": "n2", "type": "REQUIRES",
                      "status": "PROPOSED", "confidence": 0.86}}]}}
```
Con `document_id`, solo los nodos y relaciones con evidencia en ese documento (404 si no existe). Las relaciones `REJECTED` se incluyen con su estado, para que la app decida cómo pintarlas. El nodo raíz sintético del documento no se incluye por ahora; si se agrega, usará `type: "DOCUMENT"` (§15.2). **Implementado (día 5).**

## GET /nodes/{id}
```json
{"id": "n1", "type": "RULE", "name": "Duración mínima de la residencia", "description": "…",
 "attributes": {"plazo": "4 meses"}, "aliases": ["residencia mínima"],
 "evidences": [{"document_id": "d1f0…", "document_title": "TecNM cap. 12", "chunk_id": "c12", "page": 5,
                "quote": "La residencia tendrá una duración mínima de cuatro meses."}],
 "relations": [{"id": "r1", "type": "REQUIRES", "direction": "out", "other_node_id": "n2",
                "other_node_name": "Haber aprobado el 80 % de los créditos", "status": "PROPOSED"}]}
```
`direction`: `out` si el nodo es el origen, `in` si es el destino. 404 si no existe. **Implementado (día 5).**

## GET /nodes/{id}/impact?depth=2&direction=both
`direction`: `dependents` (qué depende de esto: relaciones que llegan al nodo) | `affected` (qué se afecta si cambia: relaciones que salen) | `both`. Recorrido BFS sin relaciones `REJECTED` (DECISIONS §8). `depth` de 1 a 5, por defecto 2.
```json
{"node_id": "n1", "depth": 2,
 "dependents": [{"id": "n5", "name": "Registro del anteproyecto", "type": "PROCESS", "distance": 1,
                 "path": ["n1", "n5"], "relation_type": "REQUIRES"}],
 "affected": []}
```
`relation_type` es el tipo de la última relación del camino. 404 si el nodo no existe; 422 si `depth` o `direction` no son válidos. **Implementado (día 5).**

## GET /relations/{id}
```json
{"id": "r1", "type": "REQUIRES", "source": {"id": "n1", "name": "…", "type": "RULE"},
 "target": {"id": "n2", "name": "…", "type": "CONDITION"},
 "explanation": "La residencia exige haber cubierto el 80 % de los créditos.",
 "confidence": 0.86, "origin": "chunk", "status": "PROPOSED",
 "evidences": [{"document_id": "d1f0…", "document_title": "TecNM cap. 12", "chunk_id": "c12", "page": 5,
                "quote": "haber aprobado el 80 % de los créditos"}]}
```
Una relación `cross_chunk` trae una evidencia por cada lado. 404 si no existe. **Implementado (día 5).**

## PATCH /relations/{id}
```json
// request
{"status": "ACCEPTED"}      // ACCEPTED | REJECTED
// 200: la relación completa (como GET /relations/{id})
```
La revisa una persona; 422 con otro valor, 404 si no existe. **Implementado (día 5).**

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
`document_id` es opcional (sin él se busca en todo; 404 si no existe). Se recuperan los 5 fragmentos más cercanos (`query: <pregunta>` en Chroma) y, como contexto, sus nodos y los vecinos a 1 salto. Cada referencia es una cita verificada contra su fragmento; si ninguna se sostiene, o el modelo no encuentra respuesta: `has_evidence: false`, `references: []`, `nodes: []` y `answer` = "No encontré evidencia en los documentos para responder esa pregunta.". 503 si el modelo de lenguaje no respondió. **Implementado (día 5).**

## Acceso desde el celular (red local)

1. Arranca el backend escuchando en todas las interfaces (desde `backend/`): `uvicorn app.main:app --host 0.0.0.0 --port 8000`.
2. Busca la IP de la PC en Windows: `ipconfig` en PowerShell y toma la "Dirección IPv4" del adaptador Wi-Fi o Ethernet (por ejemplo `192.168.1.70`).
3. El celular debe estar en la misma red Wi-Fi. En la app, URL del backend: `http://192.168.1.70:8000`. En el emulador de Android: `http://10.0.2.2:8000`.
4. Si no conecta, permite el puerto 8000 en el firewall de Windows (la primera vez que corre, Windows pregunta; acepta para "redes privadas"). Prueba antes desde el navegador del celular: `http://192.168.1.70:8000/health`.
5. CORS: `CORS_ORIGINS` en `backend/.env` (por defecto `*`). La app Android no lo necesita; solo importa si un navegador llama a la API desde otro origen.
