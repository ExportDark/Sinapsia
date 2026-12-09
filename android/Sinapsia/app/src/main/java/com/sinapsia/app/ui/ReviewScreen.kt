package com.sinapsia.app.ui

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
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.TaskAlt
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.Button
import androidx.compose.material3.ButtonDefaults
import androidx.compose.material3.Card
import androidx.compose.material3.Checkbox
import androidx.compose.material3.FilterChip
import androidx.compose.material3.LinearProgressIndicator
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Slider
import androidx.compose.material3.SnackbarDuration
import androidx.compose.material3.SnackbarHost
import androidx.compose.material3.SnackbarHostState
import androidx.compose.material3.SnackbarResult
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.saveable.Saver
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.unit.dp
import com.sinapsia.app.data.GraphEdgeData
import com.sinapsia.app.data.GraphOut
import com.sinapsia.app.data.SinapsiaRepository
import com.sinapsia.app.data.userMessage
import kotlinx.coroutines.launch

/** Proposed relations still waiting for a person, best first, that pass the confidence and type filters. */
internal fun pendingReview(graph: GraphOut, statuses: Map<String, String>, minConfidence: Double, hiddenTypes: Set<String>): List<GraphEdgeData> =
    graph.elements.edges.map { it.data }
        .filter { (statuses[it.id] ?: it.status) == "PROPOSED" && it.confidence >= minConfidence && it.type !in hiddenTypes }
        .sortedByDescending { it.confidence }

private val SetSaver = Saver<Set<String>, ArrayList<String>>(save = { ArrayList(it) }, restore = { it.toSet() })

