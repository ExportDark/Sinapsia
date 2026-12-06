package com.sinapsia.app

import android.content.Context
import com.sinapsia.app.data.AppSettings
import com.sinapsia.app.data.DemoRepository
import com.sinapsia.app.data.RemoteRepository
import com.sinapsia.app.data.SinapsiaRepository

/** Builds the repository from the settings: demo data, or the backend at the configured URL. */
class AppContainer(context: Context) {
    val settings = AppSettings(context.applicationContext)
    private val demo by lazy { DemoRepository() }
    private var remote: Pair<String, RemoteRepository>? = null

    fun repository(): SinapsiaRepository {
        if (settings.demoMode) return demo
        val url = settings.baseUrl
        remote?.let { (cachedUrl, repo) -> if (cachedUrl == url) return repo }
        return RemoteRepository(url).also { remote = url to it }
    }
}
