package com.example.facefinder

import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class MatchTrackerTest {
    private fun MatchTracker.see(id: Int?, match: Boolean, t: Long = 0) = update(listOf(id to match), t)

    @Test fun confirmsOnThirdMatch() {
        val m = MatchTracker()
        m.see(7, true)
        assertTrue(m.see(7, true).confirmedIds.isEmpty())
        val u = m.see(7, true)
        assertEquals(setOf(7), u.confirmedIds)
        assertTrue(u.fireAlert)
    }

    @Test fun twoOfFiveNotConfirmed() {
        val m = MatchTracker()
        listOf(true, false, true, false).forEach { m.see(1, it) }
        assertTrue(m.see(1, false).confirmedIds.isEmpty())
    }

    @Test fun windowSlides() {
        val m = MatchTracker()
        listOf(true, true, true, false, false).forEach { m.see(1, it) }
        // last five are now T,T,F,F,F
        assertTrue(m.see(1, false).confirmedIds.isEmpty())
    }

    @Test fun leavingFrameForgets() {
        val m = MatchTracker()
        m.see(1, true)
        m.see(1, true)
        repeat(5) { m.update(emptyList(), 0) }
        assertTrue(m.see(1, true).confirmedIds.isEmpty())
    }

    @Test fun oneMissedFrameKeepsHistory() {
        val m = MatchTracker()
        repeat(3) { m.see(1, true) }
        m.update(emptyList(), 0) // detector lost the face for one frame
        assertEquals(setOf(1), m.see(1, true).confirmedIds)
    }

    @Test fun nullIdNeverConfirms() {
        val m = MatchTracker()
        repeat(4) { m.see(null, true) }
        val u = m.see(null, true)
        assertTrue(u.confirmedIds.isEmpty())
        assertFalse(u.fireAlert)
    }

    @Test fun cooldownFiveSeconds() {
        val m = MatchTracker()
        m.see(1, true, 0)
        m.see(1, true, 0)
        assertTrue(m.see(1, true, 0).fireAlert)
        assertFalse(m.see(1, true, 1_000).fireAlert)
        assertTrue(m.see(1, true, 5_000).fireAlert)
    }
}
