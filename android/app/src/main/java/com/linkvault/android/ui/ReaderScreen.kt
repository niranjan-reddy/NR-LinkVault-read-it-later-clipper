package com.linkvault.android.ui

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.ArrowBack
import androidx.compose.material.icons.filled.Bookmark
import androidx.compose.material.icons.filled.Check
import androidx.compose.material.icons.filled.DarkMode
import androidx.compose.material.icons.filled.TextDecrease
import androidx.compose.material.icons.filled.TextIncrease
import androidx.compose.material.icons.filled.WbSunny
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.Button
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.material3.TopAppBar
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.setValue
import androidx.compose.runtime.snapshotFlow
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import com.linkvault.android.data.ArticleEntity
import kotlinx.coroutines.flow.distinctUntilChanged
import kotlinx.coroutines.flow.map
import kotlinx.coroutines.launch

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun ReaderScreen(articleId: Long, viewModel: LibraryViewModel, onBack: () -> Unit) {
    val article by viewModel.observeArticle(articleId).collectAsStateWithLifecycle(initialValue = null)
    val scroll = rememberScrollState()
    val scope = rememberCoroutineScope()
    var tags by remember(articleId) { mutableStateOf("") }
    var notes by remember(articleId) { mutableStateOf("") }
    var fontSize by remember(articleId) { mutableStateOf(18f) }
    var sepia by remember(articleId) { mutableStateOf(false) }
    var showSaved by remember { mutableStateOf(false) }

    LaunchedEffect(article?.id, article?.tags, article?.userNotes) {
        article?.let {
            tags = it.tagsList().joinToString(", ")
            notes = it.userNotes
        }
    }
    LaunchedEffect(articleId) {
        snapshotFlow { if (scroll.maxValue == 0) 0f else scroll.value.toFloat() / scroll.maxValue }
            .map { (it * 50).toInt() / 50f }
            .distinctUntilChanged()
            .collect { viewModel.updateProgress(articleId, it) }
    }

    Scaffold(
        topBar = {
            TopAppBar(
                title = { Text(article?.title ?: "Reader") },
                navigationIcon = {
                    IconButton(onClick = onBack) {
                        Icon(Icons.AutoMirrored.Filled.ArrowBack, contentDescription = "Back to library")
                    }
                },
                actions = {
                    IconButton(onClick = { fontSize = (fontSize - 1f).coerceAtLeast(14f) }) {
                        Icon(Icons.Default.TextDecrease, contentDescription = "Smaller text")
                    }
                    IconButton(onClick = { fontSize = (fontSize + 1f).coerceAtMost(30f) }) {
                        Icon(Icons.Default.TextIncrease, contentDescription = "Larger text")
                    }
                    IconButton(onClick = { sepia = !sepia }) {
                        Icon(if (sepia) Icons.Default.DarkMode else Icons.Default.WbSunny, contentDescription = "Toggle sepia and dark reader")
                    }
                },
            )
        },
    ) { insets ->
        val page = article
        if (page == null) {
            Text("Article not found", modifier = Modifier.padding(insets).padding(20.dp))
        } else {
            val background = if (sepia) Color(0xFFF4ECD8) else Color(0xFF101113)
            val foreground = if (sepia) Color(0xFF332A1E) else Color(0xFFE6E6E6)
            Column(
                modifier = Modifier.fillMaxSize().padding(insets).verticalScroll(scroll).padding(18.dp),
                verticalArrangement = Arrangement.spacedBy(16.dp),
            ) {
                Text(page.siteName ?: page.url.orEmpty(), style = MaterialTheme.typography.labelMedium, color = MaterialTheme.colorScheme.primary)
                Text(page.title, style = MaterialTheme.typography.headlineSmall, fontWeight = FontWeight.Bold)
                Text(
                    listOfNotNull(page.author, "${page.readTimeMin} min read", "${(page.readProgress * 100).toInt()}% read").joinToString(" · "),
                    style = MaterialTheme.typography.bodySmall,
                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                )
                Surface(color = background, shape = MaterialTheme.shapes.medium) {
                    Text(
                        page.contentText.ifBlank { page.contentMarkdown },
                        modifier = Modifier.fillMaxWidth().padding(18.dp),
                        color = foreground,
                        fontSize = fontSize.sp,
                        lineHeight = (fontSize * 1.55f).sp,
                    )
                }
                Row(horizontalArrangement = Arrangement.spacedBy(10.dp)) {
                    Button(onClick = { scope.launch { viewModel.toggleRead(page) } }) {
                        Icon(Icons.Default.Check, contentDescription = null)
                        Text(if (page.isRead) "Read" else "Mark read", modifier = Modifier.padding(start = 6.dp))
                    }
                    IconButton(onClick = { scope.launch { viewModel.toggleFavorite(page) } }) {
                        Icon(Icons.Default.Bookmark, contentDescription = if (page.isFavorite) "Remove favorite" else "Add favorite")
                    }
                }
                Text("Margin notes & tags", style = MaterialTheme.typography.titleMedium)
                OutlinedTextField(
                    value = tags,
                    onValueChange = { tags = it },
                    modifier = Modifier.fillMaxWidth(),
                    label = { Text("Tags, comma separated") },
                )
                OutlinedTextField(
                    value = notes,
                    onValueChange = { notes = it },
                    modifier = Modifier.fillMaxWidth(),
                    label = { Text("Personal notes") },
                    minLines = 4,
                )
                Button(onClick = {
                    scope.launch {
                        viewModel.saveNotesAndTags(page, tags, notes)
                        showSaved = true
                    }
                }) { Text("Save notes & tags") }
            }
        }
    }

    if (showSaved) {
        AlertDialog(
            onDismissRequest = { showSaved = false },
            title = { Text("Saved offline") },
            confirmButton = { TextButton(onClick = { showSaved = false }) { Text("OK") } },
        )
    }
}