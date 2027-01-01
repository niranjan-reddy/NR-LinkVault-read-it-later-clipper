package com.linkvault.android.data

import android.content.Context
import androidx.room.Room
import androidx.test.core.app.ApplicationProvider
import androidx.test.ext.junit.runners.AndroidJUnit4
import kotlinx.coroutines.flow.first
import kotlinx.coroutines.runBlocking
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test
import org.junit.runner.RunWith
import java.time.Instant

@RunWith(AndroidJUnit4::class)
class ArticleDaoTest {
    @Test
    fun ftsIndexTracksInsertedAndUpdatedArticleFields() = runBlocking {
        val context = ApplicationProvider.getApplicationContext<Context>()
        val database = Room.inMemoryDatabaseBuilder(context, LinkVaultDatabase::class.java)
            .allowMainThreadQueries()
            .build()
        try {
            val dao = database.articleDao()
            val now = Instant.now().toString()
            val id = dao.insert(
                ArticleEntity(
                    url = "https://example.test/room",
                    title = "Room article",
                    contentText = "searchable offline text",
                    tags = "[\"database\"]",
                    userNotes = "remember Room",
                    createdAt = now,
                    updatedAt = now,
                ),
            )
            assertTrue(id > 0)
            assertEquals(1, dao.search("\"offline\"").first().size)

            val original = dao.getById(id) ?: error("Inserted article not found")
            dao.update(original.copy(contentText = "fresh index wording", updatedAt = Instant.now().toString()))
            assertTrue(dao.search("\"offline\"").first().isEmpty())
            assertEquals("Room article", dao.search("\"fresh\"").first().single().title)
        } finally {
            database.close()
        }
    }
}