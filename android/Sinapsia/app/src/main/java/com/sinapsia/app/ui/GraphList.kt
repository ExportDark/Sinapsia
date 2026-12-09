package com.sinapsia.app.ui

import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.remember
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.semantics.clearAndSetSemantics
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.role
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.unit.dp
import com.sinapsia.app.data.GraphOut

private data class NodeRow(val id: String, val type: String, val name: String, val relations: Int)

/**
 * The graph as a list: the canvas of the graph is a picture for a screen reader, so every node is also reachable
 * here, with its type and how many relations it has. It respects the type filters and the search of the graph view.
 */
@Composable
fun GraphList(
    graph: GraphOut,
    hiddenTypes: Set<String>,
    query: String,
    onQuery: (String) -> Unit,
    onNode: (String) -> Unit,
) {
    val rows = remember(graph) {
        val degree = HashMap<String, Int>()
        for (edge in graph.elements.edges) {
            degree[edge.data.source] = (degree[edge.data.source] ?: 0) + 1
            degree[edge.data.target] = (degree[edge.data.target] ?: 0) + 1
        }
        graph.elements.nodes.map { NodeRow(it.data.id, it.data.type, it.data.label, degree[it.data.id] ?: 0) }
            .sortedWith(compareBy({ TYPE_NAMES[it.type] ?: it.type }, { it.name.lowercase() }))
    }
    val needle = query.trim().lowercase()
    val shown = rows.filter { it.type !in hiddenTypes && (needle.isEmpty() || needle in it.name.lowercase()) }

    Column(Modifier.fillMaxSize()) {
        OutlinedTextField(
            query, onQuery, label = { Text("Buscar un nodo") }, singleLine = true,
            supportingText = { Text(plural(shown.size, "nodo", "nodos")) },
            modifier = Modifier.fillMaxWidth().padding(horizontal = 16.dp),
        )
        LazyColumn(Modifier.fillMaxWidth().weight(1f)) {
            items(shown, key = { it.id }) { row ->
                val typeName = TYPE_NAMES[row.type] ?: row.type
                val relations = plural(row.relations, "relación", "relaciones")
                Row(
                    Modifier.fillMaxWidth().heightIn(min = 56.dp)
                        .clickable(role = Role.Button) { onNode(row.id) }
                        .padding(horizontal = 16.dp, vertical = 8.dp)
                        // one announcement for the whole row: "Regla, Plazo de entrega, 3 relaciones"
                        .clearAndSetSemantics { contentDescription = "$typeName, ${row.name}, $relations"; role = Role.Button },
                    verticalAlignment = Alignment.CenterVertically,
                    horizontalArrangement = Arrangement.spacedBy(12.dp),
                ) {
                    Box(Modifier.size(14.dp).clip(CircleShape).background(nodeColor(row.type)))
                    Column(Modifier.weight(1f)) {
                        Text(row.name, style = MaterialTheme.typography.bodyLarge)
                        Text("$typeName · $relations", style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                    }
                }
                HorizontalDivider()
            }
        }
    }
}
