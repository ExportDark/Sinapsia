# Contrato de la API

> Basado en `DECISIONS.md` §10 y §15.10. Todos los endpoints están implementados (días 4 y 5); la API está **congelada como v1** (aprobada por el dueño el 8 de diciembre de 2026): cualquier cambio entra solo por un PR que actualice este contrato. Los ejemplos son ilustrativos: los reales saldrán de la prueba con la API key. Base: `http://<host>:8000`. JSON en UTF-8.
> Errores: formato de FastAPI `{"detail": "mensaje"}` (404 no existe, 413 PDF > 20 MB o texto > 2 MB, 422 validación (también si el texto trae caracteres que no son UTF-8 válido; la respuesta no repite el valor enviado), 409 ya hay un job activo del documento, 503 el modelo de lenguaje no respondió: sin key, cuota agotada o respuestas inválidas).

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
422 si el archivo no empieza como PDF o el título pasa de 300 caracteres; 413 si pasa de 20 MB (también cuando el cuerpo llega sin `Content-Length`: se corta al pasar del límite, sin leerlo entero). Si el PDF pasa de 500 páginas el job termina en `error` con un mensaje claro (`MAX_PAGES` en `.env`). El PDF se guarda en `data/uploads/<document_id>.pdf`. **Implementado (día 4).**

## POST /documents/text
```json
// request
{"title": "Política de reembolsos", "text": "El cliente podrá solicitar reembolso dentro de 30 días…"}
// 202
{"document_id": "d1f0…", "job_id": "9a3c…"}
```
El texto se guarda en `data/uploads/<document_id>.txt` para poder reintentarlo. 422 si `text` está vacío o el título pasa de 300 caracteres; 413 si el texto pasa de 2 MB (en UTF-8). **Implementado (día 4).**

## POST /documents/{id}/retry
Sin cuerpo. Vuelve a procesar el documento con su fuente guardada (`data/uploads/<id>.pdf`, o `<id>.txt` para el texto pegado), por ejemplo después de un job con error. **Las revisiones humanas se conservan** (10 dic.): antes de reprocesar se guarda el estado `ACCEPTED`/`REJECTED` de cada relación del documento y se reaplica a las que el nuevo grafo vuelve a generar (misma pareja de nodos por nombre y tipo, mismo tipo de relación); las que ya no aparecen se descartan y se cuentan en `stats`. Los ids de relación y de nodo cambian. Los documentos del corpus (ingestados con `scripts/ingest_corpus.py`) no tienen subida: su fuente es el PDF de `data/raw/<split>/<dominio>/<source_id>.pdf` (los datos salen de `stats` del documento), así que también se pueden procesar desde la app (9 dic.).
```json
// 202
{"document_id": "d1f0…", "job_id": "b7e2…"}
```
404 si no existe; 409 si su último job sigue `pending` o `processing`, o si no se guardó la fuente (textos subidos antes de este cambio). **Implementado (día 7).**

## GET /documents
```json
[{"id": "d1f0…", "title": "TecNM cap. 12 Residencia Profesional", "source_type": "pdf",
  "page_count": 24, "created_at": "2026-12-01T10:30:00Z", "job_status": "done",
  "job_id": "j9a1…", "job_error": null, "nodes": 96, "relations": 140}]
```
Del más nuevo al más viejo; `job_status`, `job_id` y `job_error` son los del último job del documento (la app reabre su avance con `job_id`; `job_error` solo si terminó con error). `nodes` y `relations` salen de las estadísticas y van en `null` mientras no se procesa. **Implementado (día 5); `job_id`, `job_error`, `nodes` y `relations` (8 dic.).**

