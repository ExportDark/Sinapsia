package com.sinapsia.app.ui

import androidx.compose.foundation.isSystemInDarkTheme
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Shapes
import androidx.compose.material3.Typography
import androidx.compose.material3.darkColorScheme
import androidx.compose.material3.lightColorScheme
import androidx.compose.runtime.Composable
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp

/** One color per node type; Kotlin passes them to the graph (graph.html), so they live only here. */
val NODE_COLORS = mapOf(
    "RULE" to Color(0xFF3F5FBF),
    "CONDITION" to Color(0xFFD98A00),
    "PROCESS" to Color(0xFF2E8B57),
    "EXCEPTION" to Color(0xFFC0392B),
    "ENTITY" to Color(0xFF7B5EA7),
    "DOCUMENT" to Color(0xFF6B6F80),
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

/** Edge styles by review status; the graph and its legend both read these. */
val EDGE_COLORS = mapOf(
    "PROPOSED" to Color(0xFF9094A6),
    "ACCEPTED" to Color(0xFF2E8B57),
    "REJECTED" to Color(0xFFC0392B),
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

// Sober academic palette: indigo on cool grays (Material 3 tonal roles, light and dark).
private val LightScheme = lightColorScheme(
    primary = Color(0xFF3949AB),
    onPrimary = Color(0xFFFFFFFF),
    primaryContainer = Color(0xFFDEE0FF),
    onPrimaryContainer = Color(0xFF0B1A6B),
    secondary = Color(0xFF5B5F7A),
    onSecondary = Color(0xFFFFFFFF),
    secondaryContainer = Color(0xFFE0E1F9),
    onSecondaryContainer = Color(0xFF181B31),
    tertiary = Color(0xFF2E7D6B),
    onTertiary = Color(0xFFFFFFFF),
    tertiaryContainer = Color(0xFFB4F0DD),
    onTertiaryContainer = Color(0xFF00201A),
    background = Color(0xFFFAF8FF),
    onBackground = Color(0xFF1B1B21),
    surface = Color(0xFFFAF8FF),
    onSurface = Color(0xFF1B1B21),
    surfaceVariant = Color(0xFFE3E1EC),
    onSurfaceVariant = Color(0xFF46464F),
    outline = Color(0xFF777680),
    outlineVariant = Color(0xFFC7C5D0),
    error = Color(0xFFBA1A1A),
    onError = Color(0xFFFFFFFF),
    errorContainer = Color(0xFFFFDAD6),
    onErrorContainer = Color(0xFF410002),
)

private val DarkScheme = darkColorScheme(
    primary = Color(0xFFBAC3FF),
    onPrimary = Color(0xFF08218A),
    primaryContainer = Color(0xFF293CA0),
    onPrimaryContainer = Color(0xFFDEE0FF),
    secondary = Color(0xFFC3C5DD),
    onSecondary = Color(0xFF2C2F42),
    secondaryContainer = Color(0xFF424659),
    onSecondaryContainer = Color(0xFFE0E1F9),
    tertiary = Color(0xFF98D4C1),
    onTertiary = Color(0xFF00382E),
    tertiaryContainer = Color(0xFF145045),
    onTertiaryContainer = Color(0xFFB4F0DD),
    background = Color(0xFF121318),
    onBackground = Color(0xFFE4E1E9),
    surface = Color(0xFF121318),
    onSurface = Color(0xFFE4E1E9),
    surfaceVariant = Color(0xFF46464F),
    onSurfaceVariant = Color(0xFFC7C5D0),
    outline = Color(0xFF918F9A),
    outlineVariant = Color(0xFF46464F),
    error = Color(0xFFFFB4AB),
    onError = Color(0xFF690005),
    errorContainer = Color(0xFF93000A),
    onErrorContainer = Color(0xFFFFDAD6),
)

private val SinapsiaTypography = Typography(
    headlineSmall = TextStyle(fontWeight = FontWeight.SemiBold, fontSize = 24.sp, lineHeight = 32.sp),
    titleLarge = TextStyle(fontWeight = FontWeight.SemiBold, fontSize = 22.sp, lineHeight = 28.sp),
    titleMedium = TextStyle(fontWeight = FontWeight.SemiBold, fontSize = 16.sp, lineHeight = 24.sp, letterSpacing = 0.1.sp),
    bodyLarge = TextStyle(fontSize = 16.sp, lineHeight = 24.sp, letterSpacing = 0.2.sp),
    bodyMedium = TextStyle(fontSize = 14.sp, lineHeight = 21.sp, letterSpacing = 0.2.sp),
    labelLarge = TextStyle(fontWeight = FontWeight.Medium, fontSize = 14.sp, lineHeight = 20.sp, letterSpacing = 0.1.sp),
)

private val SinapsiaShapes = Shapes(
    small = RoundedCornerShape(8.dp),
    medium = RoundedCornerShape(12.dp),
    large = RoundedCornerShape(16.dp),
)

@Composable
fun SinapsiaTheme(content: @Composable () -> Unit) {
    MaterialTheme(
        colorScheme = if (isSystemInDarkTheme()) DarkScheme else LightScheme,
        typography = SinapsiaTypography,
        shapes = SinapsiaShapes,
        content = content,
    )
}
