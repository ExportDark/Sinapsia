package com.sinapsia.app.ui

import android.content.Intent
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ExperimentalLayoutApi
import androidx.compose.foundation.layout.FlowRow
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.imePadding
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.widthIn
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.itemsIndexed
import androidx.compose.foundation.lazy.rememberLazyListState
import androidx.compose.foundation.text.KeyboardActions
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.Send
import androidx.compose.material.icons.filled.ContentCopy
import androidx.compose.material.icons.filled.DeleteSweep
import androidx.compose.material.icons.filled.QuestionAnswer
import androidx.compose.material.icons.filled.Share
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.AssistChip
import androidx.compose.material3.Card
import androidx.compose.material3.CardDefaults
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.LinearProgressIndicator
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Scaffold
import androidx.compose.material3.SnackbarHost
import androidx.compose.material3.SnackbarHostState
import androidx.compose.material3.SuggestionChip
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateListOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.produceState
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalClipboardManager
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.AnnotatedString
import androidx.compose.ui.text.SpanStyle
import androidx.compose.ui.text.buildAnnotatedString
import androidx.compose.ui.text.font.FontStyle
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.ImeAction
import androidx.compose.ui.text.withStyle
import androidx.compose.ui.unit.dp
import com.sinapsia.app.data.ChatMessage
import com.sinapsia.app.data.ChatStore
import com.sinapsia.app.data.SinapsiaRepository
import com.sinapsia.app.data.userMessage
import kotlinx.coroutines.launch

/** Neutral to the domain: they only ask for what the extraction keeps (DECISIONS §8). */
private val SUGGESTIONS = listOf(
    "¿Qué requisitos se mencionan?",
    "¿Qué excepciones hay y a qué reglas afectan?",
    "¿Qué pasos hay que seguir y en qué orden?",
)

private val CITATION = Regex("\\[[^\\[\\]]+]")

/** The answer with its [documento, p. N] citations in bold, so they stand out from the text. */
internal fun highlightCitations(text: String, color: androidx.compose.ui.graphics.Color): AnnotatedString = buildAnnotatedString {
    var last = 0
    for (match in CITATION.findAll(text)) {
        append(text.substring(last, match.range.first))
        withStyle(SpanStyle(fontWeight = FontWeight.SemiBold, color = color)) { append(match.value) }
        last = match.range.last + 1
    }
    append(text.substring(last))
}