## GET /documents/{id}
```json
{"id": "d1f0…", "title": "TecNM cap. 12 Residencia Profesional", "source_type": "pdf",
 "filename": "residencia.pdf", "page_count": 24,
 "stats": {"sentences": 412, "chunks": 58, "filtered_pct": 31.5, "nodes": 96, "relations": 140,
           "relations_dropped_bad_quote": 12, "noise": 31,
           "filter": {"threshold": 0.8, "chunks": 58, "chunks_skipped": 18, "predicted": {"RULE": 90}},
           "knowledge": {"chunks_sent": 40, "llm": {"requests": 40, "api_calls": 12, "cache_hits": 28}}},
 "created_at": "2026-12-01T10:30:00Z", "job_status": "done"}
```
`noise`, `filter` y `knowledge` son los conteos internos del filtro y del motor (objetos libres; la app muestra los que reconoce). Una estadística que todavía no existe (job sin terminar) va en `null`. 404 si no existe. **Implementado (día 5).**

## DELETE /documents/{id}
Sin cuerpo; 204 sin contenido. Borra el documento con sus oraciones, fragmentos, jobs y evidencias; los nodos y relaciones que solo sostenía ese documento (los que tienen evidencia en otros se quedan, con sus otras evidencias); sus vectores en Chroma y el archivo subido. 404 si no existe; 409 si su último job sigue `pending` o `processing`, o mientras se procesa cualquier otro documento (el grafo es compartido). **Implementado (día 7).**

## GET /jobs/{id}
```json
{"id": "9a3c…", "document_id": "d1f0…", "status": "processing", "stage": "extracting_knowledge",
 "progress": 62, "error": null}
```
`status`: `pending | processing | done | error`. Si es `error`, `error` trae el mensaje (sin secretos). `stage` y sus rangos de `progress` están en `ARCHITECTURE.md`. 404 si no existe. **Implementado (día 4).** Los jobs se procesan de uno en uno, **en orden de llegada, por un hilo dedicado con cola** (10 dic.): subir varios documentos seguidos nunca bloquea la API; los que esperan se ven como `pending`. Los jobs corren dentro del proceso del servidor (uno solo, sin `--workers`): si se reinicia a mitad de un documento, al arrancar ese job pasa a `error` con el mensaje "El servidor se reinició mientras se procesaba el documento; usa «Procesar de nuevo»".

## GET /graph?document_id=&status=&min_confidence=
`document_id` opcional; sin él se devuelve el grafo completo. Filtros opcionales sobre las **relaciones** (9 dic.; sin ellos, todo igual que antes): `status` (repetible: `?status=PROPOSED&status=ACCEPTED`) y `min_confidence` (0 a 1). Los nodos no se filtran: solo así se mantiene la forma del grafo. Formato Cytoscape:
```json
{"elements": {
  "nodes": [{"data": {"id": "n1", "type": "RULE", "label": "Duración mínima de la residencia",
                      "document_ids": ["d1f0…"]}}],
  "edges": [{"data": {"id": "r1", "source": "n1", "target": "n2", "type": "REQUIRES",
                      "status": "PROPOSED", "confidence": 0.86}}]}}
```
Con `document_id`, solo los nodos y relaciones con evidencia en ese documento (404 si no existe). Las relaciones `REJECTED` se incluyen con su estado, para que la app decida cómo pintarlas. El nodo raíz sintético del documento no se incluye por ahora; si se agrega, usará `type: "DOCUMENT"` (§15.2). **Implementado (día 5).**

## GET /nodes?q=&document_id=&type=&limit=
Búsqueda de nodos por nombre (9 dic.). `q` (obligatorio, mínimo 2 caracteres) se compara sin mayúsculas ni acentos con el nombre y los alias; `document_id` y `type` (`RULE | CONDITION | PROCESS | EXCEPTION | ENTITY`) acotan; `limit` de 1 a 100, por defecto 25. Primero los nombres que empiezan por `q`, luego los que lo contienen, luego los alias.
```json
[{"id": "n1", "type": "RULE", "name": "Duración mínima de la residencia", "description": "…", "document_ids": ["d1f0…"]}]
```
422 si `q` es muy corta o `type` no es válido; 404 si `document_id` no existe. La ruta `GET /nodes/{id}` no cambia.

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
{"status": "ACCEPTED"}      // ACCEPTED | REJECTED | PROPOSED (deshacer una revisión)
// 200: la relación completa (como GET /relations/{id})
```
La revisa una persona; `PROPOSED` deshace una revisión (8 dic.). 422 con otro valor, 404 si no existe. **Implementado (día 5).**

## POST /documents/{id}/relations/review
Revisa en lote las relaciones de un documento (9 dic.), con la misma lógica que `PATCH /relations/{id}`.
```json
// request
{"status": "ACCEPTED",          // ACCEPTED | REJECTED | PROPOSED
 "from_status": "PROPOSED",     // opcional, por defecto PROPOSED: solo cambia las que están en este estado
 "min_confidence": 0.8,         // opcional, por defecto 0
 "relation_ids": ["r1", "r2"]}  // opcional: solo estas (y que sean del documento)
