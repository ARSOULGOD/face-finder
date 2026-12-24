package com.example.facefinder

/**
 * Decides when a face really is the person, and when to alert.
 * A face (by ML Kit tracking id) is confirmed once it matched in [needed] of its last [window] frames,
 * so one lucky frame can't trigger a false alarm. Alerts repeat at most every [cooldownMs].
 * Not thread-safe: call from the single camera-analysis thread.
 */
class MatchTracker(
    private val window: Int = 5,
    private val needed: Int = 3,
    private val cooldownMs: Long = 5_000,
) {
    data class Update(val confirmedIds: Set<Int>, val fireAlert: Boolean)

    private val history = HashMap<Int, ArrayDeque<Boolean>>()
    private var lastAlertMs: Long? = null

    fun update(observations: List<Pair<Int?, Boolean>>, nowMs: Long): Update {
        val present = observations.mapNotNull { it.first }.toSet()
        // A face missing from this frame counts as a non-match, so one dropped frame doesn't wipe its history.
        for (id in history.keys - present) history.getValue(id).push(false)
        for ((id, match) in observations) {
            if (id == null) continue // no tracking id: can't follow it across frames, so never confirm
            history.getOrPut(id) { ArrayDeque() }.push(match)
        }
        // Forget faces that are gone and have no match left in their window.
        history.entries.removeAll { (id, frames) -> id !in present && frames.none { it } }
        val confirmed = history.filterValues { frames -> frames.count { it } >= needed }.keys.toSet()
        val last = lastAlertMs
        val fire = confirmed.isNotEmpty() && (last == null || nowMs - last >= cooldownMs)
        if (fire) lastAlertMs = nowMs
        return Update(confirmed, fire)
    }

    private fun ArrayDeque<Boolean>.push(match: Boolean) {
        addLast(match)
        if (size > window) removeFirst()
    }
}
