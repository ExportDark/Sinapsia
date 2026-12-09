package com.sinapsia.app.ui

import androidx.compose.ui.graphics.Color
import com.sinapsia.app.data.DemoRepository
import com.sinapsia.app.data.GraphEdge
import com.sinapsia.app.data.GraphEdgeData
import com.sinapsia.app.data.GraphElements
import com.sinapsia.app.data.GraphNode
import com.sinapsia.app.data.GraphNodeData
import com.sinapsia.app.data.GraphOut
import com.sinapsia.app.data.ImpactOut
import com.sinapsia.app.data.ReachedOut
import kotlinx.coroutines.test.runTest
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test

class ScreensLogicTest {
    private fun edge(id: String, type: String, status: String, confidence: Double) =
        GraphEdge(GraphEdgeData(id, "a", "b", type, status, confidence))

    @Test
    fun impactKeepsTheNearestDistanceOfEachNode() {
        val impact = ImpactOut(
            "n", 2,
            dependents = listOf(ReachedOut("x", "X", "RULE", 2, listOf("n", "y", "x"), "REQUIRES")),
            affected = listOf(ReachedOut("x", "X", "RULE", 1, listOf("n", "x"), "TRIGGERS"), ReachedOut("z", "Z", "ENTITY", 2, listOf("n", "x", "z"), "INVOLVES")),
        )
        assertEquals(mapOf("x" to 1, "z" to 2), impactMap(impact))
    }

    @Test
    fun reviewListHasOnlyPendingRelationsBestFirst() {
        val graph = GraphOut(
            GraphElements(
                listOf(GraphNode(GraphNodeData("a", "RULE", "A", emptyList()))),
                listOf(
                    edge("r1", "REQUIRES", "PROPOSED", 0.7), edge("r2", "INVOLVES", "PROPOSED", 0.95),
                    edge("r3", "REQUIRES", "ACCEPTED", 0.99), edge("r4", "REQUIRES", "PROPOSED", 0.4),
                ),
            ),
        )
        assertEquals(listOf("r2", "r1", "r4"), pendingReview(graph, emptyMap(), 0.0, emptySet()).map { it.id })
        assertEquals(listOf("r1"), pendingReview(graph, emptyMap(), 0.5, setOf("INVOLVES")).map { it.id })
        // a status just set in the screen wins over the one the graph came with
        assertEquals(listOf("r1", "r4"), pendingReview(graph, mapOf("r2" to "ACCEPTED"), 0.0, emptySet()).map { it.id })
    }

    @Test
    fun errorAdviceOnlyForErrorsThatHaveAFix() {
        assertNotNull(errorAdvice("GEMINI_API_KEY no configurada"))
        assertNotNull(errorAdvice("Se agotó la cuota diaria"))
        assertNull(errorAdvice("El PDF no tiene texto"))
        assertNull(errorAdvice("El servidor respondió en el teclado (keyboard) de la página 429"))
        assertNotNull(errorAdvice("Gemini no respondió tras 5 reintentos (HTTP 429)"))
        assertNull(errorAdvice(null))
    }

    @Test
    fun citationsAreStyledInsideTheAnswer() {
        val text = highlightCitations("Se requiere el 80 % [1] y cuatro meses [1, 2].", Color.Red)
        assertEquals("Se requiere el 80 % [1] y cuatro meses [1, 2].", text.text)
        assertEquals(2, text.spanStyles.size)
        assertEquals("[1]", text.text.substring(text.spanStyles[0].start, text.spanStyles[0].end))
        assertEquals("[1, 2]", text.text.substring(text.spanStyles[1].start, text.spanStyles[1].end))
    }

    @Test
    fun everyNumberOfACitationIsALinkToItsSource() {
        val opened = mutableListOf<Int>()
        val text = highlightCitations("Dato [1] y otro [1, 3].", Color.Red) { opened += it }
        assertEquals("Dato [1] y otro [1, 3].", text.text)
        val links = text.getLinkAnnotations(0, text.length)
        assertEquals(listOf("1", "1", "3"), links.map { text.text.substring(it.start, it.end) })
        links.forEach { (it.item as androidx.compose.ui.text.LinkAnnotation.Clickable).linkInteractionListener?.onClick(it.item) }
        assertEquals(listOf(1, 1, 3), opened)
    }

    @Test
    fun oldFileCitationsAreNotLinks() {
        val text = highlightCitations("Dato [Doc, p. 5].", Color.Red) { }
        assertEquals(0, text.getLinkAnnotations(0, text.length).size)
    }

    @Test
    fun answersSavedWithTheOldFileCitationsStillRender() {
        val text = highlightCitations("Se requiere el 80 % [Doc, p. 5].", Color.Red)
        assertEquals("[Doc, p. 5]", text.text.substring(text.spanStyles[0].start, text.spanStyles[0].end))
    }

    @Test
    fun textOnTheNodeColorsKeepsAReadableContrast() {
        fun luminance(c: Color): Double {
            fun f(v: Float) = if (v <= 0.03928f) v / 12.92 else Math.pow(((v + 0.055) / 1.055), 2.4)
            return 0.2126 * f(c.red) + 0.7152 * f(c.green) + 0.0722 * f(c.blue)
        }
        for ((type, color) in NODE_COLORS) {
            val on = onColorFor(color)
            val (a, b) = luminance(color) to luminance(on)
            val ratio = (maxOf(a, b) + 0.05) / (minOf(a, b) + 0.05)
            assertTrue("$type has contrast $ratio", ratio >= 4.5)
        }
    }

    @Test
    fun demoImpactFollowsRelationsInBothDirections() = runTest {
        val demo = DemoRepository(latencyMs = 0)
        val impact = demo.impact("n1", 2, "both")
        assertEquals(listOf("n2"), impact.dependents.map { it.id }) // n2 requires n1
        assertTrue(impact.affected.isEmpty())
        val fromRequest = demo.impact("n2", 1, "affected")
        assertEquals(setOf("n1", "n4", "n5", "n7"), fromRequest.affected.map { it.id }.toSet())
        // a rejected relation is not walked
        demo.setRelationStatus("r1", "REJECTED")
        assertTrue(demo.impact("n1", 2, "dependents").dependents.isEmpty())
        demo.setRelationStatus("r1", "PROPOSED") // and putting it back brings it back
        assertEquals(1, demo.impact("n1", 1, "dependents").dependents.size)
    }
}
