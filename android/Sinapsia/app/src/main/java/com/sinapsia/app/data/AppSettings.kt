package com.sinapsia.app.data

import android.content.Context

/** Where the app gets its data: the backend on the PC, or built-in demo data. */
enum class AppMode { SERVER, DEMO }

/** Mode and backend URL, kept on the phone (10.0.2.2 in the emulator, the PC's LAN IP on a phone). */
class AppSettings(context: Context) {
    private val prefs = context.getSharedPreferences("sinapsia", Context.MODE_PRIVATE)

    /**
     * Settings saved before the modes existed only have `demo_mode`: true meant DEMO, false meant SERVER.
     * A stored mode that no longer exists (the discarded standalone mode) falls back to SERVER.
     */
    var mode: AppMode
        get() {
            val stored = prefs.getString(KEY_MODE, null)?.let { name -> AppMode.entries.firstOrNull { it.name == name } }
            return stored ?: if (prefs.getString(KEY_MODE, null) == null && prefs.getBoolean(KEY_LEGACY_DEMO, false)) AppMode.DEMO else AppMode.SERVER
        }
        set(value) = prefs.edit().putString(KEY_MODE, value.name).apply()

    var baseUrl: String
        get() = prefs.getString(KEY_URL, DEFAULT_URL) ?: DEFAULT_URL
        set(value) = prefs.edit().putString(KEY_URL, value.trim()).apply()

    /** The optional `API_TOKEN` of the backend; empty when the backend has none. */
    var apiToken: String
        get() = prefs.getString(KEY_TOKEN, "") ?: ""
        set(value) = prefs.edit().putString(KEY_TOKEN, value.trim()).apply()

    companion object {
        private const val KEY_TOKEN = "api_token"
        const val DEFAULT_URL = "http://10.0.2.2:8000"
        private const val KEY_URL = "base_url"
        private const val KEY_MODE = "mode"
        private const val KEY_LEGACY_DEMO = "demo_mode"
    }
}
