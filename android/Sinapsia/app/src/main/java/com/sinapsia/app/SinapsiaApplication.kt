package com.sinapsia.app

import android.app.Application

/** Holds the [AppContainer] for the life of the process: an activity is recreated on rotation, the container is not. */
class SinapsiaApplication : Application() {
    val container by lazy { AppContainer(this) }
}
