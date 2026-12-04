package com.sinapsia.app.ui

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.material3.Button
import androidx.compose.material3.LinearProgressIndicator
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import com.sinapsia.app.data.JobOut
import com.sinapsia.app.data.SinapsiaRepository
import com.sinapsia.app.data.userMessage
import kotlinx.coroutines.delay

private const val POLL_MS = 1500L

/** Polls GET /jobs/{id} until done or error (DECISIONS §1). A failed poll is shown and retried, not fatal. */
@Composable
fun ProcessingScreen(
    repository: SinapsiaRepository,
    jobId: String,
    onDone: (documentId: String) -> Unit,
    onBack: () -> Unit,
) {
    var job by remember { mutableStateOf<JobOut?>(null) }
    var connection by remember { mutableStateOf<String?>(null) }
    LaunchedEffect(jobId) {
        while (true) {
            try {
                val current = repository.job(jobId)
                job = current
                connection = null
                if (current.finished) break
            } catch (e: Exception) {
                if (e is kotlinx.coroutines.CancellationException) throw e
                connection = userMessage(e)
            }
            delay(POLL_MS)
        }
    }

    Scaffold(topBar = { SinapsiaTopBar("Procesamiento", onBack) }) { padding ->
        Column(
            Modifier.fillMaxSize().padding(padding).padding(24.dp),
            verticalArrangement = Arrangement.spacedBy(16.dp, Alignment.CenterVertically),
            horizontalAlignment = Alignment.CenterHorizontally,
        ) {
            val current = job
            when {
                current == null -> Text("Consultando el avance…")
                current.status == "error" -> {
                    Text("No se pudo procesar el documento", style = MaterialTheme.typography.titleMedium)
                    Text(current.error ?: "Error desconocido", color = MaterialTheme.colorScheme.error, textAlign = TextAlign.Center)
                    Button(onClick = onBack) { Text("Volver a Documentos") }
                }
                current.status == "done" -> {
                    Text("Documento procesado", style = MaterialTheme.typography.titleMedium)
                    Button(onClick = { onDone(current.document_id) }) { Text("Ver el grafo") }
                }
                else -> {
                    Text(STAGE_NAMES[current.stage] ?: "En espera", style = MaterialTheme.typography.titleMedium)
                    LinearProgressIndicator(progress = { current.progress / 100f }, modifier = Modifier.fillMaxWidth())
                    Text("${current.progress} %")
                    Text(
                        "La extracción con Gemini puede tardar unos minutos en documentos largos.",
                        style = MaterialTheme.typography.bodySmall,
                        textAlign = TextAlign.Center,
                    )
                }
            }
            connection?.let { Text(it, color = MaterialTheme.colorScheme.error, textAlign = TextAlign.Center) }
        }
    }
}
