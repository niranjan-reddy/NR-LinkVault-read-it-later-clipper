package com.linkvault.android.sync

import com.jakewharton.retrofit2.converter.kotlinx.serialization.asConverterFactory
import kotlinx.serialization.SerialName
import kotlinx.serialization.Serializable
import okhttp3.MediaType.Companion.toMediaType
import retrofit2.Retrofit
import retrofit2.http.Body
import retrofit2.http.GET
import retrofit2.http.Header
import retrofit2.http.PATCH
import retrofit2.http.POST
import retrofit2.http.Path
import retrofit2.http.Query

@Serializable
data class ArticleDto(
    val id: Long,
    val url: String? = null,
    val title: String = "Untitled clip",
    val author: String? = null,
    @SerialName("site_name") val siteName: String? = null,
    @SerialName("content_markdown") val contentMarkdown: String = "",
    @SerialName("content_text") val contentText: String = "",
    @SerialName("user_notes") val userNotes: String = "",
    val tags: List<String> = emptyList(),
    @SerialName("is_read") val isRead: Boolean = false,
    @SerialName("is_favorite") val isFavorite: Boolean = false,
    @SerialName("is_archived") val isArchived: Boolean = false,
    @SerialName("read_time_min") val readTimeMin: Int = 1,
    @SerialName("created_at") val createdAt: String = "",
    @SerialName("updated_at") val updatedAt: String = "",
)

@Serializable
data class ArticlePageDto(
    val items: List<ArticleDto>,
    val total: Int,
    @SerialName("has_more") val hasMore: Boolean,
)

@Serializable
data class ClipRequest(
    val url: String? = null,
    val title: String,
    val author: String? = null,
    @SerialName("site_name") val siteName: String? = null,
    @SerialName("content_markdown") val contentMarkdown: String,
    @SerialName("content_text") val contentText: String,
    val tags: List<String>,
)

@Serializable
data class ClipResponse(val article: ArticleDto, val created: Boolean)

@Serializable
data class ArticlePatch(
    @SerialName("is_read") val isRead: Boolean,
    @SerialName("is_favorite") val isFavorite: Boolean,
    val tags: List<String>,
    @SerialName("user_notes") val userNotes: String,
)

interface SyncApi {
    @GET("articles")
    suspend fun articles(
        @Header("X-API-Key") apiKey: String,
        @Query("limit") limit: Int = 100,
        @Query("offset") offset: Int = 0,
        @Query("since") since: String? = null,
    ): ArticlePageDto

    @POST("clip")
    suspend fun clip(
        @Header("X-API-Key") apiKey: String,
        @Body request: ClipRequest,
    ): ClipResponse

    @PATCH("articles/{id}")
    suspend fun patch(
        @Header("X-API-Key") apiKey: String,
        @Path("id") id: Long,
        @Body patch: ArticlePatch,
    ): ArticleDto

    companion object {
        fun create(node: PairedNode): SyncApi {
            val parsed = PairingPayload(node.baseUrl, node.apiKey).validated()
            val json = kotlinx.serialization.json.Json {
                ignoreUnknownKeys = true
                encodeDefaults = true
            }
            return Retrofit.Builder()
                .baseUrl(parsed.url)
                .addConverterFactory(json.asConverterFactory("application/json".toMediaType()))
                .build()
                .create(SyncApi::class.java)
        }
    }
}