package com.linkvault.android.data

import androidx.room.Dao
import androidx.room.Insert
import androidx.room.OnConflictStrategy
import androidx.room.Query
import androidx.room.Update
import kotlinx.coroutines.flow.Flow

@Dao
interface ArticleDao {
    @Query("SELECT * FROM articles ORDER BY updated_at DESC, id DESC")
    fun observeAll(): Flow<List<ArticleEntity>>

    @Query("SELECT * FROM articles WHERE id = :id")
    fun observeById(id: Long): Flow<ArticleEntity?>

    @Query("SELECT * FROM articles WHERE id = :id")
    suspend fun getById(id: Long): ArticleEntity?

    @Query("SELECT * FROM articles WHERE remoteId = :remoteId LIMIT 1")
    suspend fun getByRemoteId(remoteId: Long): ArticleEntity?

    @Query("SELECT * FROM articles WHERE url = :url LIMIT 1")
    suspend fun getByUrl(url: String): ArticleEntity?

    @Query("SELECT * FROM articles WHERE sync_state = 'PENDING_PUSH' ORDER BY updated_at ASC")
    suspend fun getPendingPush(): List<ArticleEntity>

    @Query(
        """SELECT articles.* FROM articles
            JOIN article_fts ON articles.id = article_fts.rowid
            WHERE article_fts MATCH :query
            ORDER BY articles.updated_at DESC, articles.id DESC""",
    )
    fun search(query: String): Flow<List<ArticleEntity>>

    @Insert(onConflict = OnConflictStrategy.IGNORE)
    suspend fun insert(article: ArticleEntity): Long

    @Update
    suspend fun update(article: ArticleEntity)

    @Query("UPDATE articles SET read_progress = :progress WHERE id = :id")
    suspend fun updateProgress(id: Long, progress: Float)

    @Query(
        """UPDATE articles SET remoteId = :remoteId, sync_state = 'SYNCED'
            WHERE id = :id AND updated_at = :expectedUpdatedAt""",
    )
    suspend fun markSyncedIfUnchanged(id: Long, remoteId: Long, expectedUpdatedAt: String): Int
}