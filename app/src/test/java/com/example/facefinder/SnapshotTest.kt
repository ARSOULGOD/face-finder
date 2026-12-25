package com.example.facefinder

import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Test

class SnapshotTest {
    private val box = Box(0f, 0f, 10f, 10f)

    @Test fun newestFirst() {
        assertEquals(listOf(3, 2, 1), listOf(2, 1).pushNewest(3, max = 10))
    }

    @Test fun keepsAtMostMax() {
        val full = (10 downTo 1).toList()
        assertEquals((11 downTo 2).toList(), full.pushNewest(11, max = 10))
    }

    @Test fun noAlertNoSnapshot() {
        assertNull(snapshotScore(alert = false, faces = listOf(ShownFace(box, 0.8f, confirmed = true)), threshold = 0.6f))
    }

    @Test fun alertWithoutVisibleMatchNoSnapshot() {
        assertNull(snapshotScore(alert = true, faces = listOf(ShownFace(box, 0.9f, confirmed = false)), threshold = 0.6f))
    }

    @Test fun alertTakesBestConfirmedScore() {
        val faces = listOf(
            ShownFace(box, 0.95f, confirmed = false),
            ShownFace(box, 0.71f, confirmed = true),
            ShownFace(box, 0.74f, confirmed = true),
        )
        assertEquals(0.74f, snapshotScore(alert = true, faces = faces, threshold = 0.6f)!!, 0f)
    }

    // Seen on the phone: a blurry confirmed frame scoring 0.57 under a 0.60 threshold made a snapshot.
    @Test fun alertSkipsFrameThatDoesNotMatchOnItsOwn() {
        assertNull(snapshotScore(alert = true, faces = listOf(ShownFace(box, 0.57f, confirmed = true)), threshold = 0.6f))
    }
}
