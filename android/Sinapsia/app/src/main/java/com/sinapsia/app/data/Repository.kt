package com.sinapsia.app.data

/** What the screens need. Two implementations: the real backend (on the PC) and the demo mode (sample data, no network). */
interface SinapsiaRepository {
    suspend fun uploadPdf(fileName: String, bytes: ByteArray, title: String?): Accepted
    suspend fun uploadText(title: String?, text: String): Accepted
    suspend fun documents(): List<DocumentSummary>
    suspend fun document(id: String): DocumentDetail
    suspend fun retryDocument(id: String): Accepted
    suspend fun deleteDocument(id: String)
    suspend fun job(id: String): JobOut
    suspend fun graph(documentId: String?): GraphOut
    suspend fun node(id: String): NodeOut
    /** What depends on the node (`dependents`) and what it affects (`affected`); direction: dependents | affected | both. */
    suspend fun impact(nodeId: String, depth: Int, direction: String): ImpactOut
    suspend fun relation(id: String): RelationOut
    suspend fun setRelationStatus(id: String, status: String): RelationOut

    /**
     * Sets the status of the relations [ids] of a document that are in [fromStatus]; returns how many changed.
     * The backend does it in one call; this default (the demo) goes one by one.
     */
    suspend fun reviewRelations(documentId: String, ids: List<String>, status: String, fromStatus: String): Int {
        ids.forEach { setRelationStatus(it, status) }
        return ids.size
    }
    suspend fun ask(question: String, documentId: String?): AskOut
}

const val MAX_PDF_BYTES = 20 * 1024 * 1024 // same limit as the backend (DECISIONS §15.10)
const val MAX_TEXT_BYTES = 2 * 1024 * 1024 // pasted text, UTF-8: same limit as the backend
