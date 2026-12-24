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
        // Faces that left the frame are forgotten; if they come back they start over.
        history.keys.retainAll(observations.mapNotNull { it.first }.toSet())
        for ((id, match) in observations) {
            if (id == null) continue // no tracking id: can't follow it across frames, so never confirm
            val frames = history.getOrPut(id) { ArrayDeque() }
            frames.addLast(match)
            if (frames.size > window) frames.removeFirst()
        }
        val confirmed = history.filterValues { frames -> frames.count { it } >= needed }.keys.toSet()
        val last = lastAlertMs
        val fire = confirmed.isNotEmpty() && (last == null || nowMs - last >= cooldownMs)
        if (fire) lastAlertMs = nowMs
        return Update(confirmed, fire)
    }
}
