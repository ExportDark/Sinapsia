package com.sinapsia.app.ui

import androidx.compose.animation.core.RepeatMode
import androidx.compose.animation.core.animateFloat
import androidx.compose.animation.core.infiniteRepeatable
import androidx.compose.animation.core.rememberInfiniteTransition
import androidx.compose.animation.core.tween
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.widthIn
import androidx.compose.material.icons.filled.CloudOff
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.TextButton
import androidx.compose.ui.draw.alpha
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.foundation.layout.Row
import androidx.lifecycle.Lifecycle
import androidx.lifecycle.compose.LocalLifecycleOwner
import androidx.lifecycle.repeatOnLifecycle
import androidx.compose.runtime.getValue
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.padding
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.ArrowBack
import androidx.compose.material3.Button
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.material3.TopAppBar
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.MutableIntState
import androidx.compose.runtime.MutableState
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import com.sinapsia.app.data.userMessage

/** Loading / error / data, for one-shot loads. */
sealed interface Loadable<out T> {
    data object Loading : Loadable<Nothing>
    data class Failed(val message: String) : Loadable<Nothing>
    data class Ready<T>(val value: T) : Loadable<T>
}

/** `refreshError`: a refresh that failed while the screen kept showing what it had (so it is not silent). */
class LoadState<T>(
    val state: MutableState<Loadable<T>>,
    private val retry: MutableIntState,
    val refreshError: MutableState<String?> = mutableStateOf(null),
) {
    fun reload() {
        retry.intValue++
    }
}

/**
 * Runs `load` when the screen opens (and on `reload()`); errors become a Spanish message.
 * With `cached` (what an earlier visit loaded) the screen starts with that and refreshes it in the background,
 * instead of going back to the skeleton and the network every time the person comes back to it.
 */
@Composable
fun <T> rememberLoad(vararg keys: Any?, cached: T? = null, load: suspend () -> T): LoadState<T> {
    val state = remember { mutableStateOf<Loadable<T>>(if (cached != null) Loadable.Ready(cached) else Loadable.Loading) }
    val retry = remember { mutableIntStateOf(0) }
    val refreshError = remember { mutableStateOf<String?>(null) }
    LaunchedEffect(*keys, retry.intValue) {
        if (cached == null) state.value = Loadable.Loading
        state.value = try {
            Loadable.Ready(load().also { refreshError.value = null })
        } catch (e: Exception) {
            if (e is kotlinx.coroutines.CancellationException) throw e
            if (cached != null) {
                refreshError.value = userMessage(e)
                state.value // a failed refresh keeps what was shown
            } else {
                Loadable.Failed(userMessage(e))
            }
        }
    }
    return LoadState(state, retry, refreshError)
}

/**
 * Runs `block` (usually a polling loop) only while the screen is in front: it stops when the app goes to the
 * background or another screen covers this one, and starts again from the top when it comes back.
 */
@Composable
fun RepeatWhenResumed(vararg keys: Any?, block: suspend () -> Unit) {
    val owner = LocalLifecycleOwner.current
    LaunchedEffect(owner, *keys) { owner.lifecycle.repeatOnLifecycle(Lifecycle.State.RESUMED) { block() } }
}

@Composable
fun <T> LoadableContent(load: LoadState<T>, modifier: Modifier = Modifier, content: @Composable (T) -> Unit) {
    when (val value = load.state.value) {
        Loadable.Loading -> SkeletonList(modifier)
        is Loadable.Failed -> ErrorBox(value.message, modifier) { load.reload() }
        is Loadable.Ready -> Box(modifier.fillMaxSize()) { content(value.value) }
    }
}

@Composable
fun ErrorBox(message: String, modifier: Modifier = Modifier, onRetry: (() -> Unit)? = null) {
    Column(
        modifier.fillMaxSize().padding(24.dp),
        verticalArrangement = Arrangement.spacedBy(16.dp, Alignment.CenterVertically),
        horizontalAlignment = Alignment.CenterHorizontally,
    ) {
        Text(message, color = MaterialTheme.colorScheme.error, textAlign = TextAlign.Center)
        if (onRetry != null) Button(onClick = onRetry) { Text("Reintentar") }
    }
}

