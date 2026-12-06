package com.sinapsia.app.ui

import androidx.compose.foundation.isSystemInDarkTheme
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.darkColorScheme
import androidx.compose.material3.lightColorScheme
import androidx.compose.runtime.Composable
import androidx.compose.ui.graphics.Color

/** One color per node type; the graph (graph.html) uses the same values. */
val NODE_COLORS = mapOf(
    "RULE" to Color(0xFF3366CC),
    "CONDITION" to Color(0xFFE08A00),
    "PROCESS" to Color(0xFF2E9E5B),
    "EXCEPTION" to Color(0xFFCC3344),
    "ENTITY" to Color(0xFF7A55B3),
    "DOCUMENT" to Color(0xFF666666),
)

/** Spanish names of the node and relation types, for the screens. */
val TYPE_NAMES = mapOf(
    "RULE" to "Regla",
    "CONDITION" to "Condición",
    "PROCESS" to "Proceso",
    "EXCEPTION" to "Excepción",
    "ENTITY" to "Entidad",
    "REQUIRES" to "requiere",
    "CONSTRAINS" to "limita",
    "TRIGGERS" to "dispara",
    "EXCEPTION_TO" to "es excepción de",
    "INVOLVES" to "involucra",
    "PART_OF" to "es parte de",
    "PRECEDES" to "precede a",
)

val STATUS_NAMES = mapOf("PROPOSED" to "Propuesta", "ACCEPTED" to "Aceptada", "REJECTED" to "Rechazada")

val STAGE_NAMES = mapOf(
    "extracting" to "Leyendo el documento",
    "segmenting" to "Separando oraciones y fragmentos",
    "embedding" to "Calculando embeddings",
    "classifying" to "Clasificando oraciones",
    "extracting_knowledge" to "Extrayendo reglas y relaciones",
    "linking" to "Uniendo el grafo",
    "saving" to "Guardando",
)

fun nodeColor(type: String): Color = NODE_COLORS[type] ?: Color.Gray

@Composable
fun SinapsiaTheme(content: @Composable () -> Unit) {
    val scheme = if (isSystemInDarkTheme()) {
        darkColorScheme(primary = Color(0xFF8AB4F8), secondary = Color(0xFF7FD1A3))
    } else {
        lightColorScheme(primary = Color(0xFF2B4C8C), secondary = Color(0xFF2E9E5B))
    }
    MaterialTheme(colorScheme = scheme, content = content)
}
