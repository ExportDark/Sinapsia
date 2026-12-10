package com.sinapsia.app.ui

import android.annotation.SuppressLint
import android.os.Handler
import android.os.Looper
import android.webkit.JavascriptInterface
import android.webkit.RenderProcessGoneDetail
import android.webkit.WebView
import android.webkit.WebViewClient
import androidx.compose.animation.AnimatedVisibility
import androidx.compose.foundation.Canvas
import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.horizontalScroll
import androidx.compose.foundation.isSystemInDarkTheme
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ExperimentalLayoutApi
import androidx.compose.foundation.layout.FlowRow
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.foundation.verticalScroll
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.widthIn
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.Chat
import androidx.compose.material.icons.filled.Add
import androidx.compose.material.icons.filled.AccountTree
import androidx.compose.material.icons.filled.CenterFocusStrong
import androidx.compose.material.icons.filled.Close
import androidx.compose.material.icons.filled.ExpandLess
import androidx.compose.material.icons.filled.ExpandMore
import androidx.compose.material.icons.filled.FilterAlt
import androidx.compose.material.icons.filled.FilterAltOff
import androidx.compose.material.icons.filled.MoreVert
import androidx.compose.material.icons.filled.Remove
import androidx.compose.material.icons.filled.Search
import androidx.compose.material3.DropdownMenu
import androidx.compose.material3.DropdownMenuItem
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.FilterChip
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.ModalBottomSheet
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Slider
import androidx.compose.material3.SmallFloatingActionButton
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.material3.Button
import androidx.compose.material.icons.filled.TaskAlt
import androidx.compose.material3.BadgedBox
import androidx.compose.material3.Badge
import androidx.compose.runtime.Composable
import androidx.compose.runtime.DisposableEffect
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.key
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.produceState
import androidx.compose.runtime.rememberUpdatedState
import androidx.compose.runtime.saveable.listSaver
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.PathEffect
import androidx.compose.ui.graphics.toArgb
import androidx.compose.ui.unit.dp
import androidx.compose.ui.platform.LocalConfiguration
import androidx.compose.ui.viewinterop.AndroidView
import androidx.activity.compose.BackHandler
import androidx.lifecycle.Lifecycle
import androidx.lifecycle.LifecycleEventObserver
import androidx.lifecycle.compose.LocalLifecycleOwner
import androidx.compose.material3.SnackbarHost
import androidx.compose.material3.SnackbarHostState
import com.sinapsia.app.data.apiGson
import com.sinapsia.app.data.DocumentDetail
import com.sinapsia.app.data.DocumentSummary
import com.sinapsia.app.data.GraphOut
import com.sinapsia.app.data.ImpactOut
import com.sinapsia.app.data.SinapsiaRepository
import com.sinapsia.app.data.userMessage
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.async
import kotlinx.coroutines.coroutineScope
import kotlinx.coroutines.delay
import kotlinx.coroutines.withContext
import kotlinx.coroutines.launch
import org.json.JSONObject

private data class GraphData(val graph: GraphOut, val document: DocumentDetail?, val documents: List<DocumentSummary>)

/** Where each node was left, per document: coming back from a detail screen the graph looks the way it was. */
private val layoutCache = boundedCache<String>(12)

/** What the last visit to each graph loaded: coming back shows it at once and refreshes it in the background. */
private val graphCache = boundedCache<GraphData>(6)
private val viewportCache = boundedCache<String>(12)

/** The three caches above keep the most recently used entries only: a big graph is not kept forever. */
private fun <V> boundedCache(max: Int): MutableMap<String, V> = object : LinkedHashMap<String, V>(16, 0.75f, true) {
    override fun removeEldestEntry(eldest: MutableMap.MutableEntry<String, V>?) = size > max
}

/** The positions also live in the cache folder, so a graph that took seconds to lay out opens as it was left after
 *  the app is closed. A file that does not match the graph (other nodes) is ignored: the graph is laid out again. */
