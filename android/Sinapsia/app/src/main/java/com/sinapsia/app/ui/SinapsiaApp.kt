package com.sinapsia.app.ui

import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.navigation.NavType
import androidx.navigation.compose.NavHost
import androidx.navigation.compose.composable
import androidx.navigation.compose.rememberNavController
import androidx.navigation.navArgument
import com.sinapsia.app.AppContainer

/** Screens of DECISIONS §11: Documentos, Procesamiento, Grafo, Detalle, Preguntas (+ Ajustes). */
@Composable
fun SinapsiaApp(container: AppContainer) {
    val nav = rememberNavController()
    var settingsVersion by remember { mutableIntStateOf(0) } // a new repository after saving the settings
    val repository = remember(settingsVersion) { container.repository() }

    NavHost(nav, startDestination = "documents") {
        composable("documents") {
            DocumentsScreen(
                repository = repository,
                demoMode = container.settings.demoMode,
                onOpenDocument = { nav.navigate("graph?documentId=${it.id}") },
                onJobStarted = { nav.navigate("job/${it.job_id}") },
                onAsk = { nav.navigate("ask") },
                onSettings = { nav.navigate("settings") },
            )
        }
        composable("job/{jobId}") { entry ->
            ProcessingScreen(
                repository = repository,
                jobId = entry.arguments?.getString("jobId")!!,
                onDone = { docId -> nav.navigate("graph?documentId=$docId") { popUpTo("documents") } },
                onBack = { nav.popBackStack("documents", inclusive = false) },
            )
        }
        composable(
            "graph?documentId={documentId}",
            arguments = listOf(navArgument("documentId") { type = NavType.StringType; nullable = true }),
        ) { entry ->
            GraphScreen(
                repository = repository,
                documentId = entry.arguments?.getString("documentId"),
                onNode = { nav.navigate("node/$it") },
                onRelation = { nav.navigate("relation/$it") },
                onAsk = { docId -> nav.navigate(if (docId != null) "ask?documentId=$docId" else "ask") },
                onBack = { nav.popBackStack() },
            )
        }
        composable("node/{nodeId}") { entry ->
            NodeScreen(
                repository = repository,
                nodeId = entry.arguments?.getString("nodeId")!!,
                onRelation = { nav.navigate("relation/$it") },
                onNode = { nav.navigate("node/$it") },
                onBack = { nav.popBackStack() },
            )
        }
        composable("relation/{relationId}") { entry ->
            RelationScreen(
                repository = repository,
                relationId = entry.arguments?.getString("relationId")!!,
                onNode = { nav.navigate("node/$it") },
                onBack = { nav.popBackStack() },
            )
        }
        composable(
            "ask?documentId={documentId}",
            arguments = listOf(navArgument("documentId") { type = NavType.StringType; nullable = true }),
        ) { Placeholder("Preguntas") }
        composable("settings") {
            SettingsScreen(
                settings = container.settings,
                onSaved = {
                    settingsVersion++
                    nav.popBackStack()
                },
                onBack = { nav.popBackStack() },
            )
        }
    }
}

@Composable
private fun Placeholder(name: String) {
    Box(Modifier.fillMaxSize(), contentAlignment = Alignment.Center) { Text(name) }
}