/** Review many PROPOSED relations at once (DECISIONS §6-§7): a person still decides, just faster. */
@OptIn(ExperimentalLayoutApi::class)
@Composable
fun ReviewScreen(repository: SinapsiaRepository, documentId: String?, onRelation: (String) -> Unit, onBack: () -> Unit) {
    val load = rememberLoad(repository, documentId) { repository.graph(documentId) }
    val snackbar = remember { SnackbarHostState() }
    val scope = rememberCoroutineScope()
    var statuses by remember { mutableStateOf(mapOf<String, String>()) }
    // saved, so coming back from a relation's detail keeps what the person had chosen
    var selected by rememberSaveable(stateSaver = SetSaver) { mutableStateOf(setOf<String>()) }
    var minConfidence by rememberSaveable { mutableStateOf(0f) }
    var filtersOpen by rememberSaveable { mutableStateOf(false) }
    var hiddenTypes by rememberSaveable(stateSaver = SetSaver) { mutableStateOf(setOf<String>()) }
    var working by remember { mutableStateOf<Pair<Int, Int>?>(null) } // done, total
    var confirmHigh by remember { mutableStateOf<List<GraphEdgeData>?>(null) }

    /**
     * Sets the status of [ids] (they are in [from]); returns the ones that worked. With a document it is one call to the
     * backend; across all documents the relations go one by one (a PATCH each), with progress.
     */
    suspend fun apply(ids: List<String>, status: String, from: String): List<String> {
        if (documentId != null) {
            working = 0 to ids.size
            return try {
                val updated = repository.reviewRelations(documentId, ids, status, from)
                if (updated == ids.size) {
                    statuses = statuses + ids.associateWith { status }
                    ids
                } else {
                    snackbar.showSnackbar("Solo se actualizaron $updated de ${ids.size}: se recarga la lista")
                    load.reload()
                    emptyList()
                }
            } catch (e: Exception) {
                if (e is kotlinx.coroutines.CancellationException) throw e
                snackbar.showSnackbar(userMessage(e))
                emptyList()
            } finally {
                working = null
            }
        }
        val done = mutableListOf<String>()
        working = 0 to ids.size
        for ((i, id) in ids.withIndex()) {
            try {
                statuses = statuses + (id to repository.setRelationStatus(id, status).status)
                done += id
            } catch (e: Exception) {
                if (e is kotlinx.coroutines.CancellationException) throw e
                snackbar.showSnackbar(userMessage(e))
                break
            }
            working = (i + 1) to ids.size
        }
        working = null
        return done
    }

    fun review(ids: List<String>, status: String) {
        if (ids.isEmpty() || working != null) return
        scope.launch {
            val done = apply(ids, status, "PROPOSED")
            selected = selected - done.toSet()
            if (done.isEmpty()) return@launch
            val one = done.size == 1
            val word = if (status == "ACCEPTED") (if (one) "aceptó" else "aceptaron") else (if (one) "rechazó" else "rechazaron")
            val result = snackbar.showSnackbar(
                "Se $word ${plural(done.size, "relación", "relaciones")}", actionLabel = "Deshacer", duration = SnackbarDuration.Long,
            )
            if (result == SnackbarResult.ActionPerformed) apply(done, "PROPOSED", status)
        }
    }

    Scaffold(topBar = { SinapsiaTopBar("Revisar propuestas", onBack) }, snackbarHost = { SnackbarHost(snackbar) }) { padding ->
        LoadableContent(load, Modifier.padding(padding)) { graph ->
            val names = graph.elements.nodes.associate { it.data.id to it.data.label }
            val allPending = pendingReview(graph, statuses, 0.0, emptySet())
            val shown = pendingReview(graph, statuses, minConfidence.toDouble(), hiddenTypes)
            val types = allPending.map { it.type }.distinct().sorted()
            val high = shown.filter { it.confidence >= 0.9 }
            // only what is on the screen: a relation chosen before a filter hid it is not reviewed behind the person's back
            val chosen = shown.map { it.id }.filter { it in selected }
            Box(Modifier.fillMaxSize(), contentAlignment = Alignment.TopCenter) {
                if (allPending.isEmpty()) {
                    EmptyState(Icons.Filled.TaskAlt, "No hay propuestas por revisar", "Todas las relaciones ya fueron aceptadas o rechazadas.")
                } else {
                    Column(Modifier.readableWidth().fillMaxSize()) {
                        LazyColumn(
                            contentPadding = PaddingValues(horizontal = 16.dp, vertical = 8.dp),
                            verticalArrangement = Arrangement.spacedBy(8.dp),
                            modifier = Modifier.weight(1f),
                        ) {
                            // the header is part of the list: in landscape it scrolls away instead of eating the screen
                            item { Column(Modifier.padding(horizontal = 16.dp, vertical = 8.dp), verticalArrangement = Arrangement.spacedBy(4.dp)) {
                                Row(verticalAlignment = Alignment.CenterVertically) {
                                    Text(
                                        "${allPending.size} por revisar · ${shown.size} con estos filtros · ${chosen.size} elegidas",
                                        style = MaterialTheme.typography.titleSmall,
                                        modifier = Modifier.weight(1f),
                                    )
                                    TextButton(onClick = { filtersOpen = !filtersOpen }) { Text(if (filtersOpen) "Ocultar filtros" else "Filtros") }
                                }
                                if (filtersOpen) {
                                    FlowRow(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                                        types.forEach { t ->
                                            FilterChip(
                                                selected = t !in hiddenTypes,
                                                onClick = { hiddenTypes = if (t in hiddenTypes) hiddenTypes - t else hiddenTypes + t },
                                                label = { Text(TYPE_NAMES[t] ?: t) },
                                            )
                                        }
                                    }
                                    Text("Confianza mínima: ${(minConfidence * 100).toInt()} %", style = MaterialTheme.typography.labelMedium)
                                    Slider(minConfidence, { minConfidence = it }, valueRange = 0f..1f)
                                }
                                Row(horizontalArrangement = Arrangement.spacedBy(8.dp), modifier = Modifier.fillMaxWidth()) {
                                    val accept = nodeColor("PROCESS")
                                    Button(
                                        onClick = { review(chosen, "ACCEPTED") },
                                        enabled = chosen.isNotEmpty() && working == null,
                                        colors = ButtonDefaults.buttonColors(containerColor = accept, contentColor = onColorFor(accept)),
                                    ) { Text("Aceptar") }
                                    OutlinedButton(onClick = { review(chosen, "REJECTED") }, enabled = chosen.isNotEmpty() && working == null) {
                                        Text("Rechazar")
                                    }
                                    TextButton(
                                        onClick = { selected = if (chosen.size == shown.size) emptySet() else shown.map { it.id }.toSet() },
                                        enabled = shown.isNotEmpty(),
                                    ) { Text(if (chosen.size == shown.size && shown.isNotEmpty()) "Ninguna" else "Todas") }
                                }
                                TextButton(onClick = { confirmHigh = high }, enabled = high.isNotEmpty() && working == null) {
                                    Text(if (high.size == 1) "Aceptar la de 90 % o más" else "Aceptar las ${high.size} de 90 % o más")
                                }
                                working?.let { (done, total) ->
                                    LinearProgressIndicator(progress = { done / total.toFloat() }, modifier = Modifier.fillMaxWidth())
                                    Text("Guardando $done de $total…", style = MaterialTheme.typography.bodySmall)
                                }
                            } }
                            items(shown, key = { it.id }) { edge ->
                                val checked = edge.id in selected
                                Card(Modifier.fillMaxWidth()) {
                                    Row(verticalAlignment = Alignment.CenterVertically) {
                                        Checkbox(
                                            checked, { selected = if (it) selected + edge.id else selected - edge.id },
                                            modifier = Modifier.semantics {
                                                contentDescription = "Elegir ${names[edge.source] ?: ""} ${TYPE_NAMES[edge.type] ?: edge.type} ${names[edge.target] ?: ""}"
                                            },
                                        )
                                        Column(
                                            Modifier.weight(1f).heightIn(min = 48.dp).clickable { onRelation(edge.id) }.padding(vertical = 8.dp, horizontal = 4.dp),
                                            verticalArrangement = Arrangement.spacedBy(2.dp),
                                        ) {
                                            Text(names[edge.source] ?: edge.source, style = MaterialTheme.typography.bodyMedium)
                                            Text(
                                                "${TYPE_NAMES[edge.type] ?: edge.type} →",
                                                style = MaterialTheme.typography.labelMedium,
                                                color = MaterialTheme.colorScheme.primary,
                                            )
                                            Text(names[edge.target] ?: edge.target, style = MaterialTheme.typography.bodyMedium)
                                        }
                                        Text(
                                            "${(edge.confidence * 100).toInt()} %",
                                            style = MaterialTheme.typography.titleSmall,
                                            modifier = Modifier.padding(end = 12.dp),
                                        )
                                    }
                                }
                            }
                        }
                    }
                }
            }
        }
    }

    confirmHigh?.let { list ->
        AlertDialog(
            onDismissRequest = { confirmHigh = null },
            title = { Text(if (list.size == 1) "¿Aceptar 1 relación?" else "¿Aceptar ${list.size} relaciones?") },
            text = { Text("Son las propuestas visibles con confianza de 90 % o más. Podrás deshacerlo justo después, o revisar cada una desde su detalle.") },
            confirmButton = {
                TextButton(onClick = {
                    confirmHigh = null
                    review(list.map { it.id }, "ACCEPTED")
                }) { Text("Aceptar") }
            },
            dismissButton = { TextButton(onClick = { confirmHigh = null }) { Text("Cancelar") } },
        )
    }
}
