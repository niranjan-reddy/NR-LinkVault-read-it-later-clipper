package com.linkvault.android.engine

import com.linkvault.android.data.SyncState
import kotlinx.coroutines.runBlocking
import okhttp3.OkHttpClient
import okhttp3.mockwebserver.MockResponse
import okhttp3.mockwebserver.MockWebServer
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class OnDeviceClipperTest {
    @Test
    fun extractsReadablePageMetadataAndRemovesNavigation() = runBlocking {
        val server = MockWebServer()
        server.enqueue(
            MockResponse().setBody(
                """<!doctype html><html><head><title>Fallback</title>
                    <meta property="og:title" content="A Python Tutorial">
                    <meta name="author" content="Ada Lovelace">
                    <meta property="og:site_name" content="Example"></head>
                    <body><nav>Navigation noise</nav><article>
                    <h1>A Python Tutorial</h1><p>Learn Python and build tools.</p>
                    <script>advertising noise</script><pre>print('offline')</pre>
                    </article><footer>Footer noise</footer></body></html>""",
            ),
        )
        server.start()
        try {
            val article = OnDeviceClipper(OkHttpClient()).clipUrl(server.url("/story").toString())
            assertEquals("A Python Tutorial", article.title)
            assertEquals("Ada Lovelace", article.author)
            assertEquals("Example", article.siteName)
            assertTrue(article.contentText.contains("Learn Python"))
            assertFalse(article.contentText.contains("Navigation noise"))
            assertFalse(article.contentText.contains("advertising noise"))
            assertTrue(article.contentMarkdown.contains("```"))
            assertEquals(SyncState.PENDING_PUSH, article.syncState)
            assertTrue(article.readTimeMin >= 1)
        } finally {
            server.shutdown()
        }
    }

    @Test
    fun offlineNoteDoesNotNeedNetworkAndGetsTags() = runBlocking {
        val article = OnDeviceClipper().clipOfflineText("fun main() { println(\"hello\") }", "Kotlin sample", isCode = true)
        assertEquals(null, article.url)
        assertTrue(article.tags.contains("kotlin"))
        assertTrue(article.tags.contains("code"))
        assertEquals(SyncState.PENDING_PUSH, article.syncState)
        assertEquals(1, article.readTimeMin)
    }
}