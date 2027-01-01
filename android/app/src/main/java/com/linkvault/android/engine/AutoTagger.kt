package com.linkvault.android.engine

import java.net.URI
import java.util.Locale

object AutoTagger {
    private val languageRules = mapOf(
        "python" to listOf("python", "pip install", "def ", "import pandas"),
        "kotlin" to listOf("kotlin", "jetpack compose", "suspend fun", "fun main("),
        "rust" to listOf("rust", "cargo", "fn main(", "impl "),
        "typescript" to listOf("typescript", "interface ", " as const", "npm install"),
        "linux" to listOf("linux", "systemd", "bash", "kernel"),
        "docker" to listOf("docker", "dockerfile", "container image", "docker compose"),
    )

    private val stopWords = setOf(
        "about", "after", "also", "because", "been", "before", "being", "between", "could",
        "does", "during", "each", "from", "have", "into", "more", "most", "other", "over",
        "same", "should", "some", "such", "than", "that", "their", "them", "then", "there",
        "these", "they", "this", "those", "through", "under", "very", "what", "when", "where",
        "which", "while", "with", "would", "your", "http", "https", "www",
    )

    fun suggest(url: String?, title: String, text: String): List<String> {
        val lower = "$title\n$text".lowercase(Locale.ROOT)
        val tags = linkedSetOf<String>()
        languageRules.forEach { (tag, terms) ->
            if (terms.any(lower::contains)) tags += tag
        }
        val host = runCatching { url?.let { URI(it).host?.lowercase(Locale.ROOT) }.orEmpty() }.getOrDefault("")
        when {
            host.contains("github.com") -> tags += "github"
            host.contains("arxiv.org") -> tags += "arxiv"
        }
        if (
            host.startsWith("docs.") || host.startsWith("developer.") || host.contains("readthedocs") ||
            host == "docs.rs" || lower.contains("documentation") || lower.contains("api reference")
        ) tags += "documentation"
        if (host.contains("tutorial") || lower.contains("tutorial") || lower.contains("step-by-step")) tags += "tutorial"

        val keywords = Regex("[a-z][a-z0-9+#.-]{3,}")
            .findAll(lower)
            .map { it.value.trim('.', '-', '+', '#') }
            .filter { it.length > 3 && it !in stopWords }
            .groupingBy { it }
            .eachCount()
            .entries
            .sortedWith(compareByDescending<Map.Entry<String, Int>> { it.value }.thenBy { it.key })
            .map { it.key }
            .filterNot(tags::contains)
            .take(5)
        tags.addAll(keywords)
        return tags.toList()
    }
}