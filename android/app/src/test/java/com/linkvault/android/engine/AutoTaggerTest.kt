package com.linkvault.android.engine

import org.junit.Assert.assertTrue
import org.junit.Test

class AutoTaggerTest {
    @Test
    fun detectsProgrammingDomainsAndSuggestsKeywordsOffline() {
        val tags = AutoTagger.suggest(
            "https://github.com/example/project",
            "Python tutorial",
            "A step-by-step tutorial about Python packaging and offline tools.",
        )
        assertTrue(tags.contains("python"))
        assertTrue(tags.contains("github"))
        assertTrue(tags.contains("tutorial"))
        assertTrue(tags.contains("packaging"))
    }
}