/** Empty list or empty graph: an icon, what is missing and what to do about it. */
@Composable
fun EmptyState(icon: ImageVector, title: String, hint: String, modifier: Modifier = Modifier) {
    Column(
        modifier.fillMaxSize().padding(32.dp),
        verticalArrangement = Arrangement.spacedBy(12.dp, Alignment.CenterVertically),
        horizontalAlignment = Alignment.CenterHorizontally,
    ) {
        Icon(icon, contentDescription = null, modifier = Modifier.size(56.dp), tint = MaterialTheme.colorScheme.outline)
        Text(title, style = MaterialTheme.typography.titleMedium, textAlign = TextAlign.Center)
        Text(
            hint,
            style = MaterialTheme.typography.bodyMedium,
            color = MaterialTheme.colorScheme.onSurfaceVariant,
            textAlign = TextAlign.Center,
        )
    }
}

/** A status that is told by icon and text, never by color alone. */
@Composable
fun StatusChip(text: String, icon: ImageVector, container: Color, content: Color) {
    Surface(color = container, contentColor = content, shape = MaterialTheme.shapes.small) {
        Row(
            Modifier.padding(horizontal = 8.dp, vertical = 4.dp),
            horizontalArrangement = Arrangement.spacedBy(4.dp),
            verticalAlignment = Alignment.CenterVertically,
        ) {
            Icon(icon, contentDescription = null, modifier = Modifier.size(16.dp))
            Text(text, style = MaterialTheme.typography.labelMedium)
        }
    }
}

/** Gray blocks that breathe while a screen loads, so the layout does not jump when the data arrives. */
@Composable
fun SkeletonList(modifier: Modifier = Modifier, rows: Int = 5) {
    val alpha by rememberInfiniteTransition(label = "skeleton").animateFloat(
        initialValue = 0.35f, targetValue = 0.8f,
        animationSpec = infiniteRepeatable(tween(800), RepeatMode.Reverse), label = "alpha",
    )
    Column(modifier.fillMaxSize().padding(16.dp), verticalArrangement = Arrangement.spacedBy(12.dp)) {
        repeat(rows) {
            Box(
                Modifier.fillMaxWidth().height(72.dp).alpha(alpha)
                    .background(MaterialTheme.colorScheme.surfaceContainerHigh, MaterialTheme.shapes.medium),
            )
        }
    }
}

/** Keeps forms and lists readable on wide screens: at most 640 dp, centered. */
fun Modifier.readableWidth(): Modifier = this.widthIn(max = 640.dp)

/** Connection to the PC, for the banner of the documents screen. */
enum class Connection { Checking, Online, Offline, Demo }

/** "No encuentro la PC": what to check, with the actions that fix it. */
@Composable
fun OfflineBanner(searching: Boolean, onFindAgain: () -> Unit, onSettings: () -> Unit, modifier: Modifier = Modifier) {
    Surface(color = MaterialTheme.colorScheme.errorContainer, contentColor = MaterialTheme.colorScheme.onErrorContainer, modifier = modifier) {
        Column(Modifier.fillMaxWidth().padding(horizontal = 16.dp, vertical = 12.dp), verticalArrangement = Arrangement.spacedBy(4.dp)) {
            Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                Icon(Icons.Filled.CloudOff, contentDescription = null, modifier = Modifier.size(20.dp))
                Text("No encuentro la PC", style = MaterialTheme.typography.titleSmall)
            }
            Text(
                "Enciende el backend (serve.ps1) y revisa que el celular esté en la misma Wi-Fi o en la red de la PC.",
                style = MaterialTheme.typography.bodySmall,
            )
            Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                OutlinedButton(onClick = onFindAgain, enabled = !searching) { Text(if (searching) "Buscando…" else "Buscar de nuevo") }
                TextButton(onClick = onSettings) { Text("Ajustes") }
            }
        }
    }
}

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun SinapsiaTopBar(
    title: String,
    onBack: (() -> Unit)? = null,
    actions: @Composable () -> Unit = {},
) {
    TopAppBar(
        title = { Text(title, maxLines = 1, overflow = TextOverflow.Ellipsis) },
        navigationIcon = {
            if (onBack != null) {
                IconButton(onClick = onBack) { Icon(Icons.AutoMirrored.Filled.ArrowBack, contentDescription = "Atrás") }
            }
        },
        actions = { actions() },
    )
}
