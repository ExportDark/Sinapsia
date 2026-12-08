package com.sinapsia.app.ui

import android.net.Uri
import android.provider.OpenableColumns
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.Chat
import androidx.compose.material.icons.filled.Add
import androidx.compose.material.icons.filled.Delete
import androidx.compose.material.icons.filled.Description
import androidx.compose.material.icons.filled.Refresh
import androidx.compose.material.icons.filled.Settings
import androidx.compose.material.icons.automirrored.filled.TextSnippet
import androidx.compose.material.icons.filled.AccountTree
import androidx.compose.material.icons.filled.CheckCircle
import androidx.compose.material.icons.filled.ErrorOutline
import androidx.compose.material.icons.filled.HourglassTop
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.Card
import androidx.compose.material3.DropdownMenu
import androidx.compose.material3.DropdownMenuItem
import androidx.compose.material3.ExtendedFloatingActionButton
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Scaffold
import androidx.compose.material3.SnackbarHost
import androidx.compose.material3.SnackbarHostState
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.unit.dp
import com.sinapsia.app.data.Accepted
import com.sinapsia.app.data.DocumentSummary
import com.sinapsia.app.data.MAX_PDF_BYTES
import com.sinapsia.app.data.SinapsiaRepository
import com.sinapsia.app.data.userMessage
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext

private val JOB_STATUS = mapOf("pending" to "En espera", "processing" to "Procesando", "done" to "Listo", "error" to "Con error")

@Composable
fun DocumentsScreen(
    repository: SinapsiaRepository,
    demoMode: Boolean,
    onOpenDocument: (DocumentSummary) -> Unit,
    onJobStarted: (Accepted) -> Unit,
    onAsk: () -> Unit,
    onSettings: () -> Unit,
) {
    val context = LocalContext.current
    val scope = rememberCoroutineScope()
    val snackbar = remember { SnackbarHostState() }
    val documents = rememberLoad(repository) { repository.documents() }
    var menu by remember { mutableStateOf(false) }
    var pasting by remember { mutableStateOf(false) }
    var sending by remember { mutableStateOf(false) }
    var deleting by remember { mutableStateOf<DocumentSummary?>(null) }

    fun submit(action: suspend () -> Accepted) {
        sending = true
        scope.launch {
            try {
                onJobStarted(action())
            } catch (e: Exception) {
                snackbar.showSnackbar(userMessage(e))
            } finally {
                sending = false
            }
        }
    }

    val pickPdf = rememberLauncherForActivityResult(ActivityResultContracts.OpenDocument()) { uri: Uri? ->
        if (uri == null) return@rememberLauncherForActivityResult
        submit {
            val (name, bytes) = withContext(Dispatchers.IO) {
                val resolver = context.contentResolver
                val name = resolver.query(uri, arrayOf(OpenableColumns.DISPLAY_NAME), null, null, null)?.use { c ->
                    if (c.moveToFirst()) c.getString(0) else null
                } ?: "documento.pdf"
                val bytes = resolver.openInputStream(uri)?.use { it.readBytes() } ?: error("No se pudo leer el archivo")
                name to bytes
            }
            if (bytes.size > MAX_PDF_BYTES) error("El PDF pasa de 20 MB")
            repository.uploadPdf(name, bytes, null)
        }
    }

    Scaffold(
        topBar = {
            SinapsiaTopBar(if (demoMode) "Documentos (demo)" else "Documentos") {
                IconButton(onClick = { documents.reload() }) { Icon(Icons.Filled.Refresh, "Actualizar") }
                IconButton(onClick = onAsk) { Icon(Icons.AutoMirrored.Filled.Chat, "Preguntas") }
                IconButton(onClick = onSettings) { Icon(Icons.Filled.Settings, "Ajustes") }
            }
        },
        floatingActionButton = {
            Column(horizontalAlignment = Alignment.End) {
                ExtendedFloatingActionButton(
                    onClick = { if (!sending) menu = true },
                    icon = { Icon(Icons.Filled.Add, null) },
                    text = { Text(if (sending) "Enviando…" else "Agregar") },
                )
                DropdownMenu(expanded = menu, onDismissRequest = { menu = false }) {
                    DropdownMenuItem(
                        text = { Text("Subir PDF") },
                        leadingIcon = { Icon(Icons.Filled.Description, null) },
                        onClick = {
                            menu = false
                            pickPdf.launch(arrayOf("application/pdf"))
                        },
                    )
                    DropdownMenuItem(
                        text = { Text("Pegar texto") },
                        leadingIcon = { Icon(Icons.AutoMirrored.Filled.TextSnippet, null) },
                        onClick = {
                            menu = false
                            pasting = true
                        },
                    )
                }
            }
        },
        snackbarHost = { SnackbarHost(snackbar) },
    ) { padding ->
        LoadableContent(documents, Modifier.padding(padding)) { list ->
            if (list.isEmpty()) {
                EmptyState(
                    Icons.Filled.AccountTree,
                    "Todavía no hay documentos",
                    "Sube un PDF o pega un texto con el botón Agregar y Sinapsia armará su grafo de reglas, condiciones y procesos.",
                )
            } else {
                LazyColumn(
                    Modifier.fillMaxSize(),
                    contentPadding = androidx.compose.foundation.layout.PaddingValues(16.dp),
                    verticalArrangement = Arrangement.spacedBy(8.dp),
                ) {
                    items(list, key = { it.id }) { doc ->
                        DocumentCard(
                            doc,
                            onClick = { onOpenDocument(doc) },
                            onRetry = { if (!sending) submit { repository.retryDocument(doc.id) } },
                            onDelete = { deleting = doc },
                        )
                    }
                }
            }
        }
    }

    deleting?.let { doc ->
        AlertDialog(
            onDismissRequest = { deleting = null },
            title = { Text("¿Borrar el documento?") },
            text = {
                Text(
                    "Se borra «${doc.title}» con sus fragmentos y los nodos y relaciones que solo vienen de él. " +
                        "Lo que otros documentos también respaldan se queda.",
                )
            },
            confirmButton = {
                TextButton(onClick = {
                    deleting = null
                    scope.launch {
                        try {
                            repository.deleteDocument(doc.id)
                            documents.reload()
                            snackbar.showSnackbar("Documento borrado")
                        } catch (e: Exception) {
                            snackbar.showSnackbar(userMessage(e))
                        }
                    }
                }) { Text("Borrar", color = MaterialTheme.colorScheme.error) }
            },
            dismissButton = { TextButton(onClick = { deleting = null }) { Text("Cancelar") } },
        )
    }

    if (pasting) {
        PasteTextDialog(onDismiss = { pasting = false }) { title, text ->
            pasting = false
            submit { repository.uploadText(title, text) }
        }
    }
}

