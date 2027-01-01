package com.linkvault.android.sync

import com.linkvault.android.data.ArticleEntity
import com.linkvault.android.data.ArticleRepository
import com.linkvault.android.data.RemoteArticle
import kotlinx.serialization.decodeFromString
import kotlinx.serialization.json.Json
import java.time.Instant

class SyncEngine(
    private val repository: ArticleRepository,
    private val settings: NodeSettings,
) {
    suspend fun sync() {
        val node = settings.pairedNode() ?: return
        val api = SyncApi.create(node)

        repository.pendingPush().forEach { local ->
            val remote = if (local.remoteId == null) {
                val response = api.clip(node.apiKey, local.toClipRequest()).article
                api.patch(node.apiKey, response.id, local.toPatch())
                response
            } else {
                api.patch(node.apiKey, local.remoteId, local.toPatch())
            }
            repository.acknowledgePush(local.id, remote.id, local.updatedAt)
        }

        val since = settings.lastSync()
        var offset = 0
        var latestRemoteUpdate: Instant? = null
        do {
            val page = api.articles(node.apiKey, limit = PAGE_SIZE, offset = offset, since = since)
            page.items.forEach { dto ->
                repository.applyRemote(dto.toRemoteArticle())
                val updatedAt = runCatching { Instant.parse(dto.updatedAt) }.getOrNull()
                if (updatedAt != null && (latestRemoteUpdate == null || updatedAt > latestRemoteUpdate)) {
                    latestRemoteUpdate = updatedAt
                }
            }
            offset += page.items.size
        } while (page.hasMore && page.items.isNotEmpty())

        val previous = since?.let { runCatching { Instant.parse(it) }.getOrNull() }
        val checkpoint = listOfNotNull(previous, latestRemoteUpdate).maxOrNull()
        if (checkpoint != null) settings.saveLastSync(checkpoint.toString())
    }

    private fun ArticleEntity.toClipRequest() = ClipRequest(
        url = url,
        title = title,
        author = author,
        siteName = siteName,
        contentMarkdown = contentMarkdown,
        contentText = contentText,
        tags = Json.decodeFromString(tags),
    )

    private fun ArticleEntity.toPatch() = ArticlePatch(
        isRead = isRead,
        isFavorite = isFavorite,
        tags = Json.decodeFromString(tags),
        userNotes = userNotes,
    )

    private fun ArticleDto.toRemoteArticle() = RemoteArticle(
        id = id,
        url = url,
        title = title,
        author = author,
        siteName = siteName,
        contentMarkdown = contentMarkdown,
        contentText = contentText,
        userNotes = userNotes,
        tags = tags,
        isRead = isRead,
        isFavorite = isFavorite,
        isArchived = isArchived,
        readTimeMin = readTimeMin,
        createdAt = createdAt,
        updatedAt = updatedAt,
    )

    companion object {
        private const val PAGE_SIZE = 100
    }
}