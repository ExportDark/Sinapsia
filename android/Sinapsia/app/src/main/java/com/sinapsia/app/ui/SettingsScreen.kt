package com.sinapsia.app.ui

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.Button
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Switch
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import com.sinapsia.app.data.AppSettings
import com.sinapsia.app.data.RemoteRepository
import com.sinapsia.app.data.userMessage
import kotlinx.coroutines.launch

@Composable
fun SettingsScreen(settings: AppSettings, onSaved: () -> Unit, onBack: () -> Unit) {
    var url by remember { mutableStateOf(settings.baseUrl) }
    var demo by remember { mutableStateOf(settings.demoMode) }
    var check by remember { mutableStateOf<String?>(null) }
    val scope = rememberCoroutineScope()

    Scaffold(topBar = { SinapsiaTopBar("Ajustes", onBack) }) { padding ->
        Column(
            Modifier.fillMaxSize().padding(padding).padding(16.dp).verticalScroll(rememberScrollState()),
            verticalArrangement = Arrangement.spacedBy(16.dp),
        ) {
            OutlinedTextField(
                url, { url = it }, label = { Text("URL del backend") }, singleLine = true,
                enabled = !demo, modifier = Modifier.fillMaxWidth(),
            )
            Text(
                "Emulador: http://10.0.2.2:8000 · Celular: http://<IP de la PC>:8000 (misma red Wi-Fi; la IP sale con ipconfig).",
                style = MaterialTheme.typography.bodySmall,
            )
            Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(12.dp)) {
                Switch(checked = demo, onCheckedChange = { demo = it })
                Column {
                    Text("Modo demo")
                    Text("Datos de ejemplo, sin backend.", style = MaterialTheme.typography.bodySmall)
                }
            }
            Row(horizontalArrangement = Arrangement.spacedBy(12.dp)) {
                OutlinedButton(onClick = {
                    check = "Probando…"
                    scope.launch {
                        check = try {
                            val docs = RemoteRepository(url).documents()
                            "Conectado: ${docs.size} documento(s)."
                        } catch (e: Exception) {
                            userMessage(e)
                        }
                    }
                }, enabled = !demo) { Text("Probar conexión") }
                Button(onClick = {
                    settings.baseUrl = url
                    settings.demoMode = demo
                    onSaved()
                }) { Text("Guardar") }
            }
            check?.let { Text(it) }
        }
    }
}