@Composable
private fun DocumentCard(doc: DocumentSummary, onClick: () -> Unit, onRetry: () -> Unit, onDelete: () -> Unit) {
    val busy = doc.job_status == "pending" || doc.job_status == "processing"
    val colors = MaterialTheme.colorScheme
    Card(Modifier.fillMaxWidth().clickable(onClick = onClick)) {
        Row(
            Modifier.padding(start = 16.dp, top = 8.dp, bottom = 12.dp, end = 4.dp),
            horizontalArrangement = Arrangement.spacedBy(12.dp),
            verticalAlignment = Alignment.Top,
        ) {
            Icon(
                if (doc.source_type == "pdf") Icons.Filled.Description else Icons.AutoMirrored.Filled.TextSnippet,
                contentDescription = null,
                modifier = Modifier.padding(top = 12.dp),
                tint = colors.primary,
            )
            Column(Modifier.weight(1f).padding(top = 12.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                Text(doc.title, style = MaterialTheme.typography.titleMedium)
                Row(horizontalArrangement = Arrangement.spacedBy(12.dp), verticalAlignment = Alignment.CenterVertically) {
                    Text(
                        if (doc.source_type == "pdf") "PDF · ${doc.page_count} p." else "Texto",
                        style = MaterialTheme.typography.bodySmall,
                        color = colors.onSurfaceVariant,
                    )
                    val status = doc.job_status
                    val label = JOB_STATUS[status] ?: "Sin procesar"
                    when (status) {
                        "done" -> StatusChip(label, Icons.Filled.CheckCircle, colors.tertiaryContainer, colors.onTertiaryContainer)
                        "error" -> StatusChip(label, Icons.Filled.ErrorOutline, colors.errorContainer, colors.onErrorContainer)
                        "pending", "processing" ->
                            StatusChip(label, Icons.Filled.HourglassTop, colors.secondaryContainer, colors.onSecondaryContainer)
                        else -> StatusChip(label, Icons.Filled.Description, colors.surfaceVariant, colors.onSurfaceVariant)
                    }
                }
                if (doc.job_status == "error") {
                    OutlinedButton(onClick = onRetry) { Text("Reintentar") }
                }
            }
            if (!busy) {
                IconButton(onClick = onDelete) { Icon(Icons.Filled.Delete, "Borrar documento") }
            }
        }
    }
}

@Composable
private fun PasteTextDialog(onDismiss: () -> Unit, onSend: (String?, String) -> Unit) {
    var title by remember { mutableStateOf("") }
    var text by remember { mutableStateOf("") }
    AlertDialog(
        onDismissRequest = onDismiss,
        title = { Text("Pegar texto") },
        text = {
            Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
                OutlinedTextField(title, { title = it }, label = { Text("Título (opcional)") }, singleLine = true)
                OutlinedTextField(text, { text = it }, label = { Text("Texto") }, modifier = Modifier.heightIn(min = 160.dp))
            }
        },
        confirmButton = {
            TextButton(onClick = { onSend(title.ifBlank { null }, text) }, enabled = text.isNotBlank()) { Text("Procesar") }
        },
        dismissButton = { TextButton(onClick = onDismiss) { Text("Cancelar") } },
    )
}
