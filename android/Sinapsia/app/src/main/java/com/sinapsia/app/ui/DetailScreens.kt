package com.sinapsia.app.ui

import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.Button
import androidx.compose.material3.ButtonDefaults
import androidx.compose.material3.Card
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.Scaffold
import androidx.compose.material3.SnackbarHost
import androidx.compose.material3.SnackbarHostState
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.font.FontStyle
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import com.sinapsia.app.data.EvidenceOut
import com.sinapsia.app.data.NodeRelationOut
import com.sinapsia.app.data.SinapsiaRepository
import com.sinapsia.app.data.userMessage
import kotlinx.coroutines.launch

@Composable
fun TypeChip(type: String) {
    Text(
        TYPE_NAMES[type] ?: type,
        color = Color.White,
        style = MaterialTheme.typography.labelMedium,
        modifier = Modifier.background(nodeColor(type), RoundedCornerShape(50)).padding(horizontal = 10.dp, vertical = 2.dp),
    )
}

@Composable
private fun Section(title: String, content: @Composable () -> Unit) {
    Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
        Text(title, style = MaterialTheme.typography.titleSmall, color = MaterialTheme.colorScheme.primary)
        content()
    }
}

@Composable
private fun EvidenceCard(e: EvidenceOut) {
    Card(Modifier.fillMaxWidth()) {
        Column(Modifier.padding(12.dp), verticalArrangement = Arrangement.spacedBy(4.dp)) {
            Text("«${e.quote}»", fontStyle = FontStyle.Italic)
            Text("${e.document_title}, p. ${e.page}", style = MaterialTheme.typography.bodySmall)
        }
    }
}

/** Accept / reject buttons for a relation (PATCH /relations/{id}). */
@Composable
private fun ReviewButtons(status: String, busy: Boolean, onSet: (String) -> Unit) {
    Row(horizontalArrangement = Arrangement.spacedBy(8.dp), verticalAlignment = Alignment.CenterVertically) {
        Text(STATUS_NAMES[status] ?: status, style = MaterialTheme.typography.labelMedium, modifier = Modifier.weight(1f))
        OutlinedButton(onClick = { onSet("REJECTED") }, enabled = !busy && status != "REJECTED") { Text("Rechazar") }
        Button(
            onClick = { onSet("ACCEPTED") },
            enabled = !busy && status != "ACCEPTED",
            colors = ButtonDefaults.buttonColors(containerColor = nodeColor("PROCESS")),
        ) { Text("Aceptar") }
    }
}

@Composable
fun NodeScreen(
    repository: SinapsiaRepository,
    nodeId: String,
    onRelation: (String) -> Unit,
    onNode: (String) -> Unit,
    onBack: () -> Unit,
) {
    val load = rememberLoad(repository, nodeId) { repository.node(nodeId) }
    val snackbar = remember { SnackbarHostState() }
    val scope = rememberCoroutineScope()
    var statuses by remember(nodeId) { mutableStateOf(mapOf<String, String>()) }
    var busy by remember { mutableStateOf<String?>(null) }

    fun review(relation: NodeRelationOut, status: String) {
        busy = relation.id
        scope.launch {
            try {
                statuses = statuses + (relation.id to repository.setRelationStatus(relation.id, status).status)
            } catch (e: Exception) {
                snackbar.showSnackbar(userMessage(e))
            } finally {
                busy = null
            }
        }
    }

    Scaffold(topBar = { SinapsiaTopBar("Detalle", onBack) }, snackbarHost = { SnackbarHost(snackbar) }) { padding ->
        LoadableContent(load, Modifier.padding(padding)) { node ->
            Column(
                Modifier.fillMaxSize().verticalScroll(rememberScrollState()).padding(16.dp),
                verticalArrangement = Arrangement.spacedBy(20.dp),
            ) {
                Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
                    TypeChip(node.type)
                    Text(node.name, style = MaterialTheme.typography.headlineSmall)
                    if (node.description.isNotBlank()) Text(node.description)
                    if (node.aliases.isNotEmpty()) {
                        Text("También: ${node.aliases.joinToString(", ")}", style = MaterialTheme.typography.bodySmall)
                    }
                }
                if (node.attributes.isNotEmpty()) {
                    Section("Atributos") {
                        node.attributes.forEach { (k, v) ->
                            Row { Text("$k: ", fontWeight = FontWeight.SemiBold); Text(v?.toString() ?: "") }
                        }
                    }
                }
                Section("Evidencias") { node.evidences.forEach { EvidenceCard(it) } }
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
                                    modifier = Modifier.clickable { onRelation(r.id) },
                                )
                                Row(horizontalArrangement = Arrangement.spacedBy(16.dp)) {
                                    Text("Ver evidencia", color = MaterialTheme.colorScheme.primary,
                                        style = MaterialTheme.typography.labelMedium, modifier = Modifier.clickable { onRelation(r.id) })
                                    Text("Ir al otro nodo", color = MaterialTheme.colorScheme.primary,
                                        style = MaterialTheme.typography.labelMedium, modifier = Modifier.clickable { onNode(r.other_node_id) })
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

@Composable
fun RelationScreen(repository: SinapsiaRepository, relationId: String, onNode: (String) -> Unit, onBack: () -> Unit) {
    val load = rememberLoad(repository, relationId) { repository.relation(relationId) }
    val snackbar = remember { SnackbarHostState() }
    val scope = rememberCoroutineScope()
    var status by remember(relationId) { mutableStateOf<String?>(null) }
    var busy by remember { mutableStateOf(false) }

    Scaffold(topBar = { SinapsiaTopBar("Relación", onBack) }, snackbarHost = { SnackbarHost(snackbar) }) { padding ->
        LoadableContent(load, Modifier.padding(padding)) { r ->
            Column(
                Modifier.fillMaxSize().verticalScroll(rememberScrollState()).padding(16.dp),
                verticalArrangement = Arrangement.spacedBy(20.dp),
            ) {
                Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
                    Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                        TypeChip(r.source.type)
                        Text(r.source.name, modifier = Modifier.clickable { onNode(r.source.id) }, fontWeight = FontWeight.SemiBold)
                    }
                    Text("↓ ${TYPE_NAMES[r.type] ?: r.type}", style = MaterialTheme.typography.titleMedium)
                    Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                        TypeChip(r.target.type)
                        Text(r.target.name, modifier = Modifier.clickable { onNode(r.target.id) }, fontWeight = FontWeight.SemiBold)
                    }
                }
                if (r.explanation.isNotBlank()) Text(r.explanation)
                Text(
                    "Confianza ${"%.0f".format(r.confidence * 100)} % · " +
                        (if (r.origin == "cross_chunk") "entre fragmentos" else "dentro de un fragmento"),
                    style = MaterialTheme.typography.bodySmall,
                )
                Section("Evidencia") { r.evidences.forEach { EvidenceCard(it) } }
                Section("Revisión") {
                    ReviewButtons(status ?: r.status, busy) { new ->
                        busy = true
                        scope.launch {
                            try {
                                status = repository.setRelationStatus(r.id, new).status
                            } catch (e: Exception) {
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
