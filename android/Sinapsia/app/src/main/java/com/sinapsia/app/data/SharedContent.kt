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

    /** The job created by a share that was confirmed and uploaded; the app opens its progress screen. */
    var jobToOpen by mutableStateOf<String?>(null)

    fun take(): SharedItem? = item.also { item = null }
}

/** A PDF or plain text in an ACTION_SEND intent; anything else is ignored. A PDF only counts if it comes as a
 *  `content://` stream: a `file://` (or any other scheme) would let another app point us at files of our own. */
fun parseShare(intent: Intent?): SharedItem? {
    if (intent?.action != Intent.ACTION_SEND) return null
    val type = intent.type.orEmpty()
    if (type == "application/pdf") {
        return IntentCompat.getParcelableExtra(intent, Intent.EXTRA_STREAM, Uri::class.java)
            ?.takeIf { it.scheme == "content" }
            ?.let { SharedItem.Pdf(it) }
    }
    if (type.startsWith("text/")) {
        val text = intent.getStringExtra(Intent.EXTRA_TEXT)?.takeIf { it.isNotBlank() } ?: return null
        if (text.toByteArray().size > MAX_TEXT_BYTES) return null // too big for the backend: not worth sending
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
    // the size column is optional and can lie: the read itself is capped
    val bytes = resolver.openInputStream(uri)?.use { readAtMost(it, MAX_PDF_BYTES + 1) } ?: error("No se pudo leer el archivo")
    if (bytes.size > MAX_PDF_BYTES) error("El PDF pasa de 20 MB")
    name to bytes
}

/** Up to [limit] bytes of [input]; reading stops there even if the stream goes on. */
fun readAtMost(input: java.io.InputStream, limit: Int): ByteArray {
    val out = java.io.ByteArrayOutputStream()
    val buffer = ByteArray(16 * 1024)
    while (out.size() < limit) {
        val n = input.read(buffer, 0, minOf(buffer.size, limit - out.size()))
        if (n < 0) break
        out.write(buffer, 0, n)
    }
    return out.toByteArray()
}