private fun layoutFile(context: android.content.Context, key: String) =
    java.io.File(java.io.File(context.cacheDir, "graph-layout"), key.filter { it.isLetterOrDigit() || it == '-' } + ".json")

private fun readLayout(context: android.content.Context, key: String): String? =
    runCatching { layoutFile(context, key).takeIf { it.exists() }?.readText() }.getOrNull()

private fun writeLayout(context: android.content.Context, key: String, positions: String) {
    runCatching {
        val file = layoutFile(context, key)
        file.parentFile?.mkdirs()
        file.writeText(positions)
    }
}

private var cachesVersion = -1

/** Another backend (or its token) is another graph: forget what the old one showed when the settings version
 *  changes (rotating the phone keeps the version, so it keeps the caches). */
fun clearGraphCachesFor(settingsVersion: Int) {
    if (settingsVersion == cachesVersion) return
    cachesVersion = settingsVersion
    layoutCache.clear()
    graphCache.clear()
    viewportCache.clear()
}

/** The filters of the graph view (they hide, never rebuild). Rejected relations are hidden by default. */
private data class GraphFilters(
    val hiddenTypes: Set<String> = emptySet(),
    val hiddenStatuses: Set<String> = setOf("REJECTED"),
    val minConfidence: Float = 0f,
    val showActors: Boolean = false,
    val hiddenDocs: Set<String> = emptySet(),
) {
    fun toJson(): String = apiGson.toJson(
        mapOf(
            "hiddenTypes" to hiddenTypes, "hiddenStatuses" to hiddenStatuses, "minConfidence" to minConfidence,
            "showActors" to showActors, "hiddenDocs" to hiddenDocs,
        ),
    )
}

private fun csv(text: Any?): Set<String> = text.toString().split(",").filter { it.isNotEmpty() }.toSet()

private val FiltersSaver = listSaver<GraphFilters, Any>(
    save = { listOf(it.hiddenTypes.joinToString(","), it.hiddenStatuses.joinToString(","), it.minConfidence, it.showActors, it.hiddenDocs.joinToString(",")) },
    restore = { GraphFilters(csv(it[0]), csv(it[1]), it[2] as Float, it[3] as Boolean, csv(it[4])) },
)

/** {nodeId: distance} of everything an impact answer reaches, the nearest distance when a node is in both lists. */
internal fun impactMap(impact: ImpactOut): Map<String, Int> {
    val map = mutableMapOf<String, Int>()
    for (r in impact.dependents + impact.affected) map[r.id] = minOf(map[r.id] ?: Int.MAX_VALUE, r.distance)
    return map
}

private sealed interface Selection {
    data class Node(val id: String) : Selection
    data class Edge(val id: String) : Selection
}

private data class ImpactView(val rootId: String, val rootName: String, val dependents: Int, val affected: Int)

