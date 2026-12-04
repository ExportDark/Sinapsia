package com.sinapsia.app.data

import android.content.Context

/** Backend URL and demo mode, kept on the phone (DECISIONS §11: 10.0.2.2 in the emulator, LAN IP on a phone). */
class AppSettings(context: Context) {
    private val prefs = context.getSharedPreferences("sinapsia", Context.MODE_PRIVATE)

    var baseUrl: String
        get() = prefs.getString(KEY_URL, DEFAULT_URL) ?: DEFAULT_URL
        set(value) = prefs.edit().putString(KEY_URL, value.trim()).apply()

    var demoMode: Boolean
        get() = prefs.getBoolean(KEY_DEMO, false)
        set(value) = prefs.edit().putBoolean(KEY_DEMO, value).apply()

    companion object {
        const val DEFAULT_URL = "http://10.0.2.2:8000"
        private const val KEY_URL = "base_url"
        private const val KEY_DEMO = "demo_mode"
    }
}
