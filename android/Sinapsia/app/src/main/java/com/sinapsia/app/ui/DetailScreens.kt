package com.sinapsia.app.ui

import android.content.Intent
import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ExperimentalLayoutApi
import androidx.compose.foundation.layout.FlowRow
import androidx.compose.foundation.layout.IntrinsicSize
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxHeight
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.width
import androidx.compose.material.icons.filled.AccountTree
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.Share
import androidx.compose.material3.Button
import androidx.compose.material3.ButtonDefaults
import androidx.compose.material3.Card
import androidx.compose.material3.FilterChip
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.LinearProgressIndicator
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.Scaffold
import androidx.compose.material3.SnackbarHost
import androidx.compose.material3.SnackbarHostState
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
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
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.text.font.FontStyle
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextDecoration
import androidx.compose.ui.unit.dp
import com.sinapsia.app.data.EvidenceOut
import com.sinapsia.app.data.ImpactOut
import com.sinapsia.app.data.NodeRelationOut
import com.sinapsia.app.data.ReachedOut
import com.sinapsia.app.data.RelationOut
import com.sinapsia.app.data.SinapsiaRepository
import com.sinapsia.app.data.userMessage
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.launch

@Composable
fun TypeChip(type: String) {
    val color = nodeColor(type)
    Text(
        TYPE_NAMES[type] ?: type,
        color = onColorFor(color),
        style = MaterialTheme.typography.labelMedium,
        modifier = Modifier.background(color, RoundedCornerShape(50)).padding(horizontal = 10.dp, vertical = 2.dp),
    )
}

@Composable
private fun Section(title: String, content: @Composable () -> Unit) {
    Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
        Text(title, style = MaterialTheme.typography.titleSmall, color = MaterialTheme.colorScheme.primary)
        content()
    }
}

/** A quote with an accent bar; a quote is always shown with its document and page. */
@Composable
private fun EvidenceCard(e: EvidenceOut) {
    Card(Modifier.fillMaxWidth()) {
        Row(Modifier.height(IntrinsicSize.Min)) {
            Box(Modifier.width(4.dp).fillMaxHeight().background(MaterialTheme.colorScheme.primary))
            Column(Modifier.padding(12.dp), verticalArrangement = Arrangement.spacedBy(4.dp)) {
                Text("«${e.quote}»", fontStyle = FontStyle.Italic)
                Text("${e.document_title}, p. ${e.page}", style = MaterialTheme.typography.bodySmall)
            }
        }
    }
}

/** Confidence as a bar and a number (the number is what a screen reader says). */
@Composable
fun ConfidenceBar(confidence: Double, modifier: Modifier = Modifier) {
    val percent = (confidence * 100).toInt().coerceIn(0, 100)
    Column(modifier, verticalArrangement = Arrangement.spacedBy(4.dp)) {
        Text("Confianza $percent %", style = MaterialTheme.typography.labelMedium)
        LinearProgressIndicator(progress = { percent / 100f }, modifier = Modifier.fillMaxWidth())
    }
}

/** A node name that is a button: colored, underlined, with a 48 dp target. */
@Composable
private fun NodeLink(name: String, onClick: () -> Unit, modifier: Modifier = Modifier) {
    Text(
        name,
        color = MaterialTheme.colorScheme.primary,
        fontWeight = FontWeight.SemiBold,
        textDecoration = TextDecoration.Underline,
        modifier = modifier.heightIn(min = 48.dp).clickable(role = Role.Button, onClick = onClick).padding(vertical = 12.dp),
    )
}

/** Accept / reject buttons for a relation (PATCH /relations/{id}); a reviewed relation can go back to PROPOSED. */
@Composable
private fun ReviewButtons(status: String, busy: Boolean, onSet: (String) -> Unit) {
    Column(verticalArrangement = Arrangement.spacedBy(4.dp)) {
        Row(horizontalArrangement = Arrangement.spacedBy(8.dp), verticalAlignment = Alignment.CenterVertically) {
            Text(STATUS_NAMES[status] ?: status, style = MaterialTheme.typography.labelMedium, modifier = Modifier.weight(1f))
            OutlinedButton(onClick = { onSet("REJECTED") }, enabled = !busy && status != "REJECTED") { Text("Rechazar") }
            val accept = nodeColor("PROCESS")
            Button(
                onClick = { onSet("ACCEPTED") },
                enabled = !busy && status != "ACCEPTED",
                colors = ButtonDefaults.buttonColors(containerColor = accept, contentColor = onColorFor(accept)),
            ) { Text("Aceptar") }
        }
        if (status != "PROPOSED") {
            TextButton(onClick = { onSet("PROPOSED") }, enabled = !busy) { Text("Volver a propuesta") }
        }
    }
}

private fun distanceLabel(distance: Int) = if (distance == 1) "A 1 salto" else "A $distance saltos"

