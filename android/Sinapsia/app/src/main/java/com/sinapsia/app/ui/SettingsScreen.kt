package com.sinapsia.app.ui

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.selection.selectable
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.Button
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.RadioButton
import androidx.compose.material3.Scaffold
import androidx.compose.material3.SnackbarHost
import androidx.compose.material3.SnackbarHostState
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import com.sinapsia.app.data.AppMode
import com.sinapsia.app.data.isValidBaseUrl
import com.sinapsia.app.data.AppSettings
import com.sinapsia.app.data.ServerDiscovery
import kotlinx.coroutines.launch

@Composable
fun SettingsScreen(settings: AppSettings, connection: Connection, onSaved: () -> Unit, onBack: (() -> Unit)?) {
    var mode by rememberSaveable { mutableStateOf(settings.mode) }
    var url by rememberSaveable { mutableStateOf(settings.baseUrl) }
    var token by rememberSaveable { mutableStateOf(settings.apiToken) }
    var check by rememberSaveable { mutableStateOf<String?>(null) }
    var busy by remember { mutableStateOf(false) }
    val context = LocalContext.current
    val scope = rememberCoroutineScope()
    val snackbar = remember { SnackbarHostState() }
    val discovery = remember { ServerDiscovery(context) }
    val version = remember { runCatching { context.packageManager.getPackageInfo(context.packageName, 0).versionName }.getOrNull() ?: "?" }
    val changed = mode != settings.mode || url.trim() != settings.baseUrl || token.trim() != settings.apiToken
    val urlOk = mode != AppMode.SERVER || isValidBaseUrl(url)

    Scaffold(topBar = { SinapsiaTopBar("Ajustes", onBack) }, snackbarHost = { SnackbarHost(snackbar) }) { padding ->
        Box(Modifier.fillMaxSize().padding(padding), contentAlignment = Alignment.TopCenter) {
            Column(
                Modifier.readableWidth().fillMaxSize().verticalScroll(rememberScrollState()).padding(16.dp),
                verticalArrangement = Arrangement.spacedBy(16.dp),
            ) {
                Text("Origen de los datos", style = MaterialTheme.typography.titleMedium)
                ModeOption(AppMode.SERVER, mode, "Servidor", "El backend en la PC (misma red o punto de acceso).") { mode = it }
                ModeOption(AppMode.DEMO, mode, "Demo", "Datos de ejemplo, sin backend.") { mode = it }

                if (mode == AppMode.SERVER) {
                    OutlinedTextField(
                        url, { url = it }, label = { Text("URL del backend") }, singleLine = true,
                        isError = !urlOk,
                        supportingText = { if (!urlOk) Text("Escribe una dirección válida, por ejemplo http://192.168.1.70:8000") },
                        modifier = Modifier.fillMaxWidth(),
                    )
                    OutlinedTextField(
                        token, { token = it }, label = { Text("Token de la API (opcional)") }, singleLine = true,
                        supportingText = { Text("Solo si el backend tiene API_TOKEN en su .env") },
                        modifier = Modifier.fillMaxWidth(),
                    )
                    Button(
                        enabled = !busy,
                        onClick = {
                            busy = true
                            check = "Buscando la PC en la red…"
                            scope.launch {
                                val found = discovery.find(url)
                                if (found != null) {
                                    url = found.trimEnd('/')
                                    check = if (url == settings.baseUrl) "Conectado: el backend responde en $url." else "Encontrada: $url. Pulsa Guardar."
                                } else {
                                    check = "No encontré la PC. Revisa que el backend esté encendido (backend\\scripts\\serve.ps1), que el celular esté en la misma Wi-Fi o en la red de la PC, y la regla de firewall del puerto 8000."
                                }
                                busy = false
                            }
                        },
                    ) { Text("Buscar la PC automáticamente") }
                    OutlinedButton(
                        enabled = !busy,
                        onClick = {
                            busy = true
                            check = "Probando…"
                            scope.launch {
                                check = if (discovery.isReachable(url)) "Conectado: el backend responde en $url." else "Sin respuesta en $url."
                                busy = false
                            }
                        },
                    ) { Text("Probar conexión") }
                    Text(
                        "Misma Wi-Fi (router): la app busca la IP de la PC sola. Si la PC comparte internet con su punto de acceso de Windows: conecta el celular a esa Wi-Fi; la PC es http://192.168.137.1:8000. Emulador: http://10.0.2.2:8000.",
                        style = MaterialTheme.typography.bodySmall,
                    )
                    check?.let { Text(it) }
                }

                Button(enabled = changed && urlOk, onClick = {
                    settings.mode = mode
                    settings.baseUrl = url
                    settings.apiToken = token
                    onSaved()
                    scope.launch { snackbar.showSnackbar("Ajustes guardados") }
                }) { Text("Guardar") }

                HorizontalDivider()
                Text("Acerca de", style = MaterialTheme.typography.titleMedium)
                AboutRow("Versión", version)
                AboutRow("Modo", if (settings.mode == AppMode.DEMO) "Demo" else "Servidor")
                if (settings.mode == AppMode.SERVER) {
                    AboutRow("Backend", settings.baseUrl)
                    AboutRow(
                        "Estado",
                        when (connection) {
                            Connection.Online -> "Conectado"
                            Connection.Offline -> "Sin conexión"
                            else -> "Comprobando…"
                        },
                    )
                }
            }
        }
    }
}

@Composable
private fun AboutRow(label: String, value: String) {
    Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
        Text(label, style = MaterialTheme.typography.bodyMedium)
        Text(value, style = MaterialTheme.typography.titleSmall, maxLines = 2, overflow = TextOverflow.Ellipsis, modifier = Modifier.weight(1f, fill = false).padding(start = 16.dp))
    }
}

/** The whole row is the target (text included), as a radio button for screen readers. */
@Composable
private fun ModeOption(option: AppMode, selected: AppMode, title: String, detail: String, onSelect: (AppMode) -> Unit) {
    Row(
        Modifier.fillMaxWidth().heightIn(min = 48.dp).selectable(selected = selected == option, role = Role.RadioButton) { onSelect(option) },
        verticalAlignment = Alignment.CenterVertically,
        horizontalArrangement = Arrangement.spacedBy(8.dp),
    ) {
        RadioButton(selected = selected == option, onClick = null)
        Column {
            Text(title)
            Text(detail, style = MaterialTheme.typography.bodySmall)
        }
    }
}
