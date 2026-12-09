package com.sinapsia.app.ui

import android.net.Uri
import androidx.activity.compose.BackHandler
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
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
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.Sort
import androidx.compose.material.icons.automirrored.filled.TextSnippet
import androidx.compose.material.icons.filled.AccountTree
import androidx.compose.material.icons.filled.Add
import androidx.compose.material.icons.filled.CheckCircle
import androidx.compose.material.icons.filled.Close
import androidx.compose.material.icons.filled.CloudDone
import androidx.compose.material.icons.filled.CloudOff
import androidx.compose.material.icons.filled.Description
import androidx.compose.material.icons.filled.ErrorOutline
import androidx.compose.material.icons.filled.HourglassTop
import androidx.compose.material.icons.filled.MoreVert
import androidx.compose.material.icons.filled.Search
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.Card
import androidx.compose.material3.DropdownMenu
import androidx.compose.material3.DropdownMenuItem
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.ExtendedFloatingActionButton
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.ModalBottomSheet
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Scaffold
import androidx.compose.material3.SnackbarDuration
import androidx.compose.material3.SnackbarHost
import androidx.compose.material3.SnackbarHostState
import androidx.compose.material3.SnackbarResult
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.material3.pulltorefresh.PullToRefreshBox
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalClipboardManager
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import com.sinapsia.app.data.Accepted
import com.sinapsia.app.data.DocumentDetail
import com.sinapsia.app.data.DocumentSummary
import com.sinapsia.app.data.readPdf
import com.sinapsia.app.data.MAX_TEXT_BYTES
import com.sinapsia.app.data.SinapsiaRepository
import com.sinapsia.app.data.userMessage
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.NonCancellable
import kotlinx.coroutines.delay
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext

private val JOB_STATUS = mapOf("pending" to "En espera", "processing" to "Procesando", "done" to "Listo", "error" to "Con error")
private const val POLL_MS = 3000L