/** Questions answered only from the documents, with [documento, p. N] references (DECISIONS §8). */
@OptIn(ExperimentalLayoutApi::class)
@Composable
fun AskScreen(
    repository: SinapsiaRepository,
    chats: ChatStore,
    documentId: String?,
    onNode: (String) -> Unit,
    onOpenDocument: (String) -> Unit,
    onSettings: () -> Unit,
    onBack: (() -> Unit)?,
) {
    val items = remember(documentId) { mutableStateListOf<ChatMessage>().apply { addAll(chats.load(documentId)) } }
    var question by rememberSaveable { mutableStateOf("") }
    var asking by remember { mutableStateOf(false) }
    var confirmClear by remember { mutableStateOf(false) }
    val scope = rememberCoroutineScope()
    val list = rememberLazyListState()
    val snackbar = remember { SnackbarHostState() }
    val title by produceState("Preguntas", repository, documentId) {
        if (documentId != null) value = runCatching { "Preguntas · ${repository.document(documentId).title}" }.getOrDefault("Preguntas (este documento)")
    }
    LaunchedEffect(items.size) {
        chats.save(documentId, items.toList())
        if (items.isNotEmpty()) list.animateScrollToItem(items.size - 1)
    }

    fun ask(text: String, showQuestion: Boolean = true) {
        if (text.isBlank() || asking) return
        if (showQuestion) items += ChatMessage("question", text)
        asking = true
        scope.launch {
            items += try {
                val answer = repository.ask(text, documentId)
                ChatMessage("answer", answer.answer, answer.references, answer.nodes, answer.has_evidence)
            } catch (e: Exception) {
                ChatMessage("failure", userMessage(e), question = text)
            }
            asking = false
        }
    }

    fun send() {
        val text = question.trim()
        if (text.isEmpty()) return
        question = ""
        ask(text)
    }

    Scaffold(
        topBar = {
            SinapsiaTopBar(title, onBack) {
                if (items.isNotEmpty()) {
                    IconButton(onClick = { confirmClear = true }) { Icon(Icons.Filled.DeleteSweep, "Borrar la conversación") }
                }
            }
        },
        snackbarHost = { SnackbarHost(snackbar) },
    ) { padding ->
        Box(Modifier.fillMaxSize().padding(padding), contentAlignment = Alignment.TopCenter) {
            Column(Modifier.readableWidth().fillMaxSize().imePadding()) {
                Box(Modifier.weight(1f)) {
                    if (items.isEmpty()) {
                        Column(
                            Modifier.fillMaxSize().padding(24.dp),
                            verticalArrangement = Arrangement.spacedBy(12.dp, Alignment.CenterVertically),
                            horizontalAlignment = Alignment.CenterHorizontally,
                        ) {
                            Icon(Icons.Filled.QuestionAnswer, null, modifier = Modifier.padding(4.dp), tint = MaterialTheme.colorScheme.outline)
                            Text("Pregunta sobre tus documentos", style = MaterialTheme.typography.titleMedium)
                            Text(
                                "Las respuestas salen solo de los documentos y citan la página.",
                                style = MaterialTheme.typography.bodyMedium,
                                color = MaterialTheme.colorScheme.onSurfaceVariant,
                            )
                            FlowRow(horizontalArrangement = Arrangement.spacedBy(8.dp), verticalArrangement = Arrangement.spacedBy(4.dp)) {
                                SUGGESTIONS.forEach { s -> SuggestionChip(onClick = { ask(s) }, label = { Text(s) }) }
                            }
                        }
                    }
                    if (items.isNotEmpty()) LazyColumn(
                        state = list,
                        contentPadding = PaddingValues(16.dp),
                        verticalArrangement = Arrangement.spacedBy(12.dp),
                        modifier = Modifier.fillMaxSize(),
                    ) {
                        itemsIndexed(items) { _, item ->
                            when (item.kind) {
                                "question" -> Bubble(AnnotatedString(item.text), mine = true)
                                "answer" -> AnswerBubble(repository, item, onNode, onOpenDocument) { msg ->
                                    scope.launch { snackbar.showSnackbar(msg) }
                                }
                                else -> FailureRow(
                                    item,
                                    asking,
                                    onRetry = {
                                        items.remove(item)
                                        item.question?.let { ask(it, showQuestion = false) }
                                    },
                                    onSettings = onSettings,
                                )
                            }
                        }
                    }
                }
                if (asking) {
                    LinearProgressIndicator(Modifier.fillMaxWidth())
                    Text(
                        "Buscando en los documentos y consultando al modelo…",
                        style = MaterialTheme.typography.bodySmall,
                        color = MaterialTheme.colorScheme.onSurfaceVariant,
                        modifier = Modifier.padding(horizontal = 16.dp, vertical = 4.dp),
                    )
                }
                Row(Modifier.fillMaxWidth().padding(8.dp), verticalAlignment = Alignment.CenterVertically) {
                    OutlinedTextField(
                        question, { question = it.replace('\n', ' ') }, placeholder = { Text("Escribe tu pregunta") },
                        modifier = Modifier.weight(1f), maxLines = 4,
                        keyboardOptions = KeyboardOptions(imeAction = ImeAction.Send),
                        keyboardActions = KeyboardActions(onSend = { if (question.isNotBlank() && !asking) send() }),
                    )
                    IconButton(onClick = ::send, enabled = question.isNotBlank() && !asking) {
                        Icon(Icons.AutoMirrored.Filled.Send, contentDescription = "Enviar")
                    }
                }
            }
        }
    }

    if (confirmClear) {
        AlertDialog(
            onDismissRequest = { confirmClear = false },
            title = { Text("¿Borrar la conversación?") },
            text = { Text("Se borran las preguntas y respuestas guardadas en este celular. Los documentos no cambian.") },
            confirmButton = {
                TextButton(onClick = {
                    items.clear()
                    chats.clear(documentId)
                    confirmClear = false
                }) { Text("Borrar", color = MaterialTheme.colorScheme.error) }
            },
            dismissButton = { TextButton(onClick = { confirmClear = false }) { Text("Cancelar") } },
        )
    }
}

