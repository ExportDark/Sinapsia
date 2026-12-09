package com.sinapsia.app.ui

import com.sinapsia.app.data.DocumentStats
import java.time.Instant
import java.time.ZoneId
import java.time.format.DateTimeFormatter
import java.util.Locale

private val ES = Locale.forLanguageTag("es")

/** "hoy 21:30", "ayer 09:05" or "1 dic 2026" from an ISO instant; the raw text if it cannot be read. */
fun formatCreated(iso: String, now: Instant = Instant.now(), zone: ZoneId = ZoneId.systemDefault()): String = try {
    val moment = Instant.parse(iso).atZone(zone)
    val today = now.atZone(zone).toLocalDate()
    val time = DateTimeFormatter.ofPattern("HH:mm", ES)
    when (moment.toLocalDate()) {
        today -> "hoy ${moment.format(time)}"
        today.minusDays(1) -> "ayer ${moment.format(time)}"
        else -> moment.format(DateTimeFormatter.ofPattern("d MMM yyyy", ES)).replace(".", "")
    }
} catch (_: Exception) {
    iso
}

/** Gson reads JSON numbers inside free-form maps as Double: 12.0 is shown as 12. */
/** "1 relación", "2 relaciones": Spanish has one singular form and the counts in the app were all written as plurals. */
fun plural(count: Int, one: String, many: String): String = if (count == 1) "1 $one" else "$count $many"

fun formatCount(value: Any?): String = when (value) {
    null -> "—"
    is Double -> if (value % 1.0 == 0.0) value.toLong().toString() else "%.1f".format(ES, value)
    else -> value.toString()
}

private val LABELS = mapOf(
    "RULE" to "reglas", "CONDITION" to "condiciones", "PROCESS" to "procesos", "EXCEPTION" to "excepciones",
    "ENTITY" to "entidades", "OTHER" to "otras",
)

/** Label / value rows for the document information sheet; only what the backend sent. */
fun statLines(stats: DocumentStats): List<Pair<String, String>> = buildList {
    stats.sentences?.let { add("Oraciones" to it.toString()) }
    stats.chunks?.let { add("Fragmentos" to it.toString()) }
    stats.noise?.let { add("Oraciones de ruido" to it.toString()) }
    stats.filtered_pct?.let { add("Fragmentos filtrados" to "${formatCount(it)} %") }
    stats.nodes?.let { add("Nodos" to it.toString()) }
    stats.relations?.let { add("Relaciones" to it.toString()) }
    stats.relations_dropped_bad_quote?.let { add("Descartadas por cita no verificada" to it.toString()) }
    val predicted = stats.filter?.get("predicted") as? Map<*, *>
    if (predicted != null) {
        val text = predicted.entries.joinToString(", ") { (k, v) -> "${formatCount(v)} ${LABELS[k] ?: k.toString().lowercase()}" }
        add("Oraciones por clase" to text)
    }
    val llm = stats.knowledge?.get("llm") as? Map<*, *>
    if (llm != null) {
        llm["requests"]?.let { add("Solicitudes al modelo" to formatCount(it)) }
        llm["api_calls"]?.let { add("Llamadas reales a la API" to formatCount(it)) }
        llm["cache_hits"]?.let { add("Respuestas de la caché" to formatCount(it)) }
        llm["retries"]?.let { add("Reintentos" to formatCount(it)) }
        llm["validation_failures"]?.let { add("Respuestas inválidas" to formatCount(it)) }
    }
}
