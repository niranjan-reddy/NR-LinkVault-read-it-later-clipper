package com.linkvault.android.ui

import android.app.Application
import androidx.lifecycle.AndroidViewModel
import androidx.lifecycle.viewModelScope
import com.linkvault.android.LinkVaultApplication
import com.linkvault.android.data.ArticleEntity
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.SharingStarted
import kotlinx.coroutines.flow.combine
import kotlinx.coroutines.flow.flatMapLatest
import kotlinx.coroutines.flow.map
import kotlinx.coroutines.flow.stateIn
import kotlinx.serialization.decodeFromString
import kotlinx.serialization.json.Json

@OptIn(ExperimentalCoroutinesApi::class)
class LibraryViewModel(application: Application) : AndroidViewModel(application) {
    private val container = (application as LinkVaultApplication).container
    private val searchText = MutableStateFlow("")
    private val activeFilter = MutableStateFlow("All Articles")

    val filters = listOf("All Articles", "Unread", "Favorites", "Archived")
    val selectedFilter = activeFilter
    val articles = combine(searchText, activeFilter) { query, filter -> query to filter }
        .flatMapLatest { (query, filter) ->
            val source = makeFtsQuery(query)?.let(container.articles::search)
                ?: container.articles.observeAll()
            source.map { results ->
                when {
                    filter == "Unread" -> results.filterNot(ArticleEntity::isRead)
                    filter == "Favorites" -> results.filter(ArticleEntity::isFavorite)
                    filter == "Archived" -> results.filter(ArticleEntity::isArchived)
                    filter.startsWith("Tag:") -> results.filter { filter.removePrefix("Tag:") in it.tagsList() }
                    else -> results
                }
            }
        }
        .stateIn(viewModelScope, SharingStarted.WhileSubscribed(5_000), emptyList())

    fun setSearch(value: String) {
        searchText.value = value
    }

    fun setFilter(value: String) {
        activeFilter.value = value
    }

    suspend fun addFromInput(input: String, title: String): ArticleEntity {
        val trimmed = input.trim()
        return if (trimmed.startsWith("http://", true) || trimmed.startsWith("https://", true)) {
            container.articles.save(container.clipper.clipUrl(trimmed))
        } else {
            container.articles.save(container.clipper.clipOfflineText(trimmed, title.takeIf(String::isNotBlank)))
        }
    }

    suspend fun saveNotesAndTags(article: ArticleEntity, tagsText: String, notes: String) {
        container.articles.saveEdited(article, tagsText.split(',').map(String::trim).filter(String::isNotEmpty), notes)
    }

    suspend fun toggleRead(article: ArticleEntity) {
        container.articles.setRead(article, !article.isRead)
    }

    suspend fun toggleFavorite(article: ArticleEntity) {
        container.articles.setFavorite(article, !article.isFavorite)
    }

    suspend fun updateProgress(id: Long, progress: Float) {
        container.articles.updateProgress(id, progress)
    }

    fun observeArticle(id: Long) = container.articles.observeById(id)

    fun nodeSettings() = container.nodeSettings

    fun requestSync() = com.linkvault.android.sync.SyncWorker.requestNow(getApplication())

    companion object {
        fun makeFtsQuery(query: String): String? {
            val tokens = Regex("[\\p{L}\\p{N}_]+")
                .findAll(query)
                .map { it.value }
                .distinct()
                .toList()
            if (tokens.isEmpty()) return null
            return tokens.joinToString(" AND ") { "\"${it.replace("\"", "\"\"")}\"" }
        }
    }
}

private fun ArticleEntity.tagsList(): List<String> =
    runCatching { Json.decodeFromString<List<String>>(tags) }.getOrDefault(emptyList())