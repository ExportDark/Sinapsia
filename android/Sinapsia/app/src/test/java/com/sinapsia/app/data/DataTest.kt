package com.sinapsia.app.data

import kotlinx.coroutines.test.runTest
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test

class DataTest {
    @Test
    fun baseUrlGetsSchemeAndTrailingSlash() {
        assertEquals("http://192.168.1.70:8000/", normalizeBaseUrl(" 192.168.1.70:8000 "))
        assertEquals("http://10.0.2.2:8000/", normalizeBaseUrl("http://10.0.2.2:8000/"))
        assertEquals("https://example.com/api/", normalizeBaseUrl("https://example.com/api"))
    }

    @Test
    fun fastApiDetailIsReadAsTheMessage() {
        assertEquals("El PDF pasa de 20 MB", parseDetail("""{"detail": "El PDF pasa de 20 MB"}"""))
        assertEquals("Field required", parseDetail("""{"detail": [{"msg": "Field required", "loc": ["body"]}]}"""))
        assertNull(parseDetail("""{"other": 1}"""))
    }

    @Test
    fun demoJobAdvancesUntilDoneAndTheDocumentFollows() = runTest {
        val repo = DemoRepository(latencyMs = 0)
        val accepted = repo.uploadText("Política", "El cliente podrá solicitar reembolso.")
        var job = repo.job(accepted.job_id)
        var polls = 1
        while (!job.finished) {
            job = repo.job(accepted.job_id)
            polls++
        }
        assertEquals("done", job.status)
        assertEquals(100, job.progress)
        assertTrue(polls in 5..10)
        assertEquals("done", repo.documents().first { it.id == accepted.document_id }.job_status)
    }

    @Test
    fun demoGraphReviewAndAsk() = runTest {
        val repo = DemoRepository(latencyMs = 0)
        val graph = repo.graph(null).elements
        assertEquals(7, graph.nodes.size)
        val edge = graph.edges.first()
        assertEquals("ACCEPTED", repo.setRelationStatus(edge.data.id, "ACCEPTED").status)
        assertEquals("ACCEPTED", repo.graph(null).elements.edges.first().data.status)
        assertTrue(repo.node("n2").relations.any { it.direction == "out" })
        assertTrue(repo.ask("¿Qué requisitos hay para la residencia?", null).has_evidence)
        assertFalse(repo.ask("¿Cuánto cuesta el estacionamiento?", null).has_evidence)
    }

    @Test
    fun aFailedDemoDocumentIsRetriedAndThenDeleted() = runTest {
        val repo = DemoRepository(latencyMs = 0)
        val failed = repo.documents().first { it.job_status == "error" }
        val accepted = repo.retryDocument(failed.id)
        assertEquals(failed.id, accepted.document_id)
        assertEquals("pending", repo.documents().first { it.id == failed.id }.job_status)
        val busy = runCatching { repo.deleteDocument(failed.id) }
        assertTrue(busy.isFailure) // still processing
        while (!repo.job(accepted.job_id).finished) Unit
        repo.deleteDocument(failed.id)
        assertFalse(repo.documents().any { it.id == failed.id })
        assertTrue(runCatching { repo.retryDocument(failed.id) }.isFailure)
    }
}
