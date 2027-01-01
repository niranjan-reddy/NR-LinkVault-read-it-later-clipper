package com.linkvault.android

import android.app.Application
import androidx.room.Room
import com.linkvault.android.data.ArticleRepository
import com.linkvault.android.data.LinkVaultDatabase
import com.linkvault.android.engine.OnDeviceClipper
import com.linkvault.android.sync.NodeSettings
import com.linkvault.android.sync.SyncWorker

class LinkVaultApplication : Application() {
    lateinit var container: AppContainer
        private set

    override fun onCreate() {
        super.onCreate()
        container = AppContainer(this)
        SyncWorker.schedulePeriodic(this)
    }
}

class AppContainer(val application: Application) {
    private val database = Room.databaseBuilder(
        application,
        LinkVaultDatabase::class.java,
        "linkvault-articles.db",
    ).build()

    val articles = ArticleRepository(database.articleDao())
    val clipper = OnDeviceClipper()
    val nodeSettings = NodeSettings(application)
}