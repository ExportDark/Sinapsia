package com.sinapsia.app.ui

import android.net.ConnectivityManager
import android.net.Network
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.WindowInsets
import androidx.compose.foundation.layout.consumeWindowInsets
import androidx.compose.foundation.layout.padding
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.Chat
import androidx.compose.material.icons.filled.AccountTree
import androidx.compose.material.icons.filled.Description
import androidx.compose.material.icons.filled.Settings
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.Icon
import androidx.compose.material3.NavigationBar
import androidx.compose.ui.platform.LocalConfiguration
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.Row
import androidx.compose.material3.NavigationRailItem
import androidx.compose.material3.NavigationRail
import androidx.compose.material3.NavigationBarItem
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.DisposableEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.platform.LocalContext
import androidx.navigation.NavBackStackEntry
import androidx.navigation.NavType
import androidx.navigation.compose.NavHost
import androidx.navigation.compose.composable
import androidx.navigation.compose.currentBackStackEntryAsState
import androidx.navigation.compose.rememberNavController
import androidx.navigation.NavGraph.Companion.findStartDestination
import androidx.navigation.navArgument
import com.sinapsia.app.AppContainer
import com.sinapsia.app.data.AppMode
import androidx.compose.runtime.LaunchedEffect
import com.sinapsia.app.data.userMessage
import com.sinapsia.app.data.readPdf
import com.sinapsia.app.data.SharedItem
import android.widget.Toast
import com.sinapsia.app.data.ServerDiscovery
import kotlinx.coroutines.delay
import kotlinx.coroutines.launch

private class Tab(val route: String, val label: String, val icon: ImageVector, val matches: (NavBackStackEntry) -> Boolean)

private val TABS = listOf(
    Tab("documents", "Documentos", Icons.Filled.Description) { it.destination.route == "documents" },
    Tab("graph", "Grafo", Icons.Filled.AccountTree) {
        it.destination.route?.startsWith("graph") == true && it.arguments?.getString("documentId") == null
    },
    Tab("ask", "Preguntas", Icons.AutoMirrored.Filled.Chat) {
        it.destination.route?.startsWith("ask") == true && it.arguments?.getString("documentId") == null
    },
    Tab("settings", "Ajustes", Icons.Filled.Settings) { it.destination.route == "settings" },
)

/** Screens of DECISIONS §10: Documentos, Procesamiento, Grafo, Detalle, Preguntas, Revisión (+ Ajustes). */
@Composable
fun SinapsiaApp(container: AppContainer) {
    val nav = rememberNavController()
    val context = LocalContext.current
    val scope = rememberCoroutineScope()
    var settingsVersion by rememberSaveable { mutableIntStateOf(0) } // a new repository after saving the settings
    val repository = remember(settingsVersion) { clearGraphCachesFor(settingsVersion); container.repository() }
    val serverMode = container.settings.mode == AppMode.SERVER
    val discovery = remember { ServerDiscovery(context) }

    // A PDF or text shared from another app: it is sent right away and the progress screen opens.
    // Anyone can "share" to Sinapsia, so nothing is sent before the person confirms.
    val shared = container.shares.item
    shared?.let { item ->
        val what = when (item) {
            is SharedItem.Pdf -> "un PDF"
            is SharedItem.Text -> "un texto de ${item.text.length} caracteres"
        }
        AlertDialog(
            onDismissRequest = { container.shares.take() },
            title = { Text("¿Enviar a Sinapsia?") },
            text = { Text("Otra app compartió $what. Se subirá al backend para convertirlo en un grafo.") },
            confirmButton = {
                TextButton(onClick = {
                    container.shares.take()
                    // in the app scope: turning the phone or changing the theme must not cancel the upload
                    container.appScope.launch {
                        try {
                            Toast.makeText(context, "Enviando a Sinapsia…", Toast.LENGTH_SHORT).show()
                            val accepted = when (item) {
                                is SharedItem.Pdf -> readPdf(context, item.uri).let { (name, bytes) -> repository.uploadPdf(name, bytes, null) }
                                is SharedItem.Text -> repository.uploadText(item.title, item.text)
                            }
                            container.shares.jobToOpen = accepted.job_id
                        } catch (e: Exception) {
                            if (e is kotlinx.coroutines.CancellationException) throw e
                            Toast.makeText(context, userMessage(e), Toast.LENGTH_LONG).show()
                        }
                    }
                }) { Text("Enviar") }
            },
            dismissButton = { TextButton(onClick = { container.shares.take() }) { Text("Cancelar") } },
        )
    }
    val jobToOpen = container.shares.jobToOpen
    LaunchedEffect(jobToOpen) {
        if (jobToOpen != null) {
            container.shares.jobToOpen = null
            nav.navigate("job/$jobToOpen")
        }
    }

    // Is the backend on the PC answering? Checked again when the network changes.
    var recheck by remember { mutableIntStateOf(0) }
    var searchingServer by remember { mutableStateOf(false) }
    DisposableEffect(serverMode) {
        val manager = context.getSystemService(ConnectivityManager::class.java)
        val callback = object : ConnectivityManager.NetworkCallback() {
            override fun onAvailable(network: Network) { recheck++ }
            override fun onLost(network: Network) { recheck++ }
        }
        if (serverMode) runCatching { manager.registerDefaultNetworkCallback(callback) }
        onDispose { runCatching { manager.unregisterNetworkCallback(callback) } }
    }
    var connection by remember { mutableStateOf(if (serverMode) Connection.Checking else Connection.Demo) }
    RepeatWhenResumed(serverMode, settingsVersion, recheck) { // not while the app is in the background
        if (!serverMode) {
            connection = Connection.Demo
            return@RepeatWhenResumed
        }
        while (true) {
            var up = discovery.isReachable(container.settings.baseUrl)
            if (!up && connection == Connection.Online) {
                delay(2_000) // one failed check is not an outage: look again before showing the banner
                up = discovery.isReachable(container.settings.baseUrl)
            }
            connection = if (up) Connection.Online else Connection.Offline
            delay(if (up) 20_000 else 5_000)
        }
    }

    fun openTab(tab: Tab) = nav.navigate(tab.route) {
        popUpTo(nav.graph.findStartDestination().id) { saveState = true }
        launchSingleTop = true
        restoreState = true
    }

    val entry by nav.currentBackStackEntryAsState()
    val currentTab = entry?.let { e -> TABS.firstOrNull { it.matches(e) } }

    // wide screens (a phone on its side, a tablet): the tabs go on the left, so the content keeps its height
    val wide = LocalConfiguration.current.screenWidthDp >= 600
    Scaffold(
        contentWindowInsets = WindowInsets(0),
        bottomBar = {
            if (currentTab != null && !wide) {
                NavigationBar {
                    TABS.forEach { tab ->
                        NavigationBarItem(
                            selected = tab == currentTab,
                            onClick = { if (tab != currentTab) openTab(tab) },
                            icon = { Icon(tab.icon, contentDescription = null) },
                            label = { Text(tab.label) },
                        )
                    }
                }
            }
        },
    ) { inner ->
        val barOnly = PaddingValues(bottom = inner.calculateBottomPadding())
        Row(Modifier.fillMaxSize()) {
        if (currentTab != null && wide) {
            NavigationRail {
                Spacer(Modifier.weight(1f))
                TABS.forEach { tab ->
                    NavigationRailItem(
                        selected = tab == currentTab,
                        onClick = { if (tab != currentTab) openTab(tab) },
                        icon = { Icon(tab.icon, contentDescription = null) },
                        label = { Text(tab.label) },
                    )
                }
                Spacer(Modifier.weight(1f))
            }
        }
        NavHost(
            nav,
            startDestination = "documents",
            modifier = Modifier.weight(1f).padding(barOnly).consumeWindowInsets(barOnly),
        ) {
            composable("documents") {
                DocumentsScreen(
                    repository = repository,
                    demoMode = container.settings.mode == AppMode.DEMO,
                    connection = connection,
                    searchingServer = searchingServer,
                    onFindServer = {
                        searchingServer = true
                        scope.launch {
                            val found = discovery.find(container.settings.baseUrl)
                            if (found != null) {
                                container.settings.baseUrl = found.trimEnd('/')
                                settingsVersion++
                            }
                            recheck++
                            searchingServer = false
                        }
                    },
                    onOpenGraph = { nav.navigate("graph?documentId=${android.net.Uri.encode(it.id)}") },
                    onOpenJob = { nav.navigate("job/$it") },
                    onJobStarted = { nav.navigate("job/${it.job_id}") },
                    onSettings = { openTab(TABS.last()) },
                )
            }
            composable("job/{jobId}") { e ->
                ProcessingScreen(
                    repository = repository,
                    jobId = e.arguments?.getString("jobId")!!,
                    showGeminiHint = container.settings.mode == AppMode.SERVER,
                    onDone = { docId -> nav.navigate("graph?documentId=$docId") { popUpTo("documents") } },
                    onRetried = { accepted -> nav.navigate("job/${accepted.job_id}") { popUpTo("job/{jobId}") { inclusive = true } } },
                    onSettings = { openTab(TABS.last()) },
                    onBack = { nav.popBackStack("documents", inclusive = false) },
                )
            }
            composable(
                "graph?documentId={documentId}&focus={focus}",
                arguments = listOf(
                    navArgument("documentId") { type = NavType.StringType; nullable = true },
                    navArgument("focus") { type = NavType.StringType; nullable = true },
                ),
            ) { e ->
                val documentId = e.arguments?.getString("documentId")
                val focus = e.arguments?.getString("focus")
                GraphScreen(
                    repository = repository,
                    documentId = documentId,
                    onNode = { nav.navigate("node/$it") { launchSingleTop = true } },
                    onRelation = { nav.navigate("relation/$it") { launchSingleTop = true } },
                    onAsk = { docId -> nav.navigate(if (docId != null) "ask?documentId=$docId" else "ask") },
                    onReview = { docId -> nav.navigate(if (docId != null) "review?documentId=$docId" else "review") },
                    onBack = if (documentId != null || focus != null) ({ nav.popBackStack() }) else null,
                    focusNodeId = focus,
                )
            }
            composable("node/{nodeId}") { e ->
                NodeScreen(
                    repository = repository,
                    nodeId = e.arguments?.getString("nodeId")!!,
                    onRelation = { nav.navigate("relation/$it") { launchSingleTop = true } },
                    onNode = { nav.navigate("node/$it") }, // no singleTop: it would replace this node, and Back would skip it
                    onShowInGraph = { nav.navigate("graph?focus=${android.net.Uri.encode(it)}") },
                    onBack = { nav.popBackStack() },
                )
            }
            composable("relation/{relationId}") { e ->
                RelationScreen(
                    repository = repository,
                    relationId = e.arguments?.getString("relationId")!!,
                    onNode = { nav.navigate("node/$it") { launchSingleTop = true } },
                    onBack = { nav.popBackStack() },
                )
            }
            composable(
                "review?documentId={documentId}",
                arguments = listOf(navArgument("documentId") { type = NavType.StringType; nullable = true }),
            ) { e ->
                ReviewScreen(
                    repository = repository,
                    documentId = e.arguments?.getString("documentId"),
                    onRelation = { nav.navigate("relation/$it") { launchSingleTop = true } },
                    onBack = { nav.popBackStack() },
                )
            }
            composable(
                "ask?documentId={documentId}",
                arguments = listOf(navArgument("documentId") { type = NavType.StringType; nullable = true }),
            ) { e ->
                val documentId = e.arguments?.getString("documentId")
                AskScreen(
                    repository = repository,
                    sessions = container.chatSessions,
                    documentId = documentId,
                    onNode = { nav.navigate("node/$it") { launchSingleTop = true } },
                    onOpenDocument = { nav.navigate("graph?documentId=${android.net.Uri.encode(it)}") },
                    onSettings = { openTab(TABS.last()) },
                    onBack = if (documentId != null) ({ nav.popBackStack() }) else null,
                )
            }
            composable("settings") {
                SettingsScreen(
                    settings = container.settings,
                    connection = connection,
                    onSaved = {
                        settingsVersion++
                        recheck++
                    },
                    onBack = null,
                )
            }
        }
        }
    }
}
