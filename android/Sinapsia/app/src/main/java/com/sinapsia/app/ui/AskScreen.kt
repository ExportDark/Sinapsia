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
import androidx.compose.foundation.layout.consumeWindowInsets
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.imePadding
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.widthIn
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.foundation.lazy.itemsIndexed
import androidx.compose.foundation.lazy.rememberLazyListState
import androidx.compose.foundation.text.KeyboardActions
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.Send
import androidx.compose.material.icons.filled.ContentCopy
import androidx.compose.material.icons.filled.DeleteSweep
import androidx.compose.material.icons.filled.ExpandLess
import androidx.compose.material.icons.filled.ExpandMore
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
import androidx.compose.runtime.mutableIntStateOf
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
import androidx.compose.ui.text.LinkAnnotation
import androidx.compose.ui.text.TextLinkStyles
import androidx.compose.ui.text.style.TextDecoration
import androidx.compose.ui.text.withLink
import androidx.compose.ui.text.SpanStyle
import androidx.compose.ui.text.buildAnnotatedString
import androidx.compose.ui.text.font.FontStyle
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.ImeAction
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.text.withStyle
import androidx.compose.ui.unit.dp
import com.sinapsia.app.data.ChatMessage
import com.sinapsia.app.data.ChatSessions
import com.sinapsia.app.data.ReferenceOut
import com.sinapsia.app.data.SinapsiaRepository
import kotlinx.coroutines.launch

/** Neutral to the domain: they only ask for what the extraction keeps (DECISIONS §8). */
private val SUGGESTIONS = listOf(
    "¿Qué requisitos se mencionan?",
    "¿Qué excepciones hay y a qué reglas afectan?",
    "¿Qué pasos hay que seguir y en qué orden?",
)

private val CITATION = Regex("\\[[^\\[\\]]+]")
private val ONLY_NUMBERS = Regex("\\[\\s*\\d+(\\s*,\\s*\\d+)*\\s*]")
private val NUMBER = Regex("\\d+")

/**
 * The answer with its numbered citations ([1], [1, 2]) in bold, so they stand out from the text. With `onCitation`
 * every number becomes a link that opens that source; old saved answers with `[Doc, p. 5]` just stay in bold.
 */
internal fun highlightCitations(
    text: String,
    color: androidx.compose.ui.graphics.Color,
    onCitation: ((Int) -> Unit)? = null,
): AnnotatedString = buildAnnotatedString {
    var last = 0
    for (match in CITATION.findAll(text)) {
        append(text.substring(last, match.range.first))
        withStyle(SpanStyle(fontWeight = FontWeight.SemiBold, color = color)) {
            if (onCitation == null || !ONLY_NUMBERS.matches(match.value)) {
                append(match.value)
            } else {
                var from = 0
                for (number in NUMBER.findAll(match.value)) {
                    append(match.value.substring(from, number.range.first))
                    val n = number.value.toInt()
                    withLink(
                        LinkAnnotation.Clickable(
                            "cite$n",
                            TextLinkStyles(SpanStyle(textDecoration = TextDecoration.Underline)),
                        ) { onCitation(n) },
                    ) { append(number.value) }
                    from = number.range.last + 1
                }
                append(match.value.substring(from))
            }
        }
        last = match.range.last + 1
    }
    append(text.substring(last))
}