private val NODE_TYPES = listOf("RULE", "CONDITION", "PROCESS", "EXCEPTION", "ENTITY")

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun GraphScreen(
    repository: SinapsiaRepository,
    documentId: String?,
    onNode: (String) -> Unit,
    onRelation: (String) -> Unit,
    onAsk: (documentId: String?) -> Unit,
    onReview: (documentId: String?) -> Unit,
    onBack: (() -> Unit)?,
    focusNodeId: String? = null, // "Ver en el grafo": this node is selected and centered when the graph appears
) {
    val dataKey = "${System.identityHashCode(repository)}|${documentId ?: "all"}"
    val load = rememberLoad(repository, documentId, cached = graphCache[dataKey]) {
        // the three requests go out together: the screen waits for the slowest, not for the sum
        coroutineScope {
            val graph = async { repository.graph(documentId) }
            val document = async { documentId?.let { repository.document(it) } }
            val documents = async {
                if (documentId == null) runCatching { repository.documents() }.getOrDefault(emptyList()) else emptyList()
            }
            GraphData(graph.await(), document.await(), documents.await())
        }.also { graphCache[dataKey] = it }
    }
    val data = (load.state.value as? Loadable.Ready)?.value
    val title = if (documentId == null) "Grafo completo" else data?.document?.title ?: "Grafo"
    var filters by rememberSaveable(stateSaver = FiltersSaver) { mutableStateOf(GraphFilters()) }
    var showFilters by rememberSaveable { mutableStateOf(false) }
    var searching by rememberSaveable { mutableStateOf(false) }
    var query by rememberSaveable { mutableStateOf("") }
    var menu by remember { mutableStateOf(false) }
    var listMode by rememberSaveable { mutableStateOf(false) } // the graph as a list, for a screen reader
    var listQuery by rememberSaveable { mutableStateOf("") }
    val snackbar = remember { SnackbarHostState() }
    LaunchedEffect(load.refreshError.value) {
        load.refreshError.value?.let { snackbar.showSnackbar("No se pudo actualizar: $it") }
    }
    // Back closes the search first (it hides the keyboard and the highlight), and only then leaves the graph
    BackHandler(enabled = searching) { searching = false; query = "" }
    val proposed = data?.graph?.elements?.edges?.count { it.data.status == "PROPOSED" } ?: 0

    Scaffold(
        topBar = {
            SinapsiaTopBar(title, onBack) {
                if (!listMode) IconButton(onClick = { searching = !searching; if (!searching) query = "" }) {
                    Icon(if (searching) Icons.Filled.Close else Icons.Filled.Search, if (searching) "Cerrar la búsqueda" else "Buscar un nodo")
                }
                if (proposed > 0) {
                    // the review is the main thing to do with a fresh graph: not hidden in the menu
                    IconButton(onClick = { onReview(documentId) }) {
                        BadgedBox(badge = { Badge { Text(if (proposed > 99) "99+" else "$proposed") } }) {
                            Icon(Icons.Filled.TaskAlt, plural(proposed, "propuesta", "propuestas").let { "Revisar $it" })
                        }
                    }
                }
                IconButton(onClick = { showFilters = !showFilters }) {
                    val active = filters != GraphFilters()
                    Icon(
                        if (active) Icons.Filled.FilterAltOff else Icons.Filled.FilterAlt,
                        if (active) "Filtros del grafo (hay filtros activos)" else "Filtros del grafo",
                    )
                }
                Box {
                    IconButton(onClick = { menu = true }) { Icon(Icons.Filled.MoreVert, "Más opciones") }
                    DropdownMenu(expanded = menu, onDismissRequest = { menu = false }) {
                        DropdownMenuItem(text = { Text("Actualizar") }, onClick = { menu = false; load.reload() })
                        DropdownMenuItem(
                            text = { Text(if (listMode) "Ver como grafo" else "Ver como lista") },
                            onClick = { menu = false; listMode = !listMode },
                        )
                        DropdownMenuItem(
                            text = { Text(if (proposed > 0) "Revisar propuestas ($proposed)" else "Revisar propuestas") },
                            enabled = proposed > 0,
                            onClick = { menu = false; onReview(documentId) },
                        )
                        DropdownMenuItem(
                            text = { Text(if (documentId != null) "Preguntar sobre este documento" else "Preguntar") },
                            leadingIcon = { Icon(Icons.AutoMirrored.Filled.Chat, null) },
                            onClick = { menu = false; onAsk(documentId) },
                        )
                    }
                }
            }
        },
        snackbarHost = { SnackbarHost(snackbar) },
    ) { padding ->
        LoadableContent(load, Modifier.padding(padding)) { loaded ->
            if (listMode) {
                GraphList(loaded.graph, filters.hiddenTypes, listQuery, { listQuery = it }, onNode)
            } else {
                GraphBody(
                    repository, documentId, loaded, filters, { filters = it }, showFilters, searching, query, { query = it },
                    onNode, onRelation, focusNodeId,
                )
            }
        }
    }
}

