package com.linkvault.android

import android.content.Intent
import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.setValue
import com.linkvault.android.ui.LinkVaultRoot

class MainActivity : ComponentActivity() {
    private var sharedUrl by mutableStateOf<String?>(null)

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        sharedUrl = intent.sharedUrl()
        setContent {
            val container = (application as LinkVaultApplication).container
            LinkVaultRoot(
                container = container,
                sharedUrl = sharedUrl,
                onFinishShare = { finish() },
            )
        }
    }

    override fun onNewIntent(intent: Intent) {
        super.onNewIntent(intent)
        setIntent(intent)
        sharedUrl = intent.sharedUrl()
    }

    private fun Intent.sharedUrl(): String? {
        if (action != Intent.ACTION_SEND || type != "text/plain") return null
        val text = getCharSequenceExtra(Intent.EXTRA_TEXT)?.toString().orEmpty()
        return Regex("https?://[^\\s<>\\\"]+", RegexOption.IGNORE_CASE)
            .find(text)
            ?.value
            ?.trimEnd('.', ',', ')', ']', '}', ';')
    }
}