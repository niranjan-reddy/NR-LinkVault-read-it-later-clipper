package com.linkvault.android.ui

import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ExperimentalLayoutApi
import androidx.compose.foundation.layout.FlowRow
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.weight
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.Add
import androidx.compose.material.icons.filled.Bookmark
import androidx.compose.material.icons.filled.Done
import androidx.compose.material.icons.filled.Search
import androidx.compose.material.icons.filled.Settings
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.AssistChip
import androidx.compose.material3.Card
import androidx.compose.material3.FilterChip
import androidx.compose.material3.FloatingActionButton
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.material3.TopAppBar
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.unit.dp
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import com.linkvault.android.data.ArticleEntity
import kotlinx.coroutines.launch
import kotlinx.serialization.decodeFromString
import kotlinx.serialization.json.Json

@OptIn(ExperimentalLayoutApi::class, ExperimentalMaterial3Api::class)
@Composable
fun LibraryScreen(
    viewModel: LibraryViewModel,
    onOpenArticle: (Long) -> Unit,
    onOpenSync: () -> Unit,
) {
    val articles by viewModel.articles.collectAsStateWithLifecycle()
    val selectedFilter by viewModel.selectedFilter.collectAsStateWithLifecycle()
    var search by remember { mutableStateOf("") }
    var showAddDialog by remember { mutableStateOf(false) }
    val scope = rememberCoroutineScope()
    val tags = remember(articles) {
        articles.flatMap { it.tagsList() }.distinct().sortedBy { it.lowercase() }
    }

    Scaffold(
        topBar = {
            TopAppBar(
                title = { Text("LinkVault") },
                actions = {
                    IconButton(onClick = onOpenSync) {
                        Icon(Icons.Default.Settings, contentDescription = "Node sync and pairing")
                    }
                },
            )
        },
        floatingActionButton = {
            FloatingActionButton(onClick = { showAddDialog = true }) {
                Icon(Icons.Default.Add, contentDescription = "Add URL or offline note")
            }
        },
    ) { insets ->
        Column(
            modifier = Modifier.fillMaxSize().padding(insets).padding(horizontal = 16.dp),
            verticalArrangement = Arrangement.spacedBy(10.dp),
        ) {
            OutlinedTextField(
                value = search,
                onValueChange = {
                    search = it
                    viewModel.setSearch(it)
                },
                modifier = Modifier.fillMaxWidth(),
                label = { Text("Search offline library") },
                leadingIcon = { Icon(Icons.Default.Search, contentDescription = null) },
                singleLine = true,
            )
            FlowRow(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                viewModel.filters.forEach { filter ->
                    FilterChip(
                        selected = selectedFilter == filter,
                        onClick = { viewModel.setFilter(filter) },
                        label = { Text(filter) },
                    )
                }
            }
            if (tags.isNotEmpty()) {
                FlowRow(horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                    tags.forEach { tag ->
                        FilterChip(
                            selected = selectedFilter == "Tag:$tag",
                            onClick = { viewModel.setFilter(if (selectedFilter == "Tag:$tag") "All Articles" else "Tag:$tag") },
                            label = { Text(tag) },
                        )
                    }
                }
            }
            Text("${articles.size} saved articles", style = MaterialTheme.typography.labelLarge)
            if (articles.isEmpty()) {
                Text("Nothing here yet. Share a link or add an offline note.", modifier = Modifier.padding(top = 12.dp))
            } else {
                LazyColumn(
                    modifier = Modifier.weight(1f),
                    verticalArrangement = Arrangement.spacedBy(10.dp),
                ) {
                    items(articles, key = ArticleEntity::id) { article ->
                        ArticleCard(
                            article = article,
                            onOpen = { onOpenArticle(article.id) },
                            onRead = { scope.launch { viewModel.toggleRead(article) } },
                            onFavorite = { scope.launch { viewModel.toggleFavorite(article) } },
                        )
                    }
                }
            }
        }
    }

    if (showAddDialog) {
        AddArticleDialog(
            onDismiss = { showAddDialog = false },
            onSave = { title, value ->
                viewModel.addFromInput(value, title)
            },
        )
    }
}

@Composable
private fun ArticleCard(article: ArticleEntity, onOpen: () -> Unit, onRead: () -> Unit, onFavorite: () -> Unit) {
    Card(modifier = Modifier.fillMaxWidth()) {
        Column(modifier = Modifier.padding(14.dp), verticalArrangement = Arrangement.spacedBy(7.dp)) {
            Row(verticalAlignment = Alignment.CenterVertically) {
                Column(modifier = Modifier.weight(1f).clickable(onClick = onOpen)) {
                    Text(article.title, fontWeight = FontWeight.SemiBold, style = MaterialTheme.typography.titleMedium)
                    Text(
                        listOfNotNull(article.siteName, "${article.readTimeMin} min read").joinToString(" · "),
                        style = MaterialTheme.typography.bodySmall,
                        color = MaterialTheme.colorScheme.onSurfaceVariant,
                    )
                }
                IconButton(onClick = onRead) {
                    Icon(Icons.Default.Done, contentDescription = if (article.isRead) "Mark unread" else "Mark read")
                }
                IconButton(onClick = onFavorite) {
                    Icon(Icons.Default.Bookmark, contentDescription = if (article.isFavorite) "Remove favorite" else "Favorite")
                }
            }
            if (article.tagsList().isNotEmpty()) {
                FlowRow(horizontalArrangement = Arrangement.spacedBy(5.dp)) {
                    article.tagsList().take(6).forEach { tag ->
                        AssistChip(onClick = {}, label = { Text(tag) })
                    }
                }
            }
            if (!article.isRead) Text("Unread", color = MaterialTheme.colorScheme.primary, style = MaterialTheme.typography.labelSmall)
        }
    }
}

@Composable
private fun AddArticleDialog(onDismiss: () -> Unit, onSave: suspend (String, String) -> Unit) {
    var title by remember { mutableStateOf("") }
    var value by remember { mutableStateOf("") }
    var error by remember { mutableStateOf<String?>(null) }
    var saving by remember { mutableStateOf(false) }
    val scope = rememberCoroutineScope()
    AlertDialog(
        onDismissRequest = onDismiss,
        title = { Text("Add to LinkVault") },
        text = {
            Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
                OutlinedTextField(title, { title = it }, label = { Text("Title (optional)") }, singleLine = true)
                OutlinedTextField(
                    value = value,
                    onValueChange = { value = it; error = null },
                    label = { Text("URL or note text") },
                    minLines = 4,
                    keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Uri),
                )
                Text("URLs are extracted on-device. Any other text is saved as an offline note.", style = MaterialTheme.typography.bodySmall)
                error?.let { Text(it, color = MaterialTheme.colorScheme.error) }
            }
        },
        confirmButton = {
            TextButton(onClick = {
                if (value.isBlank()) {
                    error = "Enter a URL or some note text."
                } else {
                    scope.launch {
                        saving = true
                        runCatching { onSave(title, value) }
                            .onSuccess { onDismiss() }
                            .onFailure { error = it.message ?: "Unable to save this clip." }
                        saving = false
                    }
                }
            }, enabled = !saving) { Text(if (saving) "Saving…" else "Save") }
        },
        dismissButton = { TextButton(onClick = onDismiss) { Text("Cancel") } },
    )
}

internal fun ArticleEntity.tagsList(): List<String> =
    runCatching { Json.decodeFromString<List<String>>(tags) }.getOrDefault(emptyList())