@OptIn(ExperimentalMaterial3Api::class, ExperimentalLayoutApi::class)
@SuppressLint("SetJavaScriptEnabled")
@Composable
private fun GraphBody(
    repository: SinapsiaRepository,
    documentId: String?,
    data: GraphData,
    filters: GraphFilters,
    onFilters: (GraphFilters) -> Unit,
    showFilters: Boolean,
    searching: Boolean,
    query: String,
    onQuery: (String) -> Unit,
    onNode: (String) -> Unit,
    onRelation: (String) -> Unit,
    focusNodeId: String?,
) {
    val compact = LocalConfiguration.current.screenHeightDp < 480
    val scope = rememberCoroutineScope()
    val cacheKey = documentId ?: "all"
    val appContext = androidx.compose.ui.platform.LocalContext.current.applicationContext
    val graph = data.graph
    val elements = graph.elements
    var web by remember { mutableStateOf<WebView?>(null) }
    var ready by remember { mutableStateOf(false) }
    var selection by remember { mutableStateOf<Selection?>(null) }
    var visible by remember { mutableStateOf<Pair<Int, Int>?>(null) }
    var matches by remember { mutableStateOf<Int?>(null) }
    var impact by remember { mutableStateOf<ImpactView?>(null) }
    var impactError by remember { mutableStateOf<String?>(null) }
    var statsOpen by remember { mutableStateOf(false) }
    var webEpoch by remember { mutableIntStateOf(0) } // a new WebView after its render process died
    val lifecycleOwner = LocalLifecycleOwner.current
    DisposableEffect(lifecycleOwner, web) {
        // a hidden graph must not keep running JavaScript and animations in the background
        val observer = LifecycleEventObserver { _, event ->
            when (event) {
                Lifecycle.Event.ON_PAUSE -> web?.onPause()
                Lifecycle.Event.ON_RESUME -> web?.onResume()
                else -> {}
            }
        }
        lifecycleOwner.lifecycle.addObserver(observer)
        onDispose { lifecycleOwner.lifecycle.removeObserver(observer) }
    }

    val currentNode by rememberUpdatedState(onNode)
    val bridge = remember {
        GraphBridge(
            onNode = { selection = Selection.Node(it); impact = null },
            onEdge = { selection = Selection.Edge(it); impact = null },
            onBackground = { selection = null },
            onLayout = {
                layoutCache[cacheKey] = it
                scope.launch(Dispatchers.IO) { writeLayout(appContext, cacheKey, it) }
            },
            onViewport = { viewportCache[cacheKey] = it },
            onVisible = { n, e -> visible = n to e },
            onSearch = { matches = it },
        )
    }
    fun js(code: String) { web?.evaluateJavascript(code, null) }
    fun quote(text: String?) = if (text == null) "null" else JSONObject.quote(text)

    val dark = isSystemInDarkTheme()
    val colors = MaterialTheme.colorScheme
    val themeJson = remember(dark, colors) {
        fun hex(c: Color) = "#%06X".format(c.toArgb() and 0xFFFFFF)
        JSONObject.quote(
            apiGson.toJson(
                mapOf(
                    "nodes" to NODE_COLORS.mapValues { hex(it.value) },
                    "edges" to EDGE_COLORS.mapValues { hex(it.value) },
                    "names" to TYPE_NAMES,
                    "text" to hex(colors.onBackground),
                    "background" to hex(colors.background),
                    "accent" to hex(colors.tertiary),
                ),
            ),
        )
    }
    val labels = remember(graph) { elements.nodes.associate { it.data.id to it.data.label } }
    // serializing a big graph takes a while: not on the main thread (the screen shows the spinner meanwhile)
    val graphJsonState by produceState<String?>(null, graph) {
        value = withContext(Dispatchers.Default) { JSONObject.quote(apiGson.toJson(graph)) }
    }
    val graphJson = graphJsonState
    val background = colors.background.toArgb()

    // the saved positions are read first (from disk, once), and only then does anything talk to the page: the effects
    // below must run after setGraph, in this order
    val layoutLoaded by produceState(layoutCache[cacheKey] != null, cacheKey) {
        if (layoutCache[cacheKey] == null) {
            withContext(Dispatchers.IO) { readLayout(appContext, cacheKey) }?.let { layoutCache[cacheKey] = it }
        }
        value = true
    }
    val go = ready && layoutLoaded
    LaunchedEffect(go, graphJson) {
        if (go && graphJson != null) js("setGraph($graphJson, ${quote(layoutCache[cacheKey])}, ${quote(viewportCache[cacheKey])}, $themeJson)")
    }
    LaunchedEffect(go, graphJson, filters) {
        if (go && graphJson != null) js("applyFilters(${quote(filters.toJson())})")
    }
    var focusedOnce by rememberSaveable(focusNodeId) { mutableStateOf(false) } // not again after rotating or coming back
    LaunchedEffect(go, graphJson, focusNodeId) {
        if (go && graphJson != null && focusNodeId != null && !focusedOnce && focusNodeId in labels) {
            js("focusNode(${quote(focusNodeId)})")
            selection = Selection.Node(focusNodeId)
            focusedOnce = true
        }
    }
    LaunchedEffect(go, graphJson, query, searching) {
        if (!go || graphJson == null) return@LaunchedEffect
        if (query.isNotBlank()) delay(250)
        js("search(${quote(if (searching) query else "")})")
    }
    DisposableEffect(Unit) { onDispose { web?.destroy() } }

    val actorLinks = elements.edges.count { it.data.type == "INVOLVES" }
    val statusCounts = elements.edges.groupingBy { it.data.status }.eachCount()

    Column(Modifier.fillMaxSize()) {
        if (searching) {
            OutlinedTextField(
                query, onQuery, label = { Text("Buscar un nodo por nombre") }, singleLine = true,
                supportingText = { matches?.let { if (query.isNotBlank()) Text(if (it == 0) "Sin coincidencias" else plural(it, "coincidencia", "coincidencias")) } },
                modifier = Modifier.fillMaxWidth().padding(horizontal = 16.dp, vertical = 4.dp),
            )
        }
        // on a low screen (phone on its side) the counts and the hint go away: the graph needs the height
        if (!compact) Stats(data, statsOpen) { statsOpen = !statsOpen }
        TypeLegend(filters, onFilters)
        AnimatedVisibility(showFilters) {
            FiltersPanel(filters, onFilters, data, actorLinks, statusCounts)
        }
        impact?.let { view ->
            Surface(color = MaterialTheme.colorScheme.tertiaryContainer, contentColor = MaterialTheme.colorScheme.onTertiaryContainer) {
                Row(Modifier.fillMaxWidth().padding(start = 16.dp, end = 4.dp), verticalAlignment = Alignment.CenterVertically) {
                    Text(
                        "Impacto de «${view.rootName}»: ${view.dependents} dependen de él · ${view.affected} se ven afectados",
                        style = MaterialTheme.typography.bodySmall,
                        modifier = Modifier.weight(1f).padding(vertical = 8.dp),
                    )
                    TextButton(onClick = { js("clearSelection()"); impact = null }) { Text("Limpiar") }
                }
            }
        }
        impactError?.let { message ->
            Row(Modifier.padding(start = 16.dp, end = 4.dp), verticalAlignment = Alignment.CenterVertically) {
                Text(message, color = MaterialTheme.colorScheme.error, modifier = Modifier.weight(1f))
                TextButton(onClick = { impactError = null }) { Text("Cerrar") }
            }
        }

        Box(Modifier.fillMaxWidth().weight(1f)) {
            key(webEpoch) { AndroidView(
                modifier = Modifier.fillMaxSize(),
                onRelease = { view -> view.destroy() }, // otherwise every visit to the graph leaves a WebView in memory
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

                            override fun onRenderProcessGone(view: WebView, detail: RenderProcessGoneDetail): Boolean {
                                ready = false
                                web = null
                                webEpoch++ // the page is rebuilt; the effects below send the graph again when it is ready
                                return true
                            }
                        }
                        loadUrl("file:///android_asset/graph/graph.html")
                        web = this
                    }
                },
            ) }
            val noNodes = elements.nodes.isEmpty()
            if (noNodes) {
                Surface(Modifier.fillMaxSize(), color = MaterialTheme.colorScheme.background) {
                    EmptyState(
                        Icons.Filled.AccountTree,
                        if (documentId != null) "Este documento todavía no tiene nodos" else "Todavía no hay nodos",
                        "Procesa un documento y aquí aparecerán sus reglas, condiciones y procesos.",
                    )
                }
            } else if (ready && visible?.first == 0) {
                Surface(Modifier.fillMaxSize(), color = MaterialTheme.colorScheme.background) {
                    Column(horizontalAlignment = Alignment.CenterHorizontally, verticalArrangement = Arrangement.Center) {
                        EmptyState(
                            Icons.Filled.FilterAltOff,
                            "Los filtros ocultan todo",
                            "Hay ${elements.nodes.size} nodos, pero ninguno cumple los filtros activos.",
                            Modifier.weight(1f, fill = false),
                        )
                        Button(onClick = { onFilters(GraphFilters(hiddenStatuses = emptySet(), showActors = true)) }, modifier = Modifier.padding(bottom = 24.dp)) {
                            Text("Quitar los filtros")
                        }
                    }
                }
            } else {
                Column(Modifier.align(Alignment.BottomEnd).padding(12.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                    SmallFloatingActionButton(onClick = { js("zoomBy(1.4)") }) { Icon(Icons.Filled.Add, "Acercar") }
                    SmallFloatingActionButton(onClick = { js("zoomBy(0.7)") }) { Icon(Icons.Filled.Remove, "Alejar") }
                    SmallFloatingActionButton(onClick = { js("fit()") }) { Icon(Icons.Filled.CenterFocusStrong, "Ver todo el grafo") }
                }
            }
        }
        EdgeLegend()
        if (!compact) Text(
            "Toca un nodo o una flecha para ver su resumen; pellizca para acercar.",
            style = MaterialTheme.typography.bodySmall,
            modifier = Modifier.padding(horizontal = 16.dp).padding(bottom = 8.dp),
        )
    }

    selection?.let { current ->
        ModalBottomSheet(onDismissRequest = { selection = null; js("clearSelection()") }) {
            when (current) {
                is Selection.Node -> NodeSheet(
                    repository, current.id, labels,
                    degree = elements.edges.count { it.data.source == current.id || it.data.target == current.id },
                    onDetail = { selection = null; currentNode(current.id) },
                    onImpact = { name ->
                        selection = null
                        scope.launch {
                            try {
                                val result = repository.impact(current.id, 2, "both")
                                impactError = null
                                impact = ImpactView(current.id, name, result.dependents.size, result.affected.size)
                                js("highlightImpact(${quote(current.id)}, ${quote(apiGson.toJson(impactMap(result)))})")
                            } catch (e: Exception) {
                                if (e is kotlinx.coroutines.CancellationException) throw e
                                impactError = userMessage(e)
                            }
                        }
                    },
                )
                is Selection.Edge -> {
                    val edge = elements.edges.firstOrNull { it.data.id == current.id }?.data
                    if (edge != null) {
                        EdgeSheet(edge.source, edge.target, edge.type, edge.status, edge.confidence, labels) {
                            selection = null
                            onRelation(edge.id)
                        }
                    }
                }
            }
        }
    }
}

@Composable
private fun NodeSheet(
    repository: SinapsiaRepository,
    nodeId: String,
    labels: Map<String, String>,
    degree: Int,
    onDetail: () -> Unit,
    onImpact: (String) -> Unit,
) {
    val load = rememberLoad(repository, nodeId) { repository.node(nodeId) }
    Column(Modifier.fillMaxWidth().padding(horizontal = 24.dp).padding(bottom = 24.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
        when (val state = load.state.value) {
            Loadable.Loading -> Text(labels[nodeId] ?: "Cargando…", style = MaterialTheme.typography.titleLarge)
            is Loadable.Failed -> {
                Text(labels[nodeId] ?: nodeId, style = MaterialTheme.typography.titleLarge)
                Text(state.message, color = MaterialTheme.colorScheme.error)
            }
            is Loadable.Ready -> {
                val node = state.value
                TypeChip(node.type)
                Text(node.name, style = MaterialTheme.typography.titleLarge)
                if (node.description.isNotBlank()) Text(node.description, maxLines = 5, overflow = TextOverflow.Ellipsis)
                Text("${plural(degree, "relación", "relaciones")} en el grafo · ${plural(node.evidences.size, "evidencia", "evidencias")}", style = MaterialTheme.typography.bodySmall)
            }
        }
        Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
            Button(onClick = onDetail) { Text("Ver detalle") }
            OutlinedButton(onClick = { onImpact(labels[nodeId] ?: "") }) { Text("Ver impacto") }
        }
    }
}

