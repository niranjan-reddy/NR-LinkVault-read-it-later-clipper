package com.linkvault.android.ui

import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Surface
import androidx.compose.material3.darkColorScheme
import androidx.compose.runtime.Composable
import androidx.compose.runtime.remember
import androidx.navigation.NavType
import androidx.navigation.compose.NavHost
import androidx.navigation.compose.composable
import androidx.navigation.compose.rememberNavController
import androidx.navigation.navArgument
import com.linkvault.android.AppContainer

@Composable
fun LinkVaultRoot(container: AppContainer, sharedUrl: String?, onFinishShare: () -> Unit) {
    MaterialTheme(colorScheme = darkColorScheme()) {
        Surface(modifier = androidx.compose.ui.Modifier.fillMaxSize()) {
            val navController = rememberNavController()
            val viewModel = remember(container) { LibraryViewModelFactory(container) }
            val libraryModel = androidx.lifecycle.viewmodel.compose.viewModel<LibraryViewModel>(
                factory = viewModel,
            )
            Box {
                NavHost(navController = navController, startDestination = "library") {
                    composable("library") {
                        LibraryScreen(
                            viewModel = libraryModel,
                            onOpenArticle = { id -> navController.navigate("reader/$id") },
                            onOpenSync = { navController.navigate("sync") },
                        )
                    }
                    composable(
                        route = "reader/{articleId}",
                        arguments = listOf(navArgument("articleId") { type = NavType.LongType }),
                    ) { entry ->
                        ReaderScreen(
                            articleId = entry.arguments?.getLong("articleId") ?: return@composable,
                            viewModel = libraryModel,
                            onBack = { navController.popBackStack() },
                        )
                    }
                    composable("sync") {
                        PairingScreen(
                            viewModel = libraryModel,
                            onBack = { navController.popBackStack() },
                        )
                    }
                }
                if (sharedUrl != null) {
                    ShareClipScreen(
                        url = sharedUrl,
                        container = container,
                        onFinish = onFinishShare,
                    )
                }
            }
        }
    }
}

private class LibraryViewModelFactory(private val container: AppContainer) :
    androidx.lifecycle.ViewModelProvider.Factory {
    @Suppress("UNCHECKED_CAST")
    override fun <T : androidx.lifecycle.ViewModel> create(modelClass: Class<T>): T {
        return LibraryViewModel(container.application) as T
    }
}