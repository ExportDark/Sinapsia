package com.sinapsia.app.data

import kotlinx.coroutines.delay
import java.util.UUID

/**
 * Demo mode (switch in Ajustes): sample data shaped like docs/API_CONTRACT.md, no network. Lets the app be shown
 * and developed without the backend. Jobs advance a stage on every poll.
 */
class DemoRepository(private val latencyMs: Long = 300) : SinapsiaRepository {
    private val docId = "demo-residencia"
    private val title = "TecNM cap. 12 Residencia Profesional"
    private val documents = mutableListOf(
        DocumentSummary(docId, title, "pdf", 24, "2026-12-01T10:30:00Z", "done", "demo-job-ok", null, 7, 6),
        // a failed upload, to try "Reintentar" without a backend
        DocumentSummary("demo-biblioteca", "Reglamento de la biblioteca", "text", 1, "2026-12-02T09:00:00Z", "error", "demo-job-error", "Gemini no respondió después de varios intentos", null, null),
    )
    private val jobs = mutableMapOf(
        "demo-job-ok" to JobOut("demo-job-ok", docId, "done", "saving", 100, null),
        "demo-job-error" to JobOut("demo-job-error", "demo-biblioteca", "error", "extracting_knowledge", 62, "Gemini no respondió después de varios intentos"),
    )

    private data class N(val id: String, val type: String, val name: String, val description: String, val attrs: Map<String, Any?>, val page: Int, val quote: String)
    private data class R(val id: String, val source: String, val type: String, val target: String, val explanation: String, val confidence: Double, val page: Int, val quote: String, var status: String = "PROPOSED")

    private val nodes = listOf(
        N("n1", "CONDITION", "Haber aprobado el 80 % de los créditos", "Requisito para solicitar la residencia.", mapOf("porcentaje" to "80 %"), 5, "haber aprobado el 80 % de los créditos"),
        N("n2", "PROCESS", "Solicitud de la residencia profesional", "El estudiante solicita la residencia ante la División de Estudios Profesionales.", emptyMap(), 5, "El estudiante solicita la residencia"),
        N("n3", "RULE", "Duración mínima de la residencia", "La residencia dura al menos cuatro meses.", mapOf("plazo" to "4 meses"), 6, "tendrá una duración mínima de cuatro meses"),
        N("n4", "ENTITY", "División de Estudios Profesionales", "Área que recibe y registra las solicitudes.", emptyMap(), 5, "la División de Estudios Profesionales"),
        N("n5", "PROCESS", "Registro del anteproyecto", "La división registra el anteproyecto aprobado.", emptyMap(), 7, "registra el anteproyecto"),
        N("n6", "EXCEPTION", "Residencia en el extranjero", "La duración puede ajustarse cuando la residencia es en el extranjero.", emptyMap(), 6, "salvo cuando la residencia se realice en el extranjero"),
        N("n7", "ENTITY", "Estudiante", "Quien realiza la residencia.", emptyMap(), 5, "El estudiante"),
    )
    private val relations = mutableListOf(
        R("r1", "n2", "REQUIRES", "n1", "La solicitud exige haber cubierto el 80 % de los créditos.", 0.86, 5, "haber aprobado el 80 % de los créditos"),
        R("r2", "n2", "INVOLVES", "n4", "La división recibe la solicitud.", 0.8, 5, "ante la División de Estudios Profesionales"),
        R("r3", "n2", "PRECEDES", "n5", "Primero se solicita y después se registra el anteproyecto.", 0.7, 7, "registra el anteproyecto"),
        R("r4", "n6", "EXCEPTION_TO", "n3", "La duración cambia si la residencia es en el extranjero.", 0.75, 6, "salvo cuando la residencia se realice en el extranjero"),
        R("r5", "n2", "INVOLVES", "n7", "El estudiante presenta la solicitud.", 0.9, 5, "El estudiante solicita la residencia"),
        R("r6", "n5", "INVOLVES", "n4", "La división registra el anteproyecto.", 0.8, 7, "registra el anteproyecto"),
    )

    private fun evidence(page: Int, quote: String) = EvidenceOut(docId, title, "c$page", page, quote)

    private fun relationOut(r: R): RelationOut {
        val s = nodes.first { it.id == r.source }
        val t = nodes.first { it.id == r.target }
        return RelationOut(r.id, r.type, NodeRef(s.id, s.name, s.type), NodeRef(t.id, t.name, t.type), r.explanation, r.confidence, "chunk", r.status, listOf(evidence(r.page, r.quote)))
    }

    private fun newJob(doc: String = UUID.randomUUID().toString()): Accepted {
        val job = UUID.randomUUID().toString()
        jobs[job] = JobOut(job, doc, "pending", null, 0, null)
        return Accepted(doc, job)
    }

    override suspend fun uploadPdf(fileName: String, bytes: ByteArray, title: String?): Accepted {
        delay(latencyMs)
        val accepted = newJob()
        documents.add(0, DocumentSummary(accepted.document_id, title?.ifBlank { null } ?: fileName.removeSuffix(".pdf"), "pdf", 1, "2026-12-03T12:00:00Z", "pending", accepted.job_id))
        return accepted
    }

    override suspend fun uploadText(title: String?, text: String): Accepted {
        delay(latencyMs)
        val accepted = newJob()
        documents.add(0, DocumentSummary(accepted.document_id, title?.ifBlank { null } ?: "Texto pegado", "text", 1, "2026-12-03T12:00:00Z", "pending", accepted.job_id))
        return accepted
    }

    override suspend fun documents(): List<DocumentSummary> {
        delay(latencyMs)
        return documents.toList()
    }

    override suspend fun document(id: String): DocumentDetail {
        delay(latencyMs)
        val d = documents.firstOrNull { it.id == id } ?: error("El documento no existe")
        val stats = if (id == docId) DocumentStats(412, 58, 8.1, nodes.size, relations.size, 3) else DocumentStats(null, null, null, 0, 0, 0)
        return DocumentDetail(d.id, d.title, d.source_type, null, d.page_count, stats, d.created_at, d.job_status)
    }

    private fun requireIdle(id: String): Int {
        val i = documents.indexOfFirst { it.id == id }
        if (i < 0) error("El documento no existe")
        if (documents[i].job_status in setOf("pending", "processing")) error("El documento todavía se está procesando")
        return i
    }

    override suspend fun retryDocument(id: String): Accepted {
        delay(latencyMs)
        val i = requireIdle(id)
        val accepted = newJob(id)
        documents[i] = documents[i].copy(job_status = "pending", job_id = accepted.job_id, job_error = null)
        return accepted
    }

    override suspend fun deleteDocument(id: String) {
        delay(latencyMs)
        documents.removeAt(requireIdle(id))
    }

    override suspend fun job(id: String): JobOut {
        delay(latencyMs)
        val job = jobs[id] ?: error("El job no existe")
        val stages = listOf("extracting", "segmenting", "embedding", "classifying", "extracting_knowledge", "linking", "saving")
        val next = if (job.finished) job else {
            val progress = minOf(job.progress + 15, 100)
            val stage = stages[minOf(progress * stages.size / 101, stages.size - 1)]
            job.copy(status = if (progress == 100) "done" else "processing", stage = stage, progress = progress)
        }
        jobs[id] = next
        val i = documents.indexOfFirst { it.id == next.document_id }
        if (i >= 0) {
            documents[i] = documents[i].copy(
                job_status = next.status,
                nodes = if (next.status == "done") nodes.size else null,
                relations = if (next.status == "done") relations.size else null,
            )
        }
        return next
    }

    override suspend fun graph(documentId: String?): GraphOut {
        delay(latencyMs)
        if (documentId != null && documentId != docId) return GraphOut(GraphElements(emptyList(), emptyList()))
        return GraphOut(
            GraphElements(
                nodes.map { GraphNode(GraphNodeData(it.id, it.type, it.name, listOf(docId))) },
                relations.map { GraphEdge(GraphEdgeData(it.id, it.source, it.target, it.type, it.status, it.confidence)) },
            ),
        )
    }

    override suspend fun node(id: String): NodeOut {
        delay(latencyMs)
        val n = nodes.firstOrNull { it.id == id } ?: error("El nodo no existe")
        val rels = relations.filter { it.source == id || it.target == id }.map { r ->
            val out = r.source == id
            val other = nodes.first { it.id == if (out) r.target else r.source }
            NodeRelationOut(r.id, r.type, if (out) "out" else "in", other.id, other.name, r.status)
        }
        return NodeOut(n.id, n.type, n.name, n.description, n.attrs, emptyList(), listOf(evidence(n.page, n.quote)), rels)
    }

    override suspend fun impact(nodeId: String, depth: Int, direction: String): ImpactOut {
        delay(latencyMs)
        if (nodes.none { it.id == nodeId }) error("El nodo no existe")
        fun walk(incoming: Boolean): List<ReachedOut> {
            val seen = mutableSetOf(nodeId)
            val found = mutableListOf<ReachedOut>()
            var frontier = listOf(listOf(nodeId))
            for (distance in 1..depth.coerceIn(1, 5)) {
                val next = mutableListOf<List<String>>()
                for (path in frontier) {
                    val edges = relations.filter { it.status != "REJECTED" && (if (incoming) it.target else it.source) == path.last() }
                        .sortedWith(compareBy({ if (incoming) it.source else it.target }, { it.type }))
                    for (r in edges) {
                        val other = if (incoming) r.source else r.target
                        if (!seen.add(other)) continue
                        val n = nodes.first { it.id == other }
                        found += ReachedOut(n.id, n.name, n.type, distance, path + other, r.type)
                        next += listOf(path + other)
                    }
                }
                frontier = next
            }
            return found
        }
        return ImpactOut(
            nodeId, depth,
            if (direction == "dependents" || direction == "both") walk(true) else emptyList(),
            if (direction == "affected" || direction == "both") walk(false) else emptyList(),
        )
    }

    override suspend fun relation(id: String): RelationOut {
        delay(latencyMs)
        return relationOut(relations.firstOrNull { it.id == id } ?: error("La relación no existe"))
    }

    override suspend fun setRelationStatus(id: String, status: String): RelationOut {
        delay(latencyMs)
        val r = relations.firstOrNull { it.id == id } ?: error("La relación no existe")
        r.status = status
        return relationOut(r)
    }

    override suspend fun ask(question: String, documentId: String?): AskOut {
        delay(latencyMs * 3)
        val q = question.lowercase()
        return if ("residencia" in q || "requisito" in q || "crédito" in q || "credito" in q) {
            AskOut(
                "Para solicitar la residencia se requiere haber aprobado el 80 % de los créditos [$title, p. 5]. " +
                    "La residencia dura al menos cuatro meses [$title, p. 6].",
                listOf(
                    ReferenceOut(docId, title, 5, "c5", "haber aprobado el 80 % de los créditos"),
                    ReferenceOut(docId, title, 6, "c6", "tendrá una duración mínima de cuatro meses"),
                ),
                listOf("n1", "n2", "n3"),
                true,
            )
        } else {
            AskOut("No encontré evidencia en los documentos para responder esa pregunta.", emptyList(), emptyList(), false)
        }
    }
}