/** What depends on a node, or what it affects (GET /nodes/{id}/impact, DECISIONS §8). */
@OptIn(ExperimentalLayoutApi::class)
@Composable
private fun ImpactSection(repository: SinapsiaRepository, nodeId: String, onNode: (String) -> Unit) {
    var dependents by rememberSaveable { mutableStateOf(true) }
    var depth by rememberSaveable { mutableStateOf(2) }
    var result by remember { mutableStateOf<ImpactOut?>(null) }
    var error by remember { mutableStateOf<String?>(null) }
    LaunchedEffect(nodeId, dependents, depth) {
        result = null
        error = null
        try {
            result = repository.impact(nodeId, depth, if (dependents) "dependents" else "affected")
        } catch (e: Exception) {
            if (e is CancellationException) throw e
            error = userMessage(e)
        }
    }
    Section("Impacto") {
        FlowRow(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
            FilterChip(dependents, { dependents = true }, label = { Text("Depende de esto") })
            FilterChip(!dependents, { dependents = false }, label = { Text("Afecta a") })
        }
        FlowRow(horizontalArrangement = Arrangement.spacedBy(8.dp), verticalArrangement = Arrangement.spacedBy(4.dp)) {
            (1..3).forEach { d -> FilterChip(depth == d, { depth = d }, label = { Text(if (d == 1) "1 salto" else "$d saltos") }) }
        }
        val reached: List<ReachedOut>? = result?.let { if (dependents) it.dependents else it.affected }
        when {
            error != null -> Text(error!!, color = MaterialTheme.colorScheme.error)
            reached == null -> Text("Calculando…", style = MaterialTheme.typography.bodySmall)
            reached.isEmpty() -> Text(
                if (dependents) "Nada depende de este nodo (sin relaciones aceptadas o propuestas que lleguen a él)."
                else "Este nodo no afecta a otros (sin relaciones que salgan de él).",
                style = MaterialTheme.typography.bodySmall,
            )
            else -> reached.groupBy { it.distance }.toSortedMap().forEach { (distance, items) ->
                Text(distanceLabel(distance), style = MaterialTheme.typography.labelMedium)
                items.forEach { r ->
                    Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                        TypeChip(r.type)
                        NodeLink(r.name, { onNode(r.id) }, Modifier.weight(1f, fill = false))
                        Text("vía «${TYPE_NAMES[r.relation_type] ?: r.relation_type}»", style = MaterialTheme.typography.bodySmall)
                    }
                }
            }
        }
        Text("No cuenta las relaciones rechazadas.", style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
    }
}

@Composable
fun NodeScreen(
    repository: SinapsiaRepository,
    nodeId: String,
    onRelation: (String) -> Unit,
    onNode: (String) -> Unit,
    onShowInGraph: (String) -> Unit,
    onBack: () -> Unit,
) {
    val load = rememberLoad(repository, nodeId) { repository.node(nodeId) }
    val snackbar = remember { SnackbarHostState() }
    val scope = rememberCoroutineScope()
    var statuses by remember(nodeId) { mutableStateOf(mapOf<String, String>()) }
    var busy by remember { mutableStateOf<String?>(null) }
    val title = ((load.state.value as? Loadable.Ready)?.value?.name) ?: "Detalle"

    fun review(relation: NodeRelationOut, status: String) {
        busy = relation.id
        scope.launch {
            try {
                statuses = statuses + (relation.id to repository.setRelationStatus(relation.id, status).status)
            } catch (e: Exception) {
                if (e is kotlinx.coroutines.CancellationException) throw e
                snackbar.showSnackbar(userMessage(e))
            } finally {
                busy = null
            }
        }
    }

    Scaffold(topBar = { SinapsiaTopBar(title, onBack) }, snackbarHost = { SnackbarHost(snackbar) }) { padding ->
        LoadableContent(load, Modifier.padding(padding)) { node ->
            Box(Modifier.fillMaxSize(), contentAlignment = Alignment.TopCenter) {
                Column(
                    Modifier.readableWidth().fillMaxSize().verticalScroll(rememberScrollState()).padding(16.dp),
                    verticalArrangement = Arrangement.spacedBy(20.dp),
                ) {
                    Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
                        TypeChip(node.type)
                        Text(node.name, style = MaterialTheme.typography.headlineSmall)
                        if (node.description.isNotBlank()) Text(node.description)
                        OutlinedButton(onClick = { onShowInGraph(node.id) }) {
                            Icon(Icons.Filled.AccountTree, null, Modifier.size(18.dp))
                            Spacer(Modifier.width(8.dp))
                            Text("Ver en el grafo")
                        }
                        if (node.aliases.isNotEmpty()) {
                            Text("También: ${node.aliases.joinToString(", ")}", style = MaterialTheme.typography.bodySmall)
                        }
                    }
                    if (node.attributes.isNotEmpty()) {
                        Section("Atributos") {
                            node.attributes.forEach { (k, v) ->
                                Row {
                                    Text("$k: ", fontWeight = FontWeight.Bold)
                                    Text(v?.toString() ?: "")
                                }
                            }
                        }
                    }
                    Section("Evidencias") {
                        if (node.evidences.isEmpty()) Text("Sin evidencias.", style = MaterialTheme.typography.bodySmall)
                        node.evidences.forEach { EvidenceCard(it) }
                    }
                    ImpactSection(repository, nodeId, onNode)
                    Section("Relaciones") {
                        if (node.relations.isEmpty()) Text("Sin relaciones.", style = MaterialTheme.typography.bodySmall)
                        node.relations.forEach { r ->
                            val status = statuses[r.id] ?: r.status
                            Card(Modifier.fillMaxWidth()) {
                                Column(Modifier.padding(12.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                                    val verb = TYPE_NAMES[r.type] ?: r.type
                                    Text(
                                        if (r.direction == "out") "Este nodo $verb «${r.other_node_name}»"
                                        else "«${r.other_node_name}» $verb este nodo",
                                        modifier = Modifier.heightIn(min = 48.dp).clickable(role = Role.Button) { onRelation(r.id) }.padding(vertical = 12.dp),
                                    )
                                    Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                                        TextButton(onClick = { onRelation(r.id) }) { Text("Ver evidencia") }
                                        TextButton(onClick = { onNode(r.other_node_id) }) { Text("Ir al otro nodo") }
                                    }
                                    HorizontalDivider()
                                    ReviewButtons(status, busy == r.id) { review(r, it) }
                                }
                            }
                        }
                    }
                }
            }
        }
    }
}

