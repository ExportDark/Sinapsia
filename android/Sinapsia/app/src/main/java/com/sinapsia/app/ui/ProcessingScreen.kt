package com.sinapsia.app.ui

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.CheckCircle
import androidx.compose.material.icons.filled.RadioButtonUnchecked
import androidx.compose.material3.Button
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.Icon
import androidx.compose.material3.LinearProgressIndicator
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import com.sinapsia.app.data.Accepted
import com.sinapsia.app.data.DocumentDetail
import com.sinapsia.app.data.JobOut
import com.sinapsia.app.data.SinapsiaRepository
import com.sinapsia.app.data.userMessage
import kotlinx.coroutines.delay
import kotlinx.coroutines.launch

private const val POLL_MS = 1500L

/** What to do about an error of the job, from its text (the backend writes it in Spanish). */
internal fun errorAdvice(error: String?): String? {
    val text = error?.lowercase() ?: return null
    return when {
        "api_key" in text || ("gemini" in text && ("key" in text || "configur" in text)) ->
            "La key de Gemini va en backend/.env (GEMINI_API_KEY) en la PC; después reinicia el backend y reintenta."
        "cuota" in text || "quota" in text || "http 429" in text ->
            "Se agotó la cuota de Gemini. Espera a que se renueve (diaria) o usa otro modelo en backend/.env, y reintenta."
        else -> null
    }
}

/** Polls GET /jobs/{id} until done or error (DECISIONS §1). A failed poll is shown and retried, not fatal. */
@Composable
fun ProcessingScreen(
    repository: SinapsiaRepository,
    jobId: String,
    showGeminiHint: Boolean,
    onDone: (documentId: String) -> Unit,
    onRetried: (Accepted) -> Unit,
    onSettings: () -> Unit,
    onBack: () -> Unit,
) {
    var job by remember { mutableStateOf<JobOut?>(null) }
    var connection by remember { mutableStateOf<String?>(null) }
    var summary by remember { mutableStateOf<DocumentDetail?>(null) }
    var retrying by remember { mutableStateOf(false) }
    val scope = rememberCoroutineScope()
    RepeatWhenResumed(jobId) {
        while (job?.finished != true) {
            try {
                val current = repository.job(jobId)
                job = current
                connection = null
                if (current.finished) break
            } catch (e: Exception) {
                if (e is kotlinx.coroutines.CancellationException) throw e
                connection = userMessage(e)
                if ((e as? retrofit2.HttpException)?.code() == 404) break // the job is gone (the document was deleted): nothing to wait for
            }
            delay(POLL_MS)
        }
    }
    LaunchedEffect(job?.status) {
        val current = job
        if (current?.status == "done") summary = runCatching { repository.document(current.document_id) }.getOrNull()
    }

    Scaffold(topBar = { SinapsiaTopBar("Procesamiento", onBack) }) { padding ->
        Box(Modifier.fillMaxSize().padding(padding), contentAlignment = Alignment.TopCenter) {
            Column(
                Modifier.readableWidth().fillMaxSize().verticalScroll(rememberScrollState()).padding(24.dp),
                verticalArrangement = Arrangement.spacedBy(16.dp, Alignment.CenterVertically),
                horizontalAlignment = Alignment.CenterHorizontally,
            ) {
                val current = job
                when {
                    current == null -> {
                        CircularProgressIndicator()
                        Text("Consultando el avance…")
                    }
                    current.status == "error" -> {
                        Text("No se pudo procesar el documento", style = MaterialTheme.typography.titleMedium)
                        Text(current.error ?: "Error desconocido", color = MaterialTheme.colorScheme.error, textAlign = TextAlign.Center)
                        errorAdvice(current.error)?.let { Text(it, style = MaterialTheme.typography.bodySmall, textAlign = TextAlign.Center) }
                        Stages(current.stage, failed = true)
                        Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                            Button(enabled = !retrying, onClick = {
                                retrying = true
                                scope.launch {
                                    try {
                                        onRetried(repository.retryDocument(current.document_id))
                                    } catch (e: Exception) {
                                        if (e is kotlinx.coroutines.CancellationException) throw e
                                        connection = userMessage(e)
                                    } finally {
                                        retrying = false
                                    }
                                }
                            }) { Text(if (retrying) "Reintentando…" else "Reintentar") }
                            OutlinedButton(onClick = onBack) { Text("Volver a Documentos") }
                        }
                        if (errorAdvice(current.error) != null) OutlinedButton(onClick = onSettings) { Text("Ajustes de conexión") }
                    }
                    current.status == "done" -> {
                        Icon(Icons.Filled.CheckCircle, null, tint = MaterialTheme.colorScheme.tertiary, modifier = Modifier.size(48.dp))
                        Text("Documento procesado", style = MaterialTheme.typography.titleMedium)
                        summary?.let { SummaryRows(it) }
                        Button(onClick = { onDone(current.document_id) }) { Text("Ver el grafo") }
                    }
                    else -> {
                        Text(STAGE_NAMES[current.stage] ?: "En espera", style = MaterialTheme.typography.titleMedium)
                        LinearProgressIndicator(progress = { current.progress / 100f }, modifier = Modifier.fillMaxWidth())
                        Text("${current.progress} %")
                        Stages(current.stage, failed = false)
                        if (showGeminiHint) {
                            Text(
                                "La extracción con Gemini puede tardar unos minutos en documentos largos. Puedes salir: el backend sigue trabajando y el documento aparece en la lista.",
                                style = MaterialTheme.typography.bodySmall,
                                textAlign = TextAlign.Center,
                            )
                        }
                    }
                }
                connection?.let { Text(it, color = MaterialTheme.colorScheme.error, textAlign = TextAlign.Center) }
            }
        }
    }
}