/** Questions answered only from the documents, with numbered citations and folded sources (DECISIONS §8). */
@OptIn(ExperimentalLayoutApi::class)
@Composable
fun AskScreen(
    repository: SinapsiaRepository,
    sessions: ChatSessions,
    documentId: String?,
    onNode: (String) -> Unit,
    onOpenDocument: (String) -> Unit,
    onSettings: () -> Unit,
    onBack: (() -> Unit)?,
) {
    // the conversation and the request in flight belong to the app, not to this screen (see ChatSessions)
    val conversation = remember(sessions, documentId) { sessions.conversation(documentId) }
    val items = conversation.items
    val asking = conversation.asking
    var question by rememberSaveable { mutableStateOf("") }
    var confirmClear by remember { mutableStateOf(false) }
    val scope = rememberCoroutineScope()
    val list = rememberLazyListState()
    val snackbar = remember { SnackbarHostState() }
    val title by produceState("Preguntas", repository, documentId) {
        if (documentId != null) value = runCatching { "Preguntas · ${repository.document(documentId).title}" }.getOrDefault("Preguntas (este documento)")
    }
    LaunchedEffect(items.size) {
        if (items.isNotEmpty()) list.animateScrollToItem(items.size - 1)
    }

    fun ask(text: String, showQuestion: Boolean = true) = sessions.ask(conversation, repository, text, showQuestion)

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
                    IconButton(onClick = { confirmClear = true }, enabled = !asking) { Icon(Icons.Filled.DeleteSweep, "Borrar la conversación") }
                }
            }
        },
        snackbarHost = { SnackbarHost(snackbar) },
    ) { padding ->
        // the Scaffold padding is consumed before imePadding(): the system bar is not counted twice above the keyboard
        Box(Modifier.fillMaxSize().padding(padding).consumeWindowInsets(padding), contentAlignment = Alignment.TopCenter) {
            Column(Modifier.readableWidth().fillMaxSize().imePadding()) {
                Box(Modifier.weight(1f)) {
                    if (items.isEmpty()) {
                        Column(
                            Modifier.fillMaxSize().verticalScroll(rememberScrollState()).padding(24.dp),
                            verticalArrangement = Arrangement.spacedBy(12.dp, Alignment.CenterVertically),
                            horizontalAlignment = Alignment.CenterHorizontally,
                        ) {
                            Icon(Icons.Filled.QuestionAnswer, null, modifier = Modifier.padding(4.dp), tint = MaterialTheme.colorScheme.outline)
                            Text("Pregunta sobre tus documentos", style = MaterialTheme.typography.titleMedium)
                            Text(
                                "Las respuestas salen solo de los documentos; toca «Fuentes» para ver de dónde sale cada dato.",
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
                        itemsIndexed(items, key = { _, item -> item.id }) { _, item ->
                            when (item.kind) {
                                "question" -> Bubble(AnnotatedString(item.text), mine = true)
                                "answer" -> AnswerBubble(repository, sessions, item, onNode, onOpenDocument) { msg ->
                                    scope.launch { snackbar.showSnackbar(msg) }
                                }
                                else -> FailureRow(
                                    item,
                                    asking,
                                    onRetry = {
                                        sessions.remove(conversation, item)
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
                    sessions.clear(conversation)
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
    sessions: ChatSessions,
    answer: ChatMessage,
    onNode: (String) -> Unit,
    onOpenDocument: (String) -> Unit,
    notify: (String) -> Unit,
) {
    val clipboard = LocalClipboardManager.current
    val context = LocalContext.current
    // tapping a [n] in the text opens "Fuentes" and marks that source
    var open by rememberSaveable { mutableStateOf(false) }
    var focused by rememberSaveable { mutableIntStateOf(0) }
    val primary = MaterialTheme.colorScheme.primary
    val text = remember(answer.text, primary, answer.references.size) {
        highlightCitations(answer.text, primary) { n -> if (n in 1..answer.references.size) { open = true; focused = n } }
    }
    Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
        Bubble(text, mine = false)
        if (!answer.has_evidence) {
            Text("Sin evidencia en los documentos.", style = MaterialTheme.typography.labelSmall, color = MaterialTheme.colorScheme.error)
        }
        if (answer.references.isNotEmpty()) {
            // The text only carries [1], [2]…; the documents are folded away so a long title or several sources
            // never stretch the answer (DECISIONS §8).
            Row(
                Modifier.padding(start = 16.dp).heightIn(min = 48.dp).clickable { open = !open; if (!open) focused = 0 },
                verticalAlignment = Alignment.CenterVertically,
            ) {
                Text("Fuentes (${answer.references.size})", style = MaterialTheme.typography.labelMedium, color = MaterialTheme.colorScheme.primary)
                Icon(
                    if (open) Icons.Filled.ExpandLess else Icons.Filled.ExpandMore,
                    if (open) "Ocultar las fuentes" else "Ver las fuentes",
                    modifier = Modifier.size(18.dp),
                    tint = MaterialTheme.colorScheme.primary,
                )
            }
            if (open) answer.references.forEachIndexed { index, ref -> SourceCard(index + 1, ref, index + 1 == focused, onOpenDocument) }
        }
        if (answer.nodes.isNotEmpty()) {
            Text("Elementos usados", style = MaterialTheme.typography.labelMedium, modifier = Modifier.padding(start = 16.dp))
            FlowRow(Modifier.padding(start = 16.dp), horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                answer.nodes.take(6).forEach { id ->
                    val name by produceState<String?>(null, id) { value = sessions.nodeName(repository, id) }
                    name?.let { AssistChip(onClick = { onNode(id) }, label = { Text(it, maxLines = 1, overflow = TextOverflow.Ellipsis, modifier = Modifier.widthIn(max = 220.dp)) }) }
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
                    answer.references.forEachIndexed { i, r -> append("\n[${i + 1}] ${r.document_title}, p. ${r.page}: «${r.quote}»") }
                }
                val send = Intent(Intent.ACTION_SEND).setType("text/plain").putExtra(Intent.EXTRA_TEXT, text)
                context.startActivity(Intent.createChooser(send, "Compartir la respuesta"))
            }) { Icon(Icons.Filled.Share, "Compartir la respuesta") }
        }
    }
}

/** One source: number, title on a single line and page; the quote opens when tapped, with a way to the document. */
@Composable
private fun SourceCard(number: Int, ref: ReferenceOut, highlighted: Boolean, onOpenDocument: (String) -> Unit) {
    var expanded by rememberSaveable { mutableStateOf(false) }
    LaunchedEffect(highlighted) { if (highlighted) expanded = true } // the source a citation points to opens by itself
    Card(
        Modifier.fillMaxWidth().padding(start = 16.dp).clickable { expanded = !expanded },
        colors = CardDefaults.cardColors(
            containerColor = if (highlighted) MaterialTheme.colorScheme.primaryContainer else MaterialTheme.colorScheme.surfaceContainerHighest,
        ),
    ) {
        Column(Modifier.padding(10.dp), verticalArrangement = Arrangement.spacedBy(4.dp)) {
            Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                Text("[$number]", style = MaterialTheme.typography.labelMedium, fontWeight = FontWeight.SemiBold, color = MaterialTheme.colorScheme.primary)
                Text(
                    ref.document_title, style = MaterialTheme.typography.labelMedium, maxLines = 1,
                    overflow = TextOverflow.Ellipsis, modifier = Modifier.weight(1f),
                )
                Text("p. ${ref.page}", style = MaterialTheme.typography.labelSmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
            }
            Text(
                "«${ref.quote}»", fontStyle = FontStyle.Italic, style = MaterialTheme.typography.bodySmall,
                maxLines = if (expanded) Int.MAX_VALUE else 2, overflow = TextOverflow.Ellipsis,
            )
            if (expanded) TextButton(onClick = { onOpenDocument(ref.document_id) }) { Text("Abrir el documento") }
        }
    }
}
