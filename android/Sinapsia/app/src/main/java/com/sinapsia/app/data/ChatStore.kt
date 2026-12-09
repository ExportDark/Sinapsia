package com.sinapsia.app.data

import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateListOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.setValue
import com.google.gson.Gson
import com.google.gson.reflect.TypeToken
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.CoroutineDispatcher
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.launch
import java.io.File
import java.util.UUID

/** One line of a conversation, as it is saved on the phone. */
data class ChatMessage(
    val kind: String, // question | answer | failure
    val text: String,
    val references: List<ReferenceOut> = emptyList(),
    val nodes: List<String> = emptyList(),
    val has_evidence: Boolean = true,
    val question: String? = null, // on a failure: the question to ask again
    val id: String = UUID.randomUUID().toString(), // a stable key for the list: its state must follow the message
)

/**
 * Gson builds objects without running the constructor, so a field missing from an older file arrives as null in
 * a non-null Kotlin property (and crashes the screen later). This puts the defaults back.
 */
@Suppress("USELESS_CAST", "UNCHECKED_CAST")
internal fun ChatMessage.sanitized(): ChatMessage {
    val refs = (references as List<ReferenceOut>?) ?: emptyList()
    return copy(
        text = (text as String?) ?: "",
        kind = (kind as String?) ?: "answer",
        references = refs,
        nodes = (nodes as List<String>?) ?: emptyList(),
        // an answer with sources always had evidence (the field did not exist in the first versions of the file)
        has_evidence = has_evidence || refs.isNotEmpty(),
        id = (id as String?) ?: UUID.randomUUID().toString(),
    )
}

/** The conversations survive leaving the screen, rotating and closing the app: one JSON file per scope (a document or all). */
class ChatStore(private val dir: File, private val limit: Int = 100) {
    private val gson = Gson()
    private val type = object : TypeToken<List<ChatMessage>>() {}.type

    private fun file(documentId: String?) = File(dir, (documentId ?: "global").filter { it.isLetterOrDigit() || it == '-' } + ".json")

    fun load(documentId: String?): List<ChatMessage> = try {
        file(documentId).takeIf { it.exists() }?.let { gson.fromJson<List<ChatMessage>?>(it.readText(), type)?.map { m -> m.sanitized() } } ?: emptyList()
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

/** A conversation that lives as long as the app: the screen only shows it. */
class Conversation(val documentId: String?, initial: List<ChatMessage>) {
    val items = mutableStateListOf<ChatMessage>().apply { addAll(initial) }
    var asking by mutableStateOf(false)
        internal set
}

/**
 * The questions run here, not in the screen: leaving the screen (another tab, a node chip, rotating) no longer
 * cancels a request that can take a minute, and its answer is saved when it arrives.
 */
class ChatSessions(
    private val store: ChatStore,
    private val scope: CoroutineScope,
    // one writer at a time, off the main thread: the files are written in the order the changes were made
    private val io: CoroutineDispatcher = Dispatchers.IO.limitedParallelism(1),
) {
    private fun persist(conversation: Conversation) {
        val snapshot = conversation.items.toList() // copied here, on the thread that owns the list
        scope.launch(io) { store.save(conversation.documentId, snapshot) }
    }

    private val open = mutableMapOf<String, Conversation>()
    private val names = mutableMapOf<String, String>() // node id -> name, so a chip is not fetched again when it scrolls back

    fun conversation(documentId: String?): Conversation =
        open.getOrPut(documentId ?: "") { Conversation(documentId, store.load(documentId)) }

    fun ask(conversation: Conversation, repository: SinapsiaRepository, text: String, showQuestion: Boolean = true) {
        if (text.isBlank() || conversation.asking) return
        if (showQuestion) conversation.items += ChatMessage("question", text)
        conversation.asking = true
        persist(conversation)
        scope.launch {
            val message = try {
                val answer = repository.ask(text, conversation.documentId)
                ChatMessage("answer", answer.answer, answer.references, answer.nodes, answer.has_evidence)
            } catch (e: CancellationException) {
                throw e
            } catch (e: Exception) {
                if (e is kotlinx.coroutines.CancellationException) throw e
                ChatMessage("failure", userMessage(e), question = text)
            }
            conversation.items += message
            conversation.asking = false
            persist(conversation)
        }
    }

    fun remove(conversation: Conversation, message: ChatMessage) {
        conversation.items.remove(message)
        persist(conversation)
    }

    fun clear(conversation: Conversation) {
        conversation.items.clear()
        scope.launch(io) { store.clear(conversation.documentId) }
    }

    suspend fun nodeName(repository: SinapsiaRepository, id: String): String? =
        names[id] ?: runCatching { repository.node(id).name }.getOrNull()?.also { names[id] = it }
}
