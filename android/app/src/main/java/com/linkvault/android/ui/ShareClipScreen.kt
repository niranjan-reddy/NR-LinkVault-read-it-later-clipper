package com.linkvault.android.ui

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import com.linkvault.android.AppContainer
import com.linkvault.android.data.ArticleEntity
import kotlinx.coroutines.launch

@Composable
fun ShareClipScreen(url: String, container: AppContainer, onFinish: () -> Unit) {
    var article by remember(url) { mutableStateOf<ArticleEntity?>(null) }
    var error by remember(url) { mutableStateOf<String?>(null) }
    var tags by remember(url) { mutableStateOf("") }
    var notes by remember(url) { mutableStateOf("") }
    var savingChanges by remember { mutableStateOf(false) }
    val scope = rememberCoroutineScope()

    LaunchedEffect(url) {
        runCatching { container.articles.save(container.clipper.clipUrl(url)) }
            .onSuccess { saved ->
                article = saved
                tags = saved.tagsList().joinToString(", ")
                notes = saved.userNotes
            }
            .onFailure { error = it.message ?: "Unable to clip this page." }
    }

    AlertDialog(
        onDismissRequest = onFinish,
        title = { Text(if (article == null && error == null) "Clipping page…" else "LinkVault quick clip") },
        text = {
            Column(verticalArrangement = Arrangement.spacedBy(10.dp)) {
                when {
                    error != null -> Text(error.orEmpty(), color = MaterialTheme.colorScheme.error)
                    article == null -> Text("Saving this article on your device. It will be available offline.")
                    else -> {
                        Text("Clipped & Auto-Tagged Offline", color = MaterialTheme.colorScheme.primary)
                        Text(article?.title.orEmpty(), style = MaterialTheme.typography.titleMedium)
                        OutlinedTextField(
                            value = tags,
                            onValueChange = { tags = it },
                            modifier = Modifier.fillMaxWidth(),
                            label = { Text("Quick tags, comma separated") },
                        )
                        OutlinedTextField(
                            value = notes,
                            onValueChange = { notes = it },
                            modifier = Modifier.fillMaxWidth(),
                            label = { Text("Margin note") },
                            minLines = 2,
                        )
                        Text("${article?.readTimeMin} min read · saved locally", style = MaterialTheme.typography.bodySmall)
                    }
                }
            }
        },
        confirmButton = {
            if (article != null) {
                TextButton(onClick = {
                    val saved = article ?: return@TextButton
                    scope.launch {
                        savingChanges = true
                        container.articles.saveEdited(
                            saved,
                            tags.split(',').map(String::trim).filter(String::isNotEmpty),
                            notes,
                        )
                        savingChanges = false
                        onFinish()
                    }
                }, enabled = !savingChanges) { Text(if (savingChanges) "Saving…" else "Save & return") }
            } else {
                TextButton(onClick = onFinish) { Text("Return") }
            }
        },
        dismissButton = {
            TextButton(onClick = onFinish) { Text("${if (article == null && error == null) "Close" else "Done"}") }
        },
    )
}