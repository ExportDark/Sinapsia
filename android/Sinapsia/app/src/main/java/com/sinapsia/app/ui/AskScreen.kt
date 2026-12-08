package com.sinapsia.app.ui

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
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
import androidx.compose.material.icons.filled.QuestionAnswer
import androidx.compose.material3.Card
import androidx.compose.material3.CardDefaults
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.LinearProgressIndicator
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateListOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.text.font.FontStyle
import androidx.compose.ui.text.input.ImeAction
import androidx.compose.ui.unit.dp
import com.sinapsia.app.data.AskOut
import com.sinapsia.app.data.SinapsiaRepository
import com.sinapsia.app.data.userMessage
import kotlinx.coroutines.launch

private sealed interface ChatItem {
    data class Question(val text: String) : ChatItem
    data class Answer(val answer: AskOut) : ChatItem
    data class Failure(val message: String) : ChatItem
}

/** Questions answered only from the documents, with [documento, p. N] references (DECISIONS §8). */
@Composable
fun AskScreen(repository: SinapsiaRepository, documentId: String?, onBack: () -> Unit) {
    val items = remember { mutableStateListOf<ChatItem>() }
    var question by remember { mutableStateOf("") }
    var asking by remember { mutableStateOf(false) }
    val scope = rememberCoroutineScope()
    val list = rememberLazyListState()
    LaunchedEffect(items.size) { if (items.isNotEmpty()) list.animateScrollToItem(items.size - 1) }

    fun send() {
        val text = question.trim()
        if (text.isEmpty() || asking) return
        items += ChatItem.Question(text)
        question = ""
        asking = true
        scope.launch {
            items += try {
                ChatItem.Answer(repository.ask(text, documentId))
            } catch (e: Exception) {
                ChatItem.Failure(userMessage(e))
            }
            asking = false
        }
    }

    Scaffold(topBar = { SinapsiaTopBar(if (documentId != null) "Preguntas (este documento)" else "Preguntas", onBack) }) { padding ->
        Column(Modifier.fillMaxSize().padding(padding).imePadding()) {
            Box(Modifier.weight(1f)) {
                if (items.isEmpty()) {
                    EmptyState(
                        Icons.Filled.QuestionAnswer,
                        "Pregunta sobre tus documentos",
                        "Por ejemplo: ¿Qué requisitos hay para iniciar la residencia? " +
                            "Las respuestas salen solo de los documentos y citan la página.",
                    )
                }
                LazyColumn(
                    state = list,
                    contentPadding = androidx.compose.foundation.layout.PaddingValues(16.dp),
                    verticalArrangement = Arrangement.spacedBy(12.dp),
                    modifier = Modifier.fillMaxSize(),
                ) {
                    itemsIndexed(items) { _, item ->
                        when (item) {
                            is ChatItem.Question -> Bubble(item.text, mine = true)
                            is ChatItem.Answer -> AnswerBubble(item.answer)
                            is ChatItem.Failure -> Text(item.message, color = MaterialTheme.colorScheme.error)
                        }
                    }
                }
            }
            if (asking) LinearProgressIndicator(Modifier.fillMaxWidth())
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

@Composable
private fun Bubble(text: String, mine: Boolean) {
    Row(Modifier.fillMaxWidth(), horizontalArrangement = if (mine) Arrangement.End else Arrangement.Start) {
        Card(
            colors = CardDefaults.cardColors(
                containerColor = if (mine) MaterialTheme.colorScheme.primaryContainer else MaterialTheme.colorScheme.surfaceVariant,
            ),
            modifier = Modifier.widthIn(max = 320.dp),
        ) { Text(text, Modifier.padding(12.dp)) }
    }
}

@Composable
private fun AnswerBubble(answer: AskOut) {
    Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
        Bubble(answer.answer, mine = false)
        if (!answer.has_evidence) {
            Text("Sin evidencia en los documentos.", style = MaterialTheme.typography.labelSmall, color = MaterialTheme.colorScheme.error)
        }
        answer.references.forEach { ref ->
            Card(Modifier.fillMaxWidth().padding(start = 16.dp)) {
                Column(Modifier.padding(10.dp), verticalArrangement = Arrangement.spacedBy(2.dp)) {
                    Text("${ref.document_title}, p. ${ref.page}", style = MaterialTheme.typography.labelMedium)
                    Text("«${ref.quote}»", fontStyle = FontStyle.Italic, style = MaterialTheme.typography.bodySmall)
                }
            }
        }
    }
}
