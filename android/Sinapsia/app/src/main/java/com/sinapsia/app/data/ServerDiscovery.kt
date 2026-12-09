package com.sinapsia.app.data

import android.content.Context
import android.net.ConnectivityManager
import android.net.NetworkCapabilities
import com.google.gson.JsonParser
import kotlinx.coroutines.CompletableDeferred
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.coroutineScope
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext
import okhttp3.Dispatcher
import okhttp3.OkHttpClient
import okhttp3.Request
import java.net.Inet4Address
import java.util.concurrent.TimeUnit
import java.util.concurrent.atomic.AtomicInteger

/** The Windows hotspot ("Mobile hotspot") always gives the PC this address. */
const val HOTSPOT_PC_HOST = "192.168.137.1"
const val BACKEND_PORT = 8000

/**
 * Finds the backend on the PC. Order: the saved URL, the active network's gateway (the PC when the phone joined its
 * hotspot), the emulator's host alias, the Windows hotspot address, and last a sweep of the phone's /24 subnet
 * (same Wi-Fi). A host counts only if `GET /health` answers like Sinapsia.
 */
class ServerDiscovery(private val context: Context, private val timeoutMs: Long = 700) {
    private val client = OkHttpClient.Builder()
        .connectTimeout(timeoutMs, TimeUnit.MILLISECONDS)
        .readTimeout(timeoutMs * 2, TimeUnit.MILLISECONDS)
        .dispatcher(Dispatcher().apply { maxRequests = 128; maxRequestsPerHost = 128 })
        .build()

    /** Whether the backend answers at [baseUrl]. */
    suspend fun isReachable(baseUrl: String): Boolean = withContext(Dispatchers.IO) { probe(normalizeBaseUrl(baseUrl)) }

    /** The first reachable base URL (like `http://192.168.1.70:8000/`), or null. */
    suspend fun find(savedUrl: String): String? {
        val network = localNetwork()
        for (host in priorityHosts(network.gateway)) {
            val url = if (host == null) normalizeBaseUrl(savedUrl) else "http://$host:$BACKEND_PORT/"
            if (isReachable(url)) return url
        }
        val tried = priorityHosts(network.gateway).filterNotNull().toSet()
        return sweep(subnetHosts(network.phoneIp).filter { it !in tried })
    }

    private fun probe(url: String): Boolean = try {
        client.newCall(Request.Builder().url(url + "health").build()).execute().use { response ->
            response.isSuccessful && looksLikeSinapsia(response.body?.string().orEmpty())
        }
    } catch (_: Exception) {
        false
    }

    private suspend fun sweep(hosts: List<String>): String? {
        if (hosts.isEmpty()) return null
        return coroutineScope {
            val found = CompletableDeferred<String?>()
            val remaining = AtomicInteger(hosts.size)
            val jobs = hosts.map { host ->
                launch(Dispatchers.IO) {
                    val url = "http://$host:$BACKEND_PORT/"
                    if (probe(url)) found.complete(url)
                    if (remaining.decrementAndGet() == 0) found.complete(null)
                }
            }
            val result = found.await()
            jobs.forEach { it.cancel() }
            result
        }
    }

    private class LocalNetwork(val gateway: String?, val phoneIp: String?)

    private fun localNetwork(): LocalNetwork {
        val manager = context.getSystemService(Context.CONNECTIVITY_SERVICE) as ConnectivityManager
        val network = manager.activeNetwork ?: return LocalNetwork(null, null)
        val capabilities = manager.getNetworkCapabilities(network)
        val props = manager.getLinkProperties(network) ?: return LocalNetwork(null, null)
        val gateway = props.routes.firstOrNull { it.isDefaultRoute && it.gateway is Inet4Address }?.gateway?.hostAddress
        // Mobile data has no LAN to sweep.
        val onLan = capabilities?.hasTransport(NetworkCapabilities.TRANSPORT_CELLULAR) != true
        val phoneIp = if (onLan) props.linkAddresses.map { it.address }.filterIsInstance<Inet4Address>().firstOrNull()?.hostAddress else null
        return LocalNetwork(gateway, phoneIp)
    }
}

/** Hosts to try before sweeping; `null` stands for the saved URL. */
internal fun priorityHosts(gateway: String?): List<String?> = buildList<String?> {
    add(null)
    if (gateway != null) add(gateway)
    add("10.0.2.2")
    add(HOTSPOT_PC_HOST)
}.distinct()

/** The other 253 hosts of the phone's /24 subnet, or none when the phone has no IPv4 address. */
internal fun subnetHosts(phoneIp: String?): List<String> {
    val parts = phoneIp?.split(".") ?: return emptyList()
    if (parts.size != 4) return emptyList()
    val prefix = parts.take(3).joinToString(".")
    return (1..254).map { "$prefix.$it" }.filter { it != phoneIp }
}

/** The body of GET /health: {"status": "ok", "version": ..., "llm_configured": ...}. */
internal fun looksLikeSinapsia(body: String): Boolean = try {
    val json = JsonParser.parseString(body).asJsonObject
    json.get("status")?.asString == "ok" && json.has("llm_configured")
} catch (_: Exception) {
    false
}