private fun DocumentSummary.isBusy() = job_status == "pending" || job_status == "processing"

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun DocumentsScreen(
    repository: SinapsiaRepository,
    demoMode: Boolean,
    connection: Connection,
    searchingServer: Boolean,
    onFindServer: () -> Unit,
    onOpenGraph: (DocumentSummary) -> Unit,
    onOpenJob: (jobId: String) -> Unit,
    onJobStarted: (Accepted) -> Unit,
    onSettings: () -> Unit,
) {
    val context = LocalContext.current
    val scope = rememberCoroutineScope()
    val snackbar = remember { SnackbarHostState() }
    // a new repository (settings saved, demo on or off) must not show the documents of the old source
    var documents by remember(repository) { mutableStateOf<List<DocumentSummary>?>(null) }
    var loadError by remember { mutableStateOf<String?>(null) }
    var refreshing by remember { mutableStateOf(false) }
    var menu by remember { mutableStateOf(false) }
    var pasting by rememberSaveable { mutableStateOf(false) }
    var sending by remember { mutableStateOf(false) }
    var confirmDelete by remember { mutableStateOf<DocumentSummary?>(null) }
    var info by remember { mutableStateOf<DocumentSummary?>(null) }
    var query by rememberSaveable { mutableStateOf("") }
    var searching by rememberSaveable { mutableStateOf(false) }
    var sortByTitle by rememberSaveable { mutableStateOf(false) }
    var sortMenu by remember { mutableStateOf(false) }
    BackHandler(enabled = searching) { searching = false; query = "" }
    var hidden by remember(repository) { mutableStateOf(setOf<String>()) } // deleted, waiting for the "Deshacer" window

    /** With `report`, a failed refresh says so (the person asked for it); the background ones stay quiet. */
    suspend fun refresh(report: Boolean = false) {
        try {
            documents = repository.documents()
            loadError = null
        } catch (e: Exception) {
            if (e is CancellationException) throw e
            if (documents == null) loadError = userMessage(e)
            else if (report) scope.launch { snackbar.showSnackbar(userMessage(e)) } // the spinner must not wait for it
        }
    }

    LaunchedEffect(repository, connection) { refresh() }
    val anyBusy = documents.orEmpty().any { it.isBusy() }
    RepeatWhenResumed(repository, anyBusy) { // only while the screen is in front
        while (anyBusy) {
            delay(POLL_MS)
            refresh()
        }
    }

    fun submit(action: suspend () -> Accepted) {
        sending = true
        scope.launch {
            try {
                onJobStarted(action())
            } catch (e: Exception) {
                if (e is kotlinx.coroutines.CancellationException) throw e
                snackbar.showSnackbar(userMessage(e))
            } finally {
                sending = false
            }
        }
    }

    /**
     * Hides the document and deletes it for real unless "Deshacer" is pressed within the snackbar's time.
     * Leaving the screen while the snackbar is up counts as not undoing: the deletion still happens.
     */
    fun deleteWithUndo(doc: DocumentSummary) {
        hidden = hidden + doc.id
        scope.launch {
            val result = try {
                snackbar.showSnackbar("Se borró «${doc.title}»", actionLabel = "Deshacer", duration = SnackbarDuration.Short)
            } catch (e: CancellationException) {
                withContext(NonCancellable) { runCatching { repository.deleteDocument(doc.id) } }
                throw e
            }
            if (result == SnackbarResult.ActionPerformed) {
                hidden = hidden - doc.id
            } else {
                try {
                    repository.deleteDocument(doc.id)
                    refresh()
                } catch (e: Exception) {
                    if (e is CancellationException) throw e
                    snackbar.showSnackbar(userMessage(e))
                }
                hidden = hidden - doc.id
            }
        }
    }

    val pickPdf = rememberLauncherForActivityResult(ActivityResultContracts.OpenDocument()) { uri: Uri? ->
        if (uri == null) return@rememberLauncherForActivityResult
        submit {
            val (name, bytes) = readPdf(context, uri)
            repository.uploadPdf(name, bytes, null)
        }
    }

    val shown = documents.orEmpty()
        .filter { it.id !in hidden && it.title.contains(query.trim(), ignoreCase = true) }
        .let { list -> if (sortByTitle) list.sortedBy { it.title.lowercase() } else list }

    Scaffold(
        topBar = {
            SinapsiaTopBar(if (demoMode) "Documentos (demo)" else "Documentos") {
                ConnectionIndicator(connection)
                IconButton(onClick = { searching = !searching; if (!searching) query = "" }) {
                    Icon(if (searching) Icons.Filled.Close else Icons.Filled.Search, if (searching) "Cerrar la búsqueda" else "Buscar")
                }
                Box {
                    IconButton(onClick = { sortMenu = true }) { Icon(Icons.AutoMirrored.Filled.Sort, "Ordenar") }
                    DropdownMenu(expanded = sortMenu, onDismissRequest = { sortMenu = false }) {
                        DropdownMenuItem(text = { Text("Más recientes primero") }, onClick = { sortByTitle = false; sortMenu = false })
                        DropdownMenuItem(text = { Text("Por título (A–Z)") }, onClick = { sortByTitle = true; sortMenu = false })
                    }
                }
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
        Column(Modifier.fillMaxSize().padding(padding)) {
            if (connection == Connection.Offline) {
                OfflineBanner(searchingServer, onFindServer, onSettings)
            }
            if (searching) {
                OutlinedTextField(
                    query, { query = it }, label = { Text("Buscar por título") }, singleLine = true,
                    modifier = Modifier.fillMaxWidth().padding(horizontal = 16.dp, vertical = 8.dp),
                )
            }
            val list = documents
            when {
                list == null && loadError != null -> ErrorBox(loadError!!) { loadError = null; scope.launch { refresh() } }
                list == null -> SkeletonList()
                else -> PullToRefreshBox(
                    isRefreshing = refreshing,
                    onRefresh = { scope.launch { refreshing = true; refresh(report = true); refreshing = false } },
                    modifier = Modifier.fillMaxSize(),
                ) {
                    if (list.isEmpty()) {
                        EmptyState(
                            Icons.Filled.AccountTree,
                            "Todavía no hay documentos",
                            "Sube un PDF o pega un texto con el botón Agregar y Sinapsia armará su grafo de reglas, condiciones y procesos.",
                        )
                    } else if (shown.isEmpty()) {
                        EmptyState(Icons.Filled.Search, "Sin resultados", "Ningún documento tiene «${query.trim()}» en el título.")
                    } else {
                        Box(Modifier.fillMaxSize(), contentAlignment = Alignment.TopCenter) {
                            LazyColumn(
                                Modifier.readableWidth().fillMaxSize(),
                                // room at the bottom so the "Agregar" button never covers the ⋮ of the last card
                                contentPadding = PaddingValues(start = 16.dp, top = 16.dp, end = 16.dp, bottom = 96.dp),
                                verticalArrangement = Arrangement.spacedBy(8.dp),
                            ) {
                                items(shown, key = { it.id }) { doc ->
                                    DocumentCard(
                                        doc,
                                        onClick = {
                                            val job = doc.job_id
                                            when {
                                                doc.job_status == "done" || doc.job_status == null -> onOpenGraph(doc)
                                                job != null -> onOpenJob(job)
                                                else -> scope.launch { snackbar.showSnackbar("Este documento no tiene un avance que mostrar") }
                                            }
                                        },
                                        onInfo = { info = doc },
                                        onReprocess = { if (!sending) submit { repository.retryDocument(doc.id) } },
                                        onDelete = { confirmDelete = doc },
                                    )
                                }
                            }
                        }
                    }
                }
            }
        }
    }

    confirmDelete?.let { doc ->
        AlertDialog(
            onDismissRequest = { confirmDelete = null },
            title = { Text("¿Borrar el documento?") },
            text = {
                Text(
                    "Se borra «${doc.title}» con sus fragmentos y los nodos y relaciones que solo vienen de él. " +
                        "Lo que otros documentos también respaldan se queda. Podrás deshacerlo unos segundos.",
                )
            },
            confirmButton = {
                TextButton(onClick = {
                    confirmDelete = null
                    deleteWithUndo(doc)
                }) { Text("Borrar", color = MaterialTheme.colorScheme.error) }
            },
            dismissButton = { TextButton(onClick = { confirmDelete = null }) { Text("Cancelar") } },
        )
    }

    info?.let { doc ->
        ModalBottomSheet(onDismissRequest = { info = null }) { DocumentInfo(repository, doc) }
    }

    if (pasting) {
        PasteTextDialog(onDismiss = { pasting = false }) { title, text ->
            pasting = false
            submit { repository.uploadText(title, text) }
        }
    }
}

@Composable
private fun ConnectionIndicator(connection: Connection) {
    when (connection) {
        Connection.Online -> Icon(Icons.Filled.CloudDone, "Conectado a la PC", tint = MaterialTheme.colorScheme.tertiary)
        Connection.Offline -> Icon(Icons.Filled.CloudOff, "Sin conexión con la PC", tint = MaterialTheme.colorScheme.error)
        else -> {}
    }
}

@OptIn(ExperimentalLayoutApi::class)
@Composable
private fun DocumentCard(
    doc: DocumentSummary,
    onClick: () -> Unit,
    onInfo: () -> Unit,
    onReprocess: () -> Unit,
    onDelete: () -> Unit,
) {
    val busy = doc.isBusy()
    val colors = MaterialTheme.colorScheme
    var menu by remember { mutableStateOf(false) }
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
                Text(doc.title, style = MaterialTheme.typography.titleMedium, maxLines = 2, overflow = TextOverflow.Ellipsis)
                FlowRow(horizontalArrangement = Arrangement.spacedBy(12.dp), verticalArrangement = Arrangement.spacedBy(4.dp), itemVerticalAlignment = Alignment.CenterVertically) {
                    val status = doc.job_status
                    val label = JOB_STATUS[status] ?: "Sin procesar"
                    when (status) {
                        "done" -> StatusChip(label, Icons.Filled.CheckCircle, colors.tertiaryContainer, colors.onTertiaryContainer)
                        "error" -> StatusChip(label, Icons.Filled.ErrorOutline, colors.errorContainer, colors.onErrorContainer)
                        "pending", "processing" ->
                            StatusChip(label, Icons.Filled.HourglassTop, colors.secondaryContainer, colors.onSecondaryContainer)
                        else -> StatusChip(label, Icons.Filled.Description, colors.surfaceVariant, colors.onSurfaceVariant)
                    }
                    Text(
                        listOfNotNull(
                            if (doc.source_type == "pdf") "PDF · ${doc.page_count} p." else "Texto",
                            formatCreated(doc.created_at),
                        ).joinToString(" · "),
                        style = MaterialTheme.typography.bodySmall,
                        color = colors.onSurfaceVariant,
                    )
                }
                if (doc.job_status == "done" && doc.nodes != null) {
                    Text(
                        "${plural(doc.nodes ?: 0, "nodo", "nodos")} · ${plural(doc.relations ?: 0, "relación", "relaciones")}",
                        style = MaterialTheme.typography.bodySmall,
                        color = colors.onSurfaceVariant,
                    )
                }
                if (doc.job_status == "error") {
                    Text(
                        doc.job_error ?: "El procesamiento falló.",
                        style = MaterialTheme.typography.bodySmall,
                        color = colors.error,
                        maxLines = 2,
                        overflow = TextOverflow.Ellipsis,
                    )
                    Text("Toca para ver el detalle y reintentar", style = MaterialTheme.typography.labelSmall, color = colors.onSurfaceVariant)
                }
            }
            Box {
                IconButton(onClick = { menu = true }) { Icon(Icons.Filled.MoreVert, "Más acciones de ${doc.title}") }
                DropdownMenu(expanded = menu, onDismissRequest = { menu = false }) {
                    DropdownMenuItem(text = { Text("Información") }, onClick = { menu = false; onInfo() })
                    if (!busy) {
                        DropdownMenuItem(
                            text = { Text(when (doc.job_status) { "error" -> "Reintentar"; null -> "Procesar"; else -> "Procesar de nuevo" }) },
                            onClick = { menu = false; onReprocess() },
                        )
                        DropdownMenuItem(
                            text = { Text("Borrar", color = colors.error) },
                            onClick = { menu = false; onDelete() },
                        )
                    }
                }
            }
        }
    }
}

