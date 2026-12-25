package com.example.facefinder

import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Test

class MultiPhotoTest {
    @Test fun bestSimilarityTakesMax() {
        val live = floatArrayOf(1f, 0f)
        val refs = listOf(floatArrayOf(0f, 1f), floatArrayOf(1f, 1f), floatArrayOf(1f, 0f))
        assertEquals(1f, bestSimilarity(live, refs), 1e-6f)
    }

    @Test fun bestSimilaritySingleEqualsCosine() {
        val live = floatArrayOf(1f, 2f, 3f)
        val ref = floatArrayOf(3f, 2f, 1f)
        assertEquals(cosineSimilarity(live, ref), bestSimilarity(live, listOf(ref)), 0f)
    }

    @Test fun singlePhotoOneFaceSaysNothing() {
        assertNull(photoSummary(picked = 1, faceCounts = listOf(1)))
    }

    @Test fun singleGroupPhotoKeepsOldMessage() {
        assertEquals("Found 3 faces, using the largest one.", photoSummary(picked = 1, faceCounts = listOf(3)))
    }

    @Test fun skippedPhotosAreCounted() {
        assertEquals(
            "Using 2 of 3 photos; 1 had no face or couldn't be opened.",
            photoSummary(picked = 3, faceCounts = listOf(1, 1)),
        )
    }

    @Test fun groupPhotosAmongSeveral() {
        assertEquals(
            "2 photos had several faces; using the largest face in each.",
            photoSummary(picked = 3, faceCounts = listOf(2, 1, 4)),
        )
    }
}
