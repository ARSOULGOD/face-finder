package com.example.facefinder

/** Best match of a live face against each reference photo, so a side view can match the side photo. */
fun bestSimilarity(embedding: FloatArray, references: List<FloatArray>): Float =
    references.maxOf { cosineSimilarity(embedding, it) }

/**
 * Note shown under the chosen faces, or null when there is nothing to say.
 * [faceCounts] has one entry per usable photo: how many faces it had (the largest is used).
 */
fun photoSummary(picked: Int, faceCounts: List<Int>): String? {
    if (picked == 1) return faceCounts.single().takeIf { it > 1 }?.let { "Found $it faces, using the largest one." }
    val lines = buildList {
        val skipped = picked - faceCounts.size
        if (skipped > 0) add("Using ${faceCounts.size} of $picked photos; $skipped had no face or couldn't be opened.")
        when (val group = faceCounts.count { it > 1 }) {
            0 -> Unit
            1 -> add("1 photo had several faces; using the largest one.")
            else -> add("$group photos had several faces; using the largest face in each.")
        }
    }
    return lines.joinToString("\n").ifEmpty { null }
}