private fun shareText(r: RelationOut) = buildString {
    append("${r.source.name} ${TYPE_NAMES[r.type] ?: r.type} ${r.target.name}")
    if (r.explanation.isNotBlank()) append("\n${r.explanation}")
    r.evidences.forEach { append("\n— ${it.document_title}, p. ${it.page}: «${it.quote}»") }
    append("\nConfianza ${"%.0f".format(r.confidence * 100)} % · ${STATUS_NAMES[r.status] ?: r.status}")
}

@Composable
fun RelationScreen(repository: SinapsiaRepository, relationId: String, onNode: (String) -> Unit, onBack: () -> Unit) {
    val load = rememberLoad(repository, relationId) { repository.relation(relationId) }
    val snackbar = remember { SnackbarHostState() }
    val scope = rememberCoroutineScope()
    val context = LocalContext.current
    var status by remember(relationId) { mutableStateOf<String?>(null) }
    var busy by remember { mutableStateOf(false) }
    val loaded = (load.state.value as? Loadable.Ready)?.value

    Scaffold(
        topBar = {
            SinapsiaTopBar("Relación", onBack) {
                if (loaded != null) {
                    IconButton(onClick = {
                        val send = Intent(Intent.ACTION_SEND).setType("text/plain").putExtra(Intent.EXTRA_TEXT, shareText(loaded))
                        context.startActivity(Intent.createChooser(send, "Compartir la relación"))
                    }) { Icon(Icons.Filled.Share, "Compartir la relación") }
                }
            }
        },
        snackbarHost = { SnackbarHost(snackbar) },
    ) { padding ->
        LoadableContent(load, Modifier.padding(padding)) { r ->
            Box(Modifier.fillMaxSize(), contentAlignment = Alignment.TopCenter) {
                Column(
                    Modifier.readableWidth().fillMaxSize().verticalScroll(rememberScrollState()).padding(16.dp),
                    verticalArrangement = Arrangement.spacedBy(20.dp),
                ) {
                    Column(verticalArrangement = Arrangement.spacedBy(4.dp)) {
                        Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                            TypeChip(r.source.type)
                            NodeLink(r.source.name, { onNode(r.source.id) }, Modifier.weight(1f, fill = false))
                        }
                        Text("↓ ${TYPE_NAMES[r.type] ?: r.type}", style = MaterialTheme.typography.titleMedium)
                        Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                            TypeChip(r.target.type)
                            NodeLink(r.target.name, { onNode(r.target.id) }, Modifier.weight(1f, fill = false))
                        }
                    }
                    if (r.explanation.isNotBlank()) Text(r.explanation)
                    Column(verticalArrangement = Arrangement.spacedBy(4.dp)) {
                        ConfidenceBar(r.confidence)
                        Text(
                            if (r.origin == "cross_chunk") "Relación entre fragmentos" else "Relación dentro de un fragmento",
                            style = MaterialTheme.typography.bodySmall,
                        )
                    }
                    Section("Evidencia") {
                        if (r.evidences.isEmpty()) Text("Sin evidencias.", style = MaterialTheme.typography.bodySmall)
                        r.evidences.forEach { EvidenceCard(it) }
                    }
                    Section("Revisión") {
                        ReviewButtons(status ?: r.status, busy) { new ->
                            busy = true
                            scope.launch {
                                try {
                                    status = repository.setRelationStatus(r.id, new).status
                                } catch (e: Exception) {
                                    if (e is kotlinx.coroutines.CancellationException) throw e
                                    snackbar.showSnackbar(userMessage(e))
                                } finally {
                                    busy = false
                                }
                            }
                        }
                        Text(
                            "Todo lo que propone la IA entra como propuesta hasta que una persona lo revisa.",
                            style = MaterialTheme.typography.bodySmall,
                        )
                    }
                }
            }
        }
    }
}
