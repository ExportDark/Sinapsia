package com.sinapsia.app.data

/** What the screens need. Two implementations: the real backend and the demo mode (sample data, no network). */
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
    suspend fun relation(id: String): RelationOut
    suspend fun setRelationStatus(id: String, status: String): RelationOut
    suspend fun ask(question: String, documentId: String?): AskOut
}

const val MAX_PDF_BYTES = 20 * 1024 * 1024 // same limit as the backend (DECISIONS §15.10)
