package com.example.facefinder

import org.junit.Assert.assertArrayEquals
import org.junit.Assert.assertEquals
import org.junit.Test

class FaceMathTest {
    @Test fun cosineIdenticalIsOne() {
        assertEquals(1f, cosineSimilarity(floatArrayOf(1f, 2f, 3f), floatArrayOf(1f, 2f, 3f)), 1e-5f)
    }

    @Test fun cosineOrthogonalIsZero() {
        assertEquals(0f, cosineSimilarity(floatArrayOf(1f, 0f), floatArrayOf(0f, 1f)), 1e-5f)
    }

    @Test fun cosineOppositeIsMinusOne() {
        assertEquals(-1f, cosineSimilarity(floatArrayOf(1f, 0f), floatArrayOf(-1f, 0f)), 1e-5f)
    }

    @Test fun cosineZeroVectorIsZero() {
        assertEquals(0f, cosineSimilarity(floatArrayOf(0f, 0f), floatArrayOf(1f, 1f)), 1e-5f)
    }

    @Test fun standardizeTwoLevels() {
        assertArrayEquals(floatArrayOf(-1f, 1f, -1f, 1f), standardize(floatArrayOf(0f, 255f, 0f, 255f)), 1e-5f)
    }

    @Test fun standardizeConstantNoNaN() {
        assertArrayEquals(floatArrayOf(0f, 0f, 0f, 0f), standardize(floatArrayOf(5f, 5f, 5f, 5f)), 1e-5f)
    }

    @Test fun expandInside() {
        assertEquals(Box(0f, 0f, 120f, 120f), expandAndClamp(Box(10f, 10f, 110f, 110f), 0.1f, 200, 200))
    }

    @Test fun expandClampsAtEdge() {
        assertEquals(Box(140f, 140f, 200f, 200f), expandAndClamp(Box(150f, 150f, 250f, 250f), 0.1f, 200, 200))
    }

    @Test fun mapFillCenter() {
        assertEquals(Box(120f, 300f, 420f, 600f), mapToView(Box(100f, 100f, 200f, 200f), 480, 640, 1080f, 1920f))
    }

    @Test fun scaleLandscapeDown() {
        assertEquals(1280 to 960, scaledSize(4000, 3000, 1280))
    }

    @Test fun scalePortraitDown() {
        assertEquals(960 to 1280, scaledSize(3000, 4000, 1280))
    }

    @Test fun scaleSmallUnchanged() {
        assertEquals(800 to 600, scaledSize(800, 600, 1280))
    }
}
