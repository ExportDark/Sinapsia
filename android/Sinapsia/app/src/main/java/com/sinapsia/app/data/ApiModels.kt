package com.sinapsia.app.data

import com.google.gson.Gson
import com.google.gson.TypeAdapter
import com.google.gson.TypeAdapterFactory
import com.google.gson.reflect.TypeToken
import com.google.gson.stream.JsonReader
import com.google.gson.stream.JsonWriter
import java.lang.reflect.Modifier

// Shapes of docs/API_CONTRACT.md. Gson fills them by reflection, so optional fields are nullable.

/**
 * Gson builds objects without running the constructor: a list or map missing from the JSON (an older backend, or
 * another server answering on that port) arrives as null in a field Kotlin declared non-null, and the crash comes
 * later, far from the cause. After reading any model of this package, null lists and maps become empty ones.
 */
class EmptyCollectionsFactory : TypeAdapterFactory {
    override fun <T> create(gson: Gson, type: TypeToken<T>): TypeAdapter<T>? {
        if (!type.rawType.name.startsWith("com.sinapsia.app.data.")) return null
        val delegate = gson.getDelegateAdapter(this, type)
        return object : TypeAdapter<T>() {
            override fun write(out: JsonWriter, value: T?) = delegate.write(out, value)

            override fun read(reader: JsonReader): T? = delegate.read(reader)?.also(::fillCollections)
        }
    }

    private fun fillCollections(model: Any) {
        for (field in model.javaClass.declaredFields) {
            if (Modifier.isStatic(field.modifiers)) continue
            val empty: Any = when {
                List::class.java.isAssignableFrom(field.type) -> emptyList<Any>()
                Map::class.java.isAssignableFrom(field.type) -> emptyMap<Any, Any>()
                else -> continue
            }
            field.isAccessible = true
            if (field.get(model) == null) field.set(model, empty)
        }
    }
}

val apiGson: Gson = com.google.gson.GsonBuilder().registerTypeAdapterFactory(EmptyCollectionsFactory()).create()

data class Accepted(val document_id: String, val job_id: String)

data class TextIn(val title: String?, val text: String)

data class DocumentSummary(
    val id: String,
    val title: String,
    val source_type: String,
    val page_count: Int,
    val created_at: String,
    val job_status: String?,
    val job_id: String? = null, // the latest job: reopens its progress
    val job_error: String? = null,
    val nodes: Int? = null,
    val relations: Int? = null,
)

data class DocumentStats(
    val sentences: Int?,
    val chunks: Int?,
    val filtered_pct: Double?,
    val nodes: Int?,
    val relations: Int?,
    val relations_dropped_bad_quote: Int?,
    val noise: Int? = null,
    val filter: Map<String, Any?>? = null, // free-form counts of the classifier filter
    val knowledge: Map<String, Any?>? = null, // engine counters and LLM usage
)

data class DocumentDetail(
    val id: String,
    val title: String,
    val source_type: String,
    val filename: String?,
    val page_count: Int,
    val stats: DocumentStats,
    val created_at: String,
    val job_status: String?,
)

data class JobOut(
    val id: String,
    val document_id: String,
    val status: String, // pending | processing | done | error
    val stage: String?,
    val progress: Int,
    val error: String?,
) {
    val finished: Boolean get() = status == "done" || status == "error"
}

data class GraphNodeData(val id: String, val type: String, val label: String, val document_ids: List<String>)

data class GraphEdgeData(
    val id: String,
    val source: String,
    val target: String,
    val type: String,
    val status: String,
    val confidence: Double,
)

data class GraphNode(val data: GraphNodeData)

data class GraphEdge(val data: GraphEdgeData)

data class GraphElements(val nodes: List<GraphNode>, val edges: List<GraphEdge>)

data class GraphOut(val elements: GraphElements)

data class EvidenceOut(
    val document_id: String,
    val document_title: String,
    val chunk_id: String?,
    val page: Int,
    val quote: String,
)

data class NodeRelationOut(
    val id: String,
    val type: String,
    val direction: String, // out | in
    val other_node_id: String,
    val other_node_name: String,
    val status: String,
)

data class NodeOut(
    val id: String,
    val type: String,
    val name: String,
    val description: String,
    val attributes: Map<String, Any?>,
    val aliases: List<String>,
    val evidences: List<EvidenceOut>,
    val relations: List<NodeRelationOut>,
)

data class NodeRef(val id: String, val name: String, val type: String)

data class RelationOut(
    val id: String,
    val type: String,
    val source: NodeRef,
    val target: NodeRef,
    val explanation: String,
    val confidence: Double,
    val origin: String,
    val status: String,
    val evidences: List<EvidenceOut>,
)

data class StatusIn(val status: String)

data class ReviewIn(val status: String, val from_status: String, val relation_ids: List<String>)

data class ReviewOut(val updated: Int)

data class AskIn(val question: String, val document_id: String?)

data class ReferenceOut(
    val document_id: String,
    val document_title: String,
    val page: Int,
    val chunk_id: String,
    val quote: String,
)

data class AskOut(
    val answer: String,
    val references: List<ReferenceOut>,
    val nodes: List<String>,
    val has_evidence: Boolean,
)

data class ReachedOut(
    val id: String,
    val name: String,
    val type: String,
    val distance: Int,
    val path: List<String>,
    val relation_type: String,
)

data class ImpactOut(val node_id: String, val depth: Int, val dependents: List<ReachedOut>, val affected: List<ReachedOut>)