@Composable
private fun EdgeSheet(
    source: String,
    target: String,
    type: String,
    status: String,
    confidence: Double,
    labels: Map<String, String>,
    onOpen: () -> Unit,
) {
    Column(Modifier.fillMaxWidth().padding(horizontal = 24.dp).padding(bottom = 24.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
        Text(labels[source] ?: source, style = MaterialTheme.typography.bodyLarge)
        Text("↓ ${TYPE_NAMES[type] ?: type}", style = MaterialTheme.typography.titleMedium, color = MaterialTheme.colorScheme.primary)
        Text(labels[target] ?: target, style = MaterialTheme.typography.bodyLarge)
        ConfidenceBar(confidence)
        Text("Estado: ${STATUS_NAMES[status] ?: status}", style = MaterialTheme.typography.labelMedium)
        Button(onClick = onOpen) { Text("Ver relación y evidencia") }
    }
}

/** Nodes, relations and, for one document, what the classifier filtered; tap for the rest. */
@Composable
private fun Stats(data: GraphData, open: Boolean, onToggle: () -> Unit) {
    val s = data.document?.stats
    val summary = if (s != null) {
        listOfNotNull(s.nodes?.let { plural(it, "nodo", "nodos") }, s.relations?.let { plural(it, "relación", "relaciones") }, s.filtered_pct?.let { "${formatCount(it)} % de fragmentos filtrados" })
    } else {
        listOf(plural(data.graph.elements.nodes.size, "nodo", "nodos"), plural(data.graph.elements.edges.size, "relación", "relaciones"))
    }.joinToString(" · ")
    Column(Modifier.fillMaxWidth().clickable(onClick = onToggle).padding(horizontal = 16.dp, vertical = 4.dp)) {
        Row(verticalAlignment = Alignment.CenterVertically) {
            Text(summary, style = MaterialTheme.typography.bodySmall, modifier = Modifier.weight(1f))
            if (s != null) Icon(if (open) Icons.Filled.ExpandLess else Icons.Filled.ExpandMore, if (open) "Ocultar estadísticas" else "Ver estadísticas", modifier = Modifier.size(20.dp))
        }
        if (open && s != null) {
            statLines(s).forEach { (label, value) ->
                Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
                    Text(label, style = MaterialTheme.typography.bodySmall)
                    Text(value, style = MaterialTheme.typography.labelMedium)
                }
            }
        }
    }
}

