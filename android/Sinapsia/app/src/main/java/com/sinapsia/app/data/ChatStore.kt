package com.sinapsia.app.data

import com.google.gson.Gson
import com.google.gson.reflect.TypeToken
import java.io.File

/** One line of a conversation, as it is saved on the phone. */
data class ChatMessage(
    val kind: String, // question | answer | failure
    val text: String,
    val references: List<ReferenceOut> = emptyList(),
    val nodes: List<String> = emptyList(),
    val has_evidence: Boolean = true,
    val question: String? = null, // on a failure: the question to ask again
)

/** The conversations survive leaving the screen, rotating and closing the app: one JSON file per scope (a document or all). */
class ChatStore(private val dir: File, private val limit: Int = 100) {
    private val gson = Gson()
    private val type = object : TypeToken<List<ChatMessage>>() {}.type

    private fun file(documentId: String?) = File(dir, (documentId ?: "global").filter { it.isLetterOrDigit() || it == '-' } + ".json")

    fun load(documentId: String?): List<ChatMessage> = try {
        file(documentId).takeIf { it.exists() }?.let { gson.fromJson<List<ChatMessage>>(it.readText(), type) } ?: emptyList()
    } catch (_: Exception) {
        emptyList() // a damaged file is a fresh conversation
    }

    fun save(documentId: String?, messages: List<ChatMessage>) {
        dir.mkdirs()
        file(documentId).writeText(gson.toJson(messages.takeLast(limit)))
    }

    fun clear(documentId: String?) {
        file(documentId).delete()
    }
}