/** The stages in order: done ✓, the current one marked, the rest pending (never by color alone). */
@Composable
private fun Stages(current: String?, failed: Boolean) {
    val order = STAGE_NAMES.keys.toList()
    val at = order.indexOf(current).let { if (it < 0) -1 else it }
    Column(verticalArrangement = Arrangement.spacedBy(6.dp)) {
        order.forEachIndexed { i, stage ->
            val state = when {
                i < at -> "hecho"
                i == at -> if (failed) "falló aquí" else "en curso"
                else -> "pendiente"
            }
            Row(horizontalArrangement = Arrangement.spacedBy(8.dp), verticalAlignment = Alignment.CenterVertically) {
                Icon(
                    if (i < at) Icons.Filled.CheckCircle else Icons.Filled.RadioButtonUnchecked,
                    contentDescription = state,
                    modifier = Modifier.size(18.dp),
                    tint = when {
                        i < at -> MaterialTheme.colorScheme.tertiary
                        i == at && failed -> MaterialTheme.colorScheme.error
                        i == at -> MaterialTheme.colorScheme.primary
                        else -> MaterialTheme.colorScheme.outline
                    },
                )
                Text(
                    STAGE_NAMES[stage] ?: stage,
                    style = MaterialTheme.typography.bodyMedium,
                    color = if (i > at) MaterialTheme.colorScheme.onSurfaceVariant else MaterialTheme.colorScheme.onSurface,
                )
                if (i == at) Text("· $state", style = MaterialTheme.typography.labelMedium)
            }
        }
    }
}

@Composable
private fun SummaryRows(detail: DocumentDetail) {
    val shown = setOf("Oraciones", "Fragmentos", "Nodos", "Relaciones", "Llamadas reales a la API", "Respuestas de la caché")
    Column(Modifier.fillMaxWidth(), verticalArrangement = Arrangement.spacedBy(4.dp)) {
        statLines(detail.stats).filter { it.first in shown }.forEach { (label, value) ->
            Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
                Text(label, style = MaterialTheme.typography.bodyMedium)
                Text(value, style = MaterialTheme.typography.titleSmall)
            }
        }
    }
}