/** Sheet with the file, date and the counts the backend kept (DocumentStats). */
@Composable
private fun DocumentInfo(repository: SinapsiaRepository, doc: DocumentSummary) {
    val load = rememberLoad(repository, doc.id) { repository.document(doc.id) }
    Column(
        Modifier.fillMaxWidth().heightIn(max = 560.dp).verticalScroll(rememberScrollState()).padding(horizontal = 24.dp, vertical = 8.dp),
        verticalArrangement = Arrangement.spacedBy(8.dp),
    ) {
        Text(doc.title, style = MaterialTheme.typography.titleLarge)
        when (val state = load.state.value) {
            Loadable.Loading -> Text("Cargando…", style = MaterialTheme.typography.bodySmall)
            is Loadable.Failed -> Text(state.message, color = MaterialTheme.colorScheme.error)
            is Loadable.Ready -> InfoRows(state.value)
        }
        Box(Modifier.padding(bottom = 24.dp))
    }
}

@Composable
private fun InfoRows(detail: DocumentDetail) {
    val rows = buildList {
        detail.filename?.let { add("Archivo" to it) }
        add("Tipo" to if (detail.source_type == "pdf") "PDF · ${detail.page_count} páginas" else "Texto pegado")
        add("Creado" to formatCreated(detail.created_at))
        addAll(statLines(detail.stats))
    }
    rows.forEachIndexed { i, (label, value) ->
        if (i > 0) HorizontalDivider()
        Row(Modifier.fillMaxWidth().padding(vertical = 4.dp), horizontalArrangement = Arrangement.SpaceBetween) {
            Text(label, style = MaterialTheme.typography.bodyMedium, modifier = Modifier.weight(1f))
            Text(value, style = MaterialTheme.typography.titleSmall, modifier = Modifier.weight(1f), maxLines = 3)
        }
    }
}

