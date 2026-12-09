package com.sinapsia.app

import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.activity.enableEdgeToEdge
import com.sinapsia.app.ui.SinapsiaApp
import com.sinapsia.app.ui.SinapsiaTheme

class MainActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        enableEdgeToEdge()
        val container = (application as SinapsiaApplication).container
        setContent { SinapsiaTheme { SinapsiaApp(container) } }
    }
}
