package com.linkvault.android.data

import androidx.room.Database
import androidx.room.RoomDatabase

@Database(
    entities = [ArticleEntity::class, ArticleFtsEntity::class],
    version = 1,
    exportSchema = false,
)
abstract class LinkVaultDatabase : RoomDatabase() {
    abstract fun articleDao(): ArticleDao
}