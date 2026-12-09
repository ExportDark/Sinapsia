package com.sinapsia.app

import android.content.Context
import com.sinapsia.app.data.AppMode
import com.sinapsia.app.data.AppSettings
import com.sinapsia.app.data.ChatStore
import com.sinapsia.app.data.DemoRepository
import com.sinapsia.app.data.RemoteRepository
import com.sinapsia.app.data.SinapsiaRepository
import java.io.File

/**
 * Builds the repository from the settings: demo data, or the backend at the configured URL.
 * It lives in [SinapsiaApplication], so rotating the screen no longer rebuilds it (and no longer resets the demo).
 */
class AppContainer(context: Context) {
    val settings = AppSettings(context.applicationContext)
    val chats = ChatStore(File(context.applicationContext.filesDir, "chats"))
    private val demo by lazy { DemoRepository() }
    private var remote: Pair<String, RemoteRepository>? = null

    fun repository(): SinapsiaRepository = when (settings.mode) {
        AppMode.DEMO -> demo
        AppMode.SERVER -> {
            val url = settings.baseUrl
            remote?.takeIf { (cachedUrl, _) -> cachedUrl == url }?.second
                ?: RemoteRepository(url).also { remote = url to it }
        }
    }
}
