package com.sinapsia.app

import android.content.Intent
import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.activity.enableEdgeToEdge
import com.sinapsia.app.data.parseShare
import com.sinapsia.app.ui.SinapsiaApp
import com.sinapsia.app.ui.SinapsiaTheme

class MainActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        enableEdgeToEdge()
        val container = (application as SinapsiaApplication).container
        // a share that opened the app (not when the system recreates the activity: that intent was handled already)
        if (savedInstanceState == null) container.shares.item = parseShare(intent)
        setContent { SinapsiaTheme { SinapsiaApp(container) } }
    }

    override fun onNewIntent(intent: Intent) {
        super.onNewIntent(intent)
        parseShare(intent)?.let { (application as SinapsiaApplication).container.shares.item = it }
    }
}
