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
    fun aMalformedBackendUrlIsNotValid() {
        assertTrue(isValidBaseUrl("192.168.1.70:8000"))
        assertTrue(isValidBaseUrl("http://10.0.2.2:8000"))
        assertFalse(isValidBaseUrl(""))
        assertFalse(isValidBaseUrl("   "))
        assertFalse(isValidBaseUrl("http://"))
        assertFalse(isValidBaseUrl("http://exa mple:80"))
    }

    @Test
    fun reviewingManyRelationsChangesAllOfThem() = runTest {
        val repo = DemoRepository(latencyMs = 0)
        val ids = repo.graph(null).elements.edges.map { it.data.id }.take(2)
        assertEquals(2, repo.reviewRelations("any", ids, "ACCEPTED", "PROPOSED"))
        ids.forEach { assertEquals("ACCEPTED", repo.relation(it).status) }
        assertEquals(2, repo.reviewRelations("any", ids, "PROPOSED", "ACCEPTED"))
        ids.forEach { assertEquals("PROPOSED", repo.relation(it).status) }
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

class DiscoveryTest {
    @Test
    fun subnetSweepSkipsThePhoneAndCoversTheRest() {
        val hosts = subnetHosts("192.168.1.45")
        assertEquals(253, hosts.size)
        assertFalse("192.168.1.45" in hosts)
        assertTrue("192.168.1.70" in hosts)
        assertTrue(subnetHosts(null).isEmpty())
        assertTrue(subnetHosts("fe80::1").isEmpty())
    }

    @Test
    fun priorityHostsStartWithTheSavedUrlThenTheGateway() {
        assertEquals(listOf(null, "192.168.1.1", "10.0.2.2", HOTSPOT_PC_HOST), priorityHosts("192.168.1.1"))
        assertEquals(listOf(null, "10.0.2.2", HOTSPOT_PC_HOST), priorityHosts(null))
        assertEquals(listOf(null, "10.0.2.2", HOTSPOT_PC_HOST), priorityHosts("10.0.2.2"))
    }

    @Test
    fun onlyTheSinapsiaHealthAnswerCounts() {
        assertTrue(looksLikeSinapsia("""{"status":"ok","version":"0.1.0","llm_configured":false}"""))
        assertFalse(looksLikeSinapsia("""{"status":"ok"}"""))
        assertFalse(looksLikeSinapsia("<html>router login</html>"))
    }
}
