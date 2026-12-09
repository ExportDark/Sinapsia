package com.sinapsia.app.data

import com.sun.net.httpserver.HttpServer
import kotlinx.coroutines.CoroutineStart
import kotlinx.coroutines.async
import kotlinx.coroutines.cancelAndJoin
import kotlinx.coroutines.runBlocking
import kotlinx.coroutines.yield
import okhttp3.OkHttpClient
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test
import java.net.InetSocketAddress
import java.util.concurrent.CountDownLatch
import java.util.concurrent.TimeUnit

class HealthProbeTest {
    private fun server(body: String, delayMs: Long = 0, hit: CountDownLatch? = null): HttpServer =
        HttpServer.create(InetSocketAddress("127.0.0.1", 0), 0).apply {
            createContext("/health") { exchange ->
                hit?.countDown()
                if (delayMs > 0) Thread.sleep(delayMs)
                val bytes = body.toByteArray()
                runCatching {
                    exchange.sendResponseHeaders(200, bytes.size.toLong())
                    exchange.responseBody.use { it.write(bytes) }
                }
            }
            start()
        }

    private fun urlOf(s: HttpServer) = "http://127.0.0.1:${s.address.port}/"

    @Test
    fun aSinapsiaBackendIsRecognizedAndAnythingElseIsNot() = runBlocking {
        val sinapsia = server("""{"status": "ok", "version": "0.1.0", "llm_configured": true}""")
        val other = server("""{"hello": "world"}""")
        try {
            val http = OkHttpClient()
            assertTrue(probeHealth(http, urlOf(sinapsia)))
            assertFalse(probeHealth(http, urlOf(other)))
            assertFalse(probeHealth(http, "http://127.0.0.1:1/")) // nobody there
            assertFalse(probeHealth(http, "http://exa mple/")) // not even a URL
        } finally {
            sinapsia.stop(0)
            other.stop(0)
        }
    }

    @Test
    fun cancellingTheCallerCancelsTheRequestAtOnce() = runBlocking {
        val hit = CountDownLatch(1)
        val slow = server("""{"status": "ok", "llm_configured": true}""", delayMs = 5_000, hit = hit)
        try {
            val started = System.nanoTime()
            val job = async(start = CoroutineStart.UNDISPATCHED) { probeHealth(OkHttpClient(), urlOf(slow)) }
            assertTrue(hit.await(3, TimeUnit.SECONDS))
            yield()
            job.cancelAndJoin()
            assertTrue("the probe waited for the server", System.nanoTime() - started < 3_000_000_000L)
            assertEquals(true, job.isCancelled)
        } finally {
            slow.stop(0)
        }
    }
}