@Composable
private fun PasteTextDialog(onDismiss: () -> Unit, onSend: (String?, String) -> Unit) {
    var title by rememberSaveable { mutableStateOf("") }
    // not rememberSaveable: up to 2 MB of text would overflow the saved-state transaction (TransactionTooLargeException)
    var text by remember { mutableStateOf("") }
    val clipboard = LocalClipboardManager.current
    val bytes = remember(text) { text.toByteArray().size }
    val tooBig = bytes > MAX_TEXT_BYTES
    AlertDialog(
        onDismissRequest = onDismiss,
        title = { Text("Pegar texto") },
        text = {
            Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
                OutlinedTextField(title, { title = it }, label = { Text("Título (opcional)") }, singleLine = true)
                OutlinedTextField(
                    text, { text = it }, label = { Text("Texto") },
                    modifier = Modifier.heightIn(min = 160.dp, max = 280.dp),
                    isError = tooBig,
                )
                Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween, verticalAlignment = Alignment.CenterVertically) {
                    Text(
                        if (tooBig) "El texto pasa de 2 MB" else "${bytes / 1024} KB de 2048 KB",
                        style = MaterialTheme.typography.bodySmall,
                        color = if (tooBig) MaterialTheme.colorScheme.error else MaterialTheme.colorScheme.onSurfaceVariant,
                    )
                    TextButton(onClick = { clipboard.getText()?.text?.let { text = it } }) { Text("Pegar del portapapeles") }
                }
            }
        },
        confirmButton = {
            TextButton(onClick = { onSend(title.ifBlank { null }, text) }, enabled = text.isNotBlank() && !tooBig) { Text("Procesar") }
        },
        dismissButton = { TextButton(onClick = onDismiss) { Text("Cancelar") } },
    )
}
