package com.linkvault.android.engine

import com.linkvault.android.data.ArticleEntity
import com.linkvault.android.data.SyncState
import kotlinx.serialization.encodeToString
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import okhttp3.OkHttpClient
import okhttp3.Request
import okio.Buffer
import org.jsoup.Jsoup
import org.jsoup.nodes.Element
import java.io.IOException
import java.net.URI
import java.nio.charset.StandardCharsets
import java.time.Instant
import java.util.concurrent.TimeUnit
import kotlin.math.ceil

class OnDeviceClipper(
    private val client: OkHttpClient = defaultClient(),
) {
    suspend fun clipUrl(rawUrl: String): ArticleEntity = withContext(Dispatchers.IO) {
        val uri = URI(rawUrl.trim())
        require(uri.scheme.equals("http", ignoreCase = true) || uri.scheme.equals("https", ignoreCase = true)) {
            "Only HTTP and HTTPS links can be clipped"
        }
        val request = Request.Builder()
            .url(uri.toASCIIString())
            .header("User-Agent", USER_AGENT)
            .get()
            .build()
        client.newCall(request).execute().use { response ->
            if (!response.isSuccessful) throw IOException("The page returned HTTP ${response.code}")
            val body = response.body ?: throw IOException("The page had no response body")
            if (body.contentLength() > MAX_PAGE_BYTES) throw IOException("The page is larger than 5 MB")
            val buffer = Buffer()
            var total = 0L
            body.source().use { source ->
                while (total <= MAX_PAGE_BYTES) {
                    val read = source.read(buffer, minOf(8192L, MAX_PAGE_BYTES + 1 - total))
                    if (read == -1L) break
                    total += read
                }
            }
            if (total > MAX_PAGE_BYTES) throw IOException("The page is larger than 5 MB")
            val charset = body.contentType()?.charset(StandardCharsets.UTF_8) ?: StandardCharsets.UTF_8
            val html = buffer.readString(charset)
            extract(html, uri.toASCIIString())
        }
    }

    suspend fun clipOfflineText(text: String, title: String? = null, isCode: Boolean = false): ArticleEntity =
        withContext(Dispatchers.Default) {
            val body = text.trim()
            require(body.isNotEmpty()) { "Add some text before saving an offline note" }
            val resolvedTitle = title?.trim()?.takeIf(String::isNotEmpty)
                ?: body.lineSequence().first().take(100)
            val now = Instant.now().toString()
            val tags = AutoTagger.suggest(null, resolvedTitle, body).toMutableList()
            if (isCode && "code" !in tags) tags.add(0, "code")
            ArticleEntity(
                title = resolvedTitle,
                contentMarkdown = body,
                contentText = body,
                tags = kotlinx.serialization.json.Json.encodeToString(tags.distinct()),
                readTimeMin = estimateReadTime(body),
                syncState = SyncState.PENDING_PUSH,
                createdAt = now,
                updatedAt = now,
            )
        }

    private fun extract(html: String, url: String): ArticleEntity {
        val document = Jsoup.parse(html, url)
        document.select("script, style, noscript, nav, header, footer, aside, form, iframe, svg, .advertisement, .ads, [aria-hidden=true]")
            .remove()
        val title = metadata(document, "meta[property=og:title]", "content")
            ?: document.title().takeIf(String::isNotBlank)
            ?: "Untitled clip"
        val author = metadata(document, "meta[name=author]", "content")
            ?: metadata(document, "meta[property=article:author]", "content")
        val siteName = metadata(document, "meta[property=og:site_name]", "content")
            ?: runCatching { URI(url).host?.removePrefix("www.") }.getOrNull()
        val root = document.selectFirst("article")
            ?: document.selectFirst("main")
            ?: document.body()
            ?: document
        val content = root.text().trim().ifBlank { document.body()?.text().orEmpty() }
        val markdown = toMarkdown(root)
        val tags = AutoTagger.suggest(url, title, content)
        val now = Instant.now().toString()
        return ArticleEntity(
            url = url,
            title = title,
            author = author,
            siteName = siteName,
            contentMarkdown = markdown.ifBlank { content },
            contentText = content,
            tags = kotlinx.serialization.json.Json.encodeToString(tags),
            readTimeMin = estimateReadTime(content),
            syncState = SyncState.PENDING_PUSH,
            createdAt = now,
            updatedAt = now,
        )
    }

    private fun metadata(document: org.jsoup.nodes.Document, selector: String, attribute: String): String? =
        document.selectFirst(selector)?.attr(attribute)?.trim()?.takeIf(String::isNotEmpty)

    private fun toMarkdown(root: Element): String {
        val blocks = root.select("h1, h2, h3, h4, p, pre, blockquote, li")
        return blocks.joinToString("\n\n") { element ->
            val text = element.text().trim()
            if (text.isEmpty()) return@joinToString ""
            when (element.tagName()) {
                "h1" -> "# $text"
                "h2" -> "## $text"
                "h3" -> "### $text"
                "h4" -> "#### $text"
                "pre" -> "```\n${element.text().trim()}\n```"
                "blockquote" -> text.lines().joinToString("\n") { "> $it" }
                "li" -> "- $text"
                else -> text
            }
        }.trim()
    }

    companion object {
        private const val MAX_PAGE_BYTES = 5L * 1024 * 1024
        private const val USER_AGENT = "LinkVaultAndroid/1.0 (offline reader)"

        fun estimateReadTime(text: String): Int = ceil(text.trim().split(Regex("\\s+")).size / 220.0)
            .toInt()
            .coerceAtLeast(1)

        fun defaultClient(): OkHttpClient = OkHttpClient.Builder()
            .connectTimeout(15, TimeUnit.SECONDS)
            .readTimeout(25, TimeUnit.SECONDS)
            .followRedirects(true)
            .build()
    }
}