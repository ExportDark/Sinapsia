package com.sinapsia.app.ui

import com.sinapsia.app.data.DocumentStats
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test
import java.time.Instant
import java.time.ZoneId

class FormatTest {
    private val utc = ZoneId.of("UTC")
    private val now = Instant.parse("2026-12-08T22:00:00Z")

    @Test
    fun datesAreRelativeForTodayAndYesterday() {
        assertEquals("hoy 21:30", formatCreated("2026-12-08T21:30:00Z", now, utc))
        assertEquals("ayer 09:05", formatCreated("2026-12-07T09:05:00Z", now, utc))
        assertEquals("1 dic 2026", formatCreated("2026-12-01T10:30:00Z", now, utc))
        assertEquals("no es fecha", formatCreated("no es fecha", now, utc))
    }

    @Test
    fun wholeDoublesFromGsonLoseTheirDecimal() {
        assertEquals("12", formatCount(12.0))
        assertEquals("0,8", formatCount(0.8))
        assertEquals("—", formatCount(null))
    }

    @Test
    fun statLinesShowOnlyWhatTheBackendSent() {
        val stats = DocumentStats(
            412, 58, 31.5, 96, 140, 12, noise = 30,
            filter = mapOf("predicted" to mapOf("RULE" to 90.0, "OTHER" to 300.0)),
            knowledge = mapOf("llm" to mapOf("requests" to 40.0, "api_calls" to 12.0, "cache_hits" to 28.0)),
        )
        val lines = statLines(stats).toMap()
        assertEquals("412", lines["Oraciones"])
        assertEquals("31,5 %", lines["Fragmentos filtrados"])
        assertEquals("90 reglas, 300 otras", lines["Oraciones por clase"])
        assertEquals("28", lines["Respuestas de la caché"])
        assertTrue(statLines(DocumentStats(null, null, null, null, null, null)).isEmpty())
    }

    @Test
    fun countsUseTheSingularOnlyForOne() {
        assertEquals("1 relación", plural(1, "relación", "relaciones"))
        assertEquals("0 relaciones", plural(0, "relación", "relaciones"))
        assertEquals("12 nodos", plural(12, "nodo", "nodos"))
    }
}
