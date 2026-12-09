package com.sinapsia.app.data

import android.content.Context
import android.content.Intent
import android.net.Uri
import android.provider.OpenableColumns
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.setValue
import androidx.core.content.IntentCompat
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext

/** What another app shared with Sinapsia ("Compartir" → Sinapsia). */
sealed interface SharedItem {
    data class Pdf(val uri: Uri) : SharedItem
    data class Text(val title: String?, val text: String) : SharedItem
}

/** The share that arrived and has not been handled yet; the screen that handles it clears it. */
class ShareInbox {
    var item by mutableStateOf<SharedItem?>(null)

    fun take(): SharedItem? = item.also { item = null }
}

/** A PDF or plain text in an ACTION_SEND intent; anything else is ignored. */
fun parseShare(intent: Intent?): SharedItem? {
    if (intent?.action != Intent.ACTION_SEND) return null
    val type = intent.type.orEmpty()
    if (type == "application/pdf") {
        return IntentCompat.getParcelableExtra(intent, Intent.EXTRA_STREAM, Uri::class.java)?.let { SharedItem.Pdf(it) }
    }
    if (type.startsWith("text/")) {
        val text = intent.getStringExtra(Intent.EXTRA_TEXT)?.takeIf { it.isNotBlank() } ?: return null
        return SharedItem.Text(intent.getStringExtra(Intent.EXTRA_SUBJECT)?.takeIf { it.isNotBlank() }, text)
    }
    return null
}

/** Name and bytes of a PDF the person picked or shared; refuses more than 20 MB before reading it into memory. */
suspend fun readPdf(context: Context, uri: Uri): Pair<String, ByteArray> = withContext(Dispatchers.IO) {
    val resolver = context.contentResolver
    var name = "documento.pdf"
    var size = -1L
    resolver.query(uri, arrayOf(OpenableColumns.DISPLAY_NAME, OpenableColumns.SIZE), null, null, null)?.use { c ->
        if (c.moveToFirst()) {
            c.getString(0)?.let { name = it }
            if (!c.isNull(1)) size = c.getLong(1)
        }
    }
    if (size > MAX_PDF_BYTES) error("El PDF pasa de 20 MB")
    val bytes = resolver.openInputStream(uri)?.use { it.readBytes() } ?: error("No se pudo leer el archivo")
    if (bytes.size > MAX_PDF_BYTES) error("El PDF pasa de 20 MB")
    name to bytes
}
