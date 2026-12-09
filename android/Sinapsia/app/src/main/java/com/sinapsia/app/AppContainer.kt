package com.sinapsia.app

import android.content.Context
import com.sinapsia.app.data.AppMode
import com.sinapsia.app.data.AppSettings
import com.sinapsia.app.data.ChatSessions
import com.sinapsia.app.data.ChatStore
import com.sinapsia.app.data.DemoRepository
import com.sinapsia.app.data.RemoteRepository
import com.sinapsia.app.data.ShareInbox
import com.sinapsia.app.data.SinapsiaRepository
import com.sinapsia.app.data.isValidBaseUrl
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.SupervisorJob
import java.io.File

/**
 * Builds the repository from the settings: demo data, or the backend at the configured URL.
 * It lives in [SinapsiaApplication], so rotating the screen no longer rebuilds it (and no longer resets the demo).
 */
class AppContainer(context: Context) {
    val settings = AppSettings(context.applicationContext)
    val shares = ShareInbox()
    val chats = ChatStore(File(context.applicationContext.filesDir, "chats"))

    /** Work that must outlive a screen: a question being answered, a deletion waiting out its "Deshacer". */
    val appScope = CoroutineScope(SupervisorJob() + Dispatchers.Main.immediate)
    val chatSessions = ChatSessions(chats, appScope)
    private val demo by lazy { DemoRepository() }
    private var remote: Pair<String, RemoteRepository>? = null

    fun repository(): SinapsiaRepository = when (settings.mode) {
        AppMode.DEMO -> demo
        AppMode.SERVER -> {
            // a saved address that is not valid (older versions did not check it) must not crash the app at launch
            val url = settings.baseUrl.takeIf(::isValidBaseUrl) ?: AppSettings.DEFAULT_URL
            val key = "$url|${settings.apiToken}"
            remote?.takeIf { (cachedKey, _) -> cachedKey == key }?.second
                ?: RemoteRepository(url, settings.apiToken).also { remote = key to it }
        }
    }
}