// 200
{"updated": 12}
```
Las relaciones del documento son las que tienen evidencia en él. 404 si el documento no existe; 422 con otro estado o `min_confidence` fuera de 0 a 1.

## POST /ask
```json
// request
{"question": "¿Qué requisitos hay para iniciar la residencia?", "document_id": "d1f0…"}
// 200
{"answer": "Se requiere haber aprobado el 80 % de los créditos [1] …",
 "references": [{"document_id": "d1f0…", "document_title": "TecNM cap. 12", "page": 5,
                 "chunk_id": "c12", "quote": "haber aprobado el 80 % de los créditos"}],
 "nodes": ["n1", "n2"],
 "has_evidence": true}
```
`document_id` es opcional (sin él se busca en todo; 404 si no existe). Se recuperan los 5 fragmentos más cercanos (`query: <pregunta>` en Chroma) y, como contexto, sus nodos y los vecinos a 1 salto. El texto de `answer` no nombra archivos: marca los datos con `[1]`, `[2]`… y `references[k-1]` es la fuente de `[k]` (una por fragmento, ordenadas por su primera aparición en el texto; los marcadores que no se pudieron verificar se quitan). Cada referencia es una cita literal corta verificada contra su fragmento; si ninguna se sostiene, o el modelo no encuentra respuesta: `has_evidence: false`, `references: []`, `nodes: []` y `answer` = "No encontré evidencia en los documentos para responder esa pregunta.". 503 si el modelo de lenguaje no respondió. **Implementado (día 5).**

## Acceso desde el celular (red local o punto de acceso de Windows)

La PC es el único backend; el celular solo es el cliente. Dos formas de conectarlos:

- **Misma red Wi-Fi (router):** la PC y el celular en la misma Wi-Fi. La IP de la PC la da el router y puede cambiar.
- **La PC comparte internet (punto de acceso móvil de Windows):** el celular se conecta a la Wi-Fi que crea la PC; la PC queda siempre en `192.168.137.1`.

1. Arranca el backend para la red, desde `backend/`: `.\scripts\serve.ps1` (equivale a `uvicorn app.main:app --host 0.0.0.0 --port 8000` e imprime las URLs de cada adaptador).
2. Permite el puerto 8000 en el firewall. Si falta la regla, `serve.ps1` imprime el comando; se corre una vez como administrador: `New-NetFirewallRule -DisplayName "Sinapsia API" -Direction Inbound -Protocol TCP -LocalPort 8000 -Action Allow -Profile Any` (`-Profile Any` porque Windows suele clasificar el punto de acceso como red pública).
3. En la app, Ajustes → **Buscar la PC automáticamente**: prueba `GET /health` en la URL guardada, la puerta de enlace de la red, `10.0.2.2`, `192.168.137.1` y la subred del celular (/24), y guarda la primera que responda como Sinapsia. También se puede escribir a mano: `http://192.168.1.70:8000` (IP de `ipconfig`) o `http://192.168.137.1:8000`. En el emulador: `http://10.0.2.2:8000`.
4. Para probar desde el navegador del celular: `http://<IP de la PC>:8000/health` debe devolver `{"status": "ok", ...}`.
5. CORS: `CORS_ORIGINS` en `backend/.env` (por defecto vacío: ningún navegador puede llamar a la API desde otro origen). La app Android no lo necesita. Opcional: `API_TOKEN` en `.env`; si se define, toda petición debe traer la cabecera `X-Api-Token` (la app la manda desde Ajustes) y `/health` queda abierta.