/** The node colors, as filters: tap a type to hide it or show it again. */
@Composable
private fun TypeLegend(filters: GraphFilters, onFilters: (GraphFilters) -> Unit) {
    Row(
        Modifier.fillMaxWidth().horizontalScroll(rememberScrollState()).padding(horizontal = 16.dp),
        horizontalArrangement = Arrangement.spacedBy(8.dp),
    ) {
        NODE_TYPES.forEach { type ->
            FilterChip(
                selected = type !in filters.hiddenTypes,
                onClick = {
                    onFilters(filters.copy(hiddenTypes = if (type in filters.hiddenTypes) filters.hiddenTypes - type else filters.hiddenTypes + type))
                },
                label = { Text(TYPE_NAMES[type] ?: type) },
                leadingIcon = { Box(Modifier.size(10.dp).background(nodeColor(type), CircleShape)) },
            )
        }
    }
}

@OptIn(ExperimentalLayoutApi::class)
@Composable
private fun FiltersPanel(
    filters: GraphFilters,
    onFilters: (GraphFilters) -> Unit,
    data: GraphData,
    actorLinks: Int,
    statusCounts: Map<String, Int>,
) {
    // it scrolls inside a limited height: with many documents (or in landscape) it must not push the graph off the screen
    Column(
        Modifier.fillMaxWidth().heightIn(max = 280.dp).verticalScroll(rememberScrollState()).padding(horizontal = 16.dp, vertical = 4.dp),
        verticalArrangement = Arrangement.spacedBy(4.dp),
    ) {
        Text("Relaciones por estado", style = MaterialTheme.typography.labelMedium)
        FlowRow(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
            listOf("PROPOSED", "ACCEPTED", "REJECTED").forEach { status ->
                FilterChip(
                    selected = status !in filters.hiddenStatuses,
                    onClick = {
                        onFilters(filters.copy(hiddenStatuses = if (status in filters.hiddenStatuses) filters.hiddenStatuses - status else filters.hiddenStatuses + status))
                    },
                    label = { Text("${STATUS_NAMES[status]} (${statusCounts[status] ?: 0})") },
                )
            }
            if (actorLinks > 0) {
                // most relations of a procedure are "who takes part" (INVOLVES): hidden by default so the structure
                // (steps, requirements, limits) is what one sees first
                FilterChip(
                    selected = filters.showActors,
                    onClick = { onFilters(filters.copy(showActors = !filters.showActors)) },
                    label = { Text("Ver también actores ($actorLinks)") },
                )
            }
        }
        Text("Confianza mínima: ${(filters.minConfidence * 100).toInt()} %", style = MaterialTheme.typography.labelMedium)
        Slider(filters.minConfidence, { onFilters(filters.copy(minConfidence = it)) }, valueRange = 0f..1f, steps = 19)
        if (data.documents.size > 1) {
            Text("Documentos", style = MaterialTheme.typography.labelMedium)
            FlowRow(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                data.documents.forEach { doc ->
                    FilterChip(
                        selected = doc.id !in filters.hiddenDocs,
                        onClick = { onFilters(filters.copy(hiddenDocs = if (doc.id in filters.hiddenDocs) filters.hiddenDocs - doc.id else filters.hiddenDocs + doc.id)) },
                        label = { Text(doc.title, maxLines = 1, overflow = TextOverflow.Ellipsis, modifier = Modifier.widthIn(max = 200.dp)) },
                    )
                }
            }
        }
        if (filters != GraphFilters()) TextButton(onClick = { onFilters(GraphFilters()) }) { Text("Restablecer los filtros") }
        HorizontalDivider()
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

/** What the page tells Kotlin; calls arrive on a WebView thread and are posted to the main thread first. */
private class GraphBridge(
    private val onNode: (String) -> Unit,
    private val onEdge: (String) -> Unit,
    private val onBackground: () -> Unit,
    private val onLayout: (String) -> Unit,
    private val onViewport: (String) -> Unit,
    private val onVisible: (Int, Int) -> Unit,
    private val onSearch: (Int) -> Unit,
) {
    private val main = Handler(Looper.getMainLooper())

    @JavascriptInterface fun onNodeTap(id: String) { main.post { onNode(id) } }

    @JavascriptInterface fun onEdgeTap(id: String) { main.post { onEdge(id) } }

    @JavascriptInterface fun onBackgroundTap() { main.post { onBackground() } }

    @JavascriptInterface fun onLayoutDone(positions: String) { main.post { onLayout(positions) } }

    @JavascriptInterface fun onViewport(json: String) { main.post { onViewport(json) } }

    @JavascriptInterface fun onVisible(nodes: Int, edges: Int) { main.post { onVisible(nodes, edges) } }

    @JavascriptInterface fun onSearch(count: Int) { main.post { onSearch(count) } }
}
