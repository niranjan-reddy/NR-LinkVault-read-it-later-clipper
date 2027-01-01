package com.linkvault.android.ui

import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Test

class LibraryViewModelTest {
    @Test
    fun buildsPunctuationSafeAndEmptySearchExpressions() {
        assertEquals("\"full\" AND \"text\" AND \"search\"", LibraryViewModel.makeFtsQuery("full-text search!"))
        assertNull(LibraryViewModel.makeFtsQuery(" *** "))
    }
}