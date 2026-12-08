package com.sinapsia.app.ui

import android.annotation.SuppressLint
import android.os.Handler
import android.os.Looper
import android.webkit.JavascriptInterface
import android.webkit.WebView
import android.webkit.WebViewClient
import androidx.compose.foundation.Canvas
import androidx.compose.foundation.background
import androidx.compose.foundation.horizontalScroll
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.isSystemInDarkTheme
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.Chat
import androidx.compose.material.icons.filled.Refresh
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.DisposableEffect
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberUpdatedState
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.graphics.PathEffect
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.graphics.toArgb
import androidx.compose.ui.unit.dp
import androidx.compose.ui.viewinterop.AndroidView
import com.google.gson.Gson
import com.sinapsia.app.data.DocumentDetail
import com.sinapsia.app.data.GraphOut
import com.sinapsia.app.data.SinapsiaRepository
import org.json.JSONObject

private data class GraphData(val graph: GraphOut, val document: DocumentDetail?)

@Composable
fun GraphScreen(
    repository: SinapsiaRepository,
    documentId: String?,
    onNode: (String) -> Unit,
    onRelation: (String) -> Unit,
    onAsk: (documentId: String?) -> Unit,
    onBack: () -> Unit,
) {
    val load = rememberLoad(repository, documentId) {
        GraphData(repository.graph(documentId), documentId?.let { repository.document(it) })
    }
    val title = (load.state.value as? Loadable.Ready)?.value?.document?.title ?: "Grafo"
    Scaffold(
        topBar = {
            SinapsiaTopBar(title, onBack) {
                IconButton(onClick = { load.reload() }) { Icon(Icons.Filled.Refresh, "Actualizar") }
                IconButton(onClick = { onAsk(documentId) }) { Icon(Icons.AutoMirrored.Filled.Chat, "Preguntar") }
            }
        },
    ) { padding ->
        LoadableContent(load, Modifier.padding(padding)) { data ->
            Column(Modifier.fillMaxSize()) {
                data.document?.let { doc ->
                    val s = doc.stats
                    Text(
                        listOfNotNull(
                            s.nodes?.let { "$it nodos" },
                            s.relations?.let { "$it relaciones" },
                            s.filtered_pct?.let { "${"%.1f".format(it)} % de fragmentos filtrados" },
                        ).joinToString(" · "),
                        style = MaterialTheme.typography.bodySmall,
                        modifier = Modifier.padding(horizontal = 16.dp, vertical = 4.dp),
                    )
                }
                Legend()
                CytoscapeView(data.graph, onNode, onRelation, Modifier.fillMaxWidth().weight(1f))
                EdgeLegend()
                Text(
                    "Toca un nodo para ver su detalle o una flecha para revisar la relación.",
                    style = MaterialTheme.typography.bodySmall,
                    modifier = Modifier.padding(horizontal = 16.dp).padding(bottom = 12.dp),
                )
            }
        }
    }
}

@Composable
private fun Legend() {
    Row(
        Modifier.fillMaxWidth().horizontalScroll(rememberScrollState()).padding(horizontal = 16.dp, vertical = 4.dp),
        horizontalArrangement = Arrangement.spacedBy(12.dp),
    ) {
        listOf("RULE", "CONDITION", "PROCESS", "EXCEPTION", "ENTITY").forEach { type ->
            Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(4.dp)) {
                Box(Modifier.size(10.dp).background(nodeColor(type), CircleShape))
                Text(TYPE_NAMES[type] ?: type, style = MaterialTheme.typography.labelSmall)
            }
        }
    }
}

/** Line samples for the review status of a relation: the status is never told by color alone (dashed, solid, faded). */
@Composable
private fun EdgeLegend() {
    Row(
        Modifier.fillMaxWidth().horizontalScroll(rememberScrollState()).padding(horizontal = 16.dp, vertical = 4.dp),
        horizontalArrangement = Arrangement.spacedBy(16.dp),
    ) {
        listOf("PROPOSED", "ACCEPTED", "REJECTED").forEach { status ->
            val color = EDGE_COLORS.getValue(status)
            Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                Canvas(Modifier.size(width = 28.dp, height = 8.dp)) {
                    drawLine(
                        color = if (status == "REJECTED") color.copy(alpha = 0.45f) else color,
                        start = Offset(0f, size.height / 2),
                        end = Offset(size.width, size.height / 2),
                        strokeWidth = if (status == "ACCEPTED") 5f else 3f,
                        pathEffect = if (status == "PROPOSED") PathEffect.dashPathEffect(floatArrayOf(8f, 6f)) else null,
                    )
                }
                Text(STATUS_NAMES.getValue(status), style = MaterialTheme.typography.labelSmall)
            }
        }
    }
}

/** Colors and Spanish names for graph.html, as JSON: Kotlin is the only place that defines them. */
private fun graphStyleJson(): String {
    fun hex(c: androidx.compose.ui.graphics.Color) = "#%06X".format(c.toArgb() and 0xFFFFFF)
    return Gson().toJson(
        mapOf(
            "nodes" to NODE_COLORS.mapValues { hex(it.value) },
            "edges" to EDGE_COLORS.mapValues { hex(it.value) },
            "names" to TYPE_NAMES,
        ),
    )
}

/** Taps arrive on a WebView thread; they are posted to the main thread before touching navigation. */
private class GraphBridge(var onNode: (String) -> Unit, var onEdge: (String) -> Unit) {
    private val main = Handler(Looper.getMainLooper())

    @JavascriptInterface
    fun onNodeTap(id: String) {
        main.post { onNode(id) }
    }

    @JavascriptInterface
    fun onEdgeTap(id: String) {
        main.post { onEdge(id) }
    }
}

@SuppressLint("SetJavaScriptEnabled")
@Composable
private fun CytoscapeView(graph: GraphOut, onNode: (String) -> Unit, onEdge: (String) -> Unit, modifier: Modifier) {
    val currentNode by rememberUpdatedState(onNode)
    val currentEdge by rememberUpdatedState(onEdge)
    val bridge = remember { GraphBridge({ currentNode(it) }, { currentEdge(it) }) }
    val json = remember(graph) { JSONObject.quote(Gson().toJson(graph)) }
    val style = remember { JSONObject.quote(graphStyleJson()) }
    val dark = isSystemInDarkTheme()
    val background = MaterialTheme.colorScheme.background.toArgb()
    val cssBackground = "\"#%06X\"".format(background and 0xFFFFFF)
    var ready by remember { mutableStateOf(false) }
    var webView by remember { mutableStateOf<WebView?>(null) }

    AndroidView(
        modifier = modifier,
        factory = { context ->
            WebView(context).apply {
                layoutParams = android.view.ViewGroup.LayoutParams(
                    android.view.ViewGroup.LayoutParams.MATCH_PARENT,
                    android.view.ViewGroup.LayoutParams.MATCH_PARENT,
                )
                setBackgroundColor(background)
                isVerticalScrollBarEnabled = false
                isHorizontalScrollBarEnabled = false
                settings.javaScriptEnabled = true
                settings.allowFileAccess = false // only file:///android_asset, which this does not block
                settings.allowContentAccess = false
                addJavascriptInterface(bridge, "Android")
                webViewClient = object : WebViewClient() {
                    override fun onPageFinished(view: WebView, url: String) {
                        ready = true
                    }
                }
                loadUrl("file:///android_asset/graph/graph.html")
                webView = this
            }
        },
    )
    LaunchedEffect(ready, json, dark) {
        if (ready) webView?.evaluateJavascript("renderGraph($json, $dark, $cssBackground, $style)", null)
    }
    DisposableEffect(Unit) { onDispose { webView?.destroy() } }
}