@Composable
private fun Bubble(text: AnnotatedString, mine: Boolean) {
    Row(Modifier.fillMaxWidth(), horizontalArrangement = if (mine) Arrangement.End else Arrangement.Start) {
        Card(
            colors = CardDefaults.cardColors(
                containerColor = if (mine) MaterialTheme.colorScheme.primaryContainer else MaterialTheme.colorScheme.surfaceContainerHigh,
            ),
            modifier = Modifier.widthIn(max = 420.dp),
        ) { Text(text, Modifier.padding(12.dp)) }
    }
}

@Composable
private fun FailureRow(item: ChatMessage, asking: Boolean, onRetry: () -> Unit, onSettings: () -> Unit) {
    Column(verticalArrangement = Arrangement.spacedBy(4.dp)) {
        Text(item.text, color = MaterialTheme.colorScheme.error)
        errorAdvice(item.text)?.let { Text(it, style = MaterialTheme.typography.bodySmall) }
        Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
            if (item.question != null) OutlinedButton(onClick = onRetry, enabled = !asking) { Text("Reintentar") }
            OutlinedButton(onClick = onSettings) { Text("Ajustes") }
        }
    }
}

@OptIn(ExperimentalLayoutApi::class)
@Composable
private fun AnswerBubble(
    repository: SinapsiaRepository,
    answer: ChatMessage,
    onNode: (String) -> Unit,
    onOpenDocument: (String) -> Unit,
    notify: (String) -> Unit,
) {
    val clipboard = LocalClipboardManager.current
    val context = LocalContext.current
    Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
        Bubble(highlightCitations(answer.text, MaterialTheme.colorScheme.primary), mine = false)
        if (!answer.has_evidence) {
            Text("Sin evidencia en los documentos.", style = MaterialTheme.typography.labelSmall, color = MaterialTheme.colorScheme.error)
        }
        answer.references.forEach { ref ->
            Card(Modifier.fillMaxWidth().padding(start = 16.dp).clickable { onOpenDocument(ref.document_id) }) {
                Column(Modifier.padding(10.dp), verticalArrangement = Arrangement.spacedBy(2.dp)) {
                    Text("${ref.document_title}, p. ${ref.page}", style = MaterialTheme.typography.labelMedium, color = MaterialTheme.colorScheme.primary)
                    Text("«${ref.quote}»", fontStyle = FontStyle.Italic, style = MaterialTheme.typography.bodySmall)
                }
            }
        }
        if (answer.nodes.isNotEmpty()) {
            Text("Elementos usados", style = MaterialTheme.typography.labelMedium, modifier = Modifier.padding(start = 16.dp))
            FlowRow(Modifier.padding(start = 16.dp), horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                answer.nodes.take(6).forEach { id ->
                    val name by produceState<String?>(null, id) { value = runCatching { repository.node(id).name }.getOrNull() }
                    name?.let { AssistChip(onClick = { onNode(id) }, label = { Text(it, maxLines = 1) }) }
                }
            }
        }
        Row(Modifier.padding(start = 8.dp)) {
            IconButton(onClick = {
                clipboard.setText(AnnotatedString(answer.text))
                notify("Respuesta copiada")
            }) { Icon(Icons.Filled.ContentCopy, "Copiar la respuesta") }
            IconButton(onClick = {
                val text = buildString {
                    append(answer.text)
                    answer.references.forEach { append("\n— ${it.document_title}, p. ${it.page}: «${it.quote}»") }
                }
                val send = Intent(Intent.ACTION_SEND).setType("text/plain").putExtra(Intent.EXTRA_TEXT, text)
                context.startActivity(Intent.createChooser(send, "Compartir la respuesta"))
            }) { Icon(Icons.Filled.Share, "Compartir la respuesta") }
        }
    }
}
