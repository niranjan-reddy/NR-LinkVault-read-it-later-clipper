package com.linkvault.android.data

import androidx.room.ColumnInfo
import androidx.room.Entity
import androidx.room.Fts4
import androidx.room.Index
import androidx.room.PrimaryKey

object SyncState {
    const val LOCAL_ONLY = "LOCAL_ONLY"
    const val SYNCED = "SYNCED"
    const val PENDING_PUSH = "PENDING_PUSH"
}

@Entity(
    tableName = "articles",
    indices = [Index(value = ["url"], unique = true)],
)
data class ArticleEntity(
    @PrimaryKey(autoGenerate = true) val id: Long = 0,
    val remoteId: Long? = null,
    val url: String? = null,
    val title: String,
    val author: String? = null,
    val siteName: String? = null,
    @ColumnInfo(name = "content_markdown") val contentMarkdown: String = "",
    @ColumnInfo(name = "content_text") val contentText: String = "",
    val tags: String = "[]",
    @ColumnInfo(name = "user_notes") val userNotes: String = "",
    @ColumnInfo(name = "is_read") val isRead: Boolean = false,
    @ColumnInfo(name = "is_favorite") val isFavorite: Boolean = false,
    @ColumnInfo(name = "is_archived") val isArchived: Boolean = false,
    @ColumnInfo(name = "read_progress") val readProgress: Float = 0f,
    @ColumnInfo(name = "read_time_min") val readTimeMin: Int = 1,
    @ColumnInfo(name = "sync_state") val syncState: String = SyncState.LOCAL_ONLY,
    @ColumnInfo(name = "created_at") val createdAt: String,
    @ColumnInfo(name = "updated_at") val updatedAt: String,
)

@Fts4(contentEntity = ArticleEntity::class)
@Entity(tableName = "article_fts")
data class ArticleFtsEntity(
    @ColumnInfo(name = "title") val title: String,
    @ColumnInfo(name = "content_text") val contentText: String,
    @ColumnInfo(name = "tags") val tags: String,
    @ColumnInfo(name = "user_notes") val userNotes: String,
)