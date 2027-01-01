package com.linkvault.android.data

import kotlinx.coroutines.flow.Flow
import kotlinx.serialization.encodeToString
import kotlinx.serialization.json.Json
import java.time.Instant

class ArticleRepository(private val dao: ArticleDao) {
    fun observeAll(): Flow<List<ArticleEntity>> = dao.observeAll()

    fun observeById(id: Long): Flow<ArticleEntity?> = dao.observeById(id)

    fun search(query: String): Flow<List<ArticleEntity>> = dao.search(query)

    suspend fun getById(id: Long): ArticleEntity? = dao.getById(id)

    suspend fun getByUrl(url: String): ArticleEntity? = dao.getByUrl(url)

    suspend fun getPendingPush(): List<ArticleEntity> = dao.getPendingPush()

    suspend fun save(article: ArticleEntity): ArticleEntity {
        val now = Instant.now().toString()
        val candidate = article.copy(updatedAt = now)
        if (candidate.id != 0L) {
            dao.update(candidate)
            return candidate
        }
        val insertedId = dao.insert(candidate)
        if (insertedId != -1L) return candidate.copy(id = insertedId)
        return candidate.url?.let { dao.getByUrl(it) } ?: candidate
    }

    suspend fun saveEdited(article: ArticleEntity, tags: List<String>, notes: String): ArticleEntity {
        val changed = article.copy(
            tags = Json.encodeToString(tags.distinct()),
            userNotes = notes,
            syncState = SyncState.PENDING_PUSH,
            updatedAt = Instant.now().toString(),
        )
        dao.update(changed)
        return changed
    }

    suspend fun setRead(article: ArticleEntity, read: Boolean): ArticleEntity {
        val changed = article.copy(
            isRead = read,
            syncState = SyncState.PENDING_PUSH,
            updatedAt = Instant.now().toString(),
        )
        dao.update(changed)
        return changed
    }

    suspend fun setFavorite(article: ArticleEntity, favorite: Boolean): ArticleEntity {
        val changed = article.copy(
            isFavorite = favorite,
            syncState = SyncState.PENDING_PUSH,
            updatedAt = Instant.now().toString(),
        )
        dao.update(changed)
        return changed
    }

    suspend fun updateProgress(id: Long, progress: Float) {
        dao.updateProgress(id, progress.coerceIn(0f, 1f))
    }

    suspend fun pendingPush(): List<ArticleEntity> = dao.getPendingPush()

    suspend fun acknowledgePush(id: Long, remoteId: Long, expectedUpdatedAt: String) {
        dao.markSyncedIfUnchanged(id, remoteId, expectedUpdatedAt)
    }

    suspend fun applyRemote(remote: RemoteArticle) {
        val current = dao.getByRemoteId(remote.id)
            ?: remote.url?.let { dao.getByUrl(it) }
        if (current?.syncState == SyncState.PENDING_PUSH) return

        val now = Instant.now().toString()
        val merged = ArticleEntity(
            id = current?.id ?: 0,
            remoteId = remote.id,
            url = remote.url,
            title = remote.title,
            author = remote.author,
            siteName = remote.siteName,
            contentMarkdown = remote.contentMarkdown,
            contentText = remote.contentText,
            tags = Json.encodeToString(remote.tags),
            userNotes = remote.userNotes,
            isRead = remote.isRead,
            isFavorite = remote.isFavorite,
            isArchived = remote.isArchived,
            readProgress = current?.readProgress ?: 0f,
            readTimeMin = remote.readTimeMin.coerceAtLeast(1),
            syncState = SyncState.SYNCED,
            createdAt = current?.createdAt ?: remote.createdAt.ifBlank { now },
            updatedAt = remote.updatedAt.ifBlank { now },
        )
        if (current == null) {
            dao.insert(merged)
        } else {
            dao.update(merged)
        }
    }
}

data class RemoteArticle(
    val id: Long,
    val url: String?,
    val title: String,
    val author: String?,
    val siteName: String?,
    val contentMarkdown: String,
    val contentText: String,
    val userNotes: String,
    val tags: List<String>,
    val isRead: Boolean,
    val isFavorite: Boolean,
    val isArchived: Boolean,
    val readTimeMin: Int,
    val createdAt: String,
    val updatedAt: String,
)