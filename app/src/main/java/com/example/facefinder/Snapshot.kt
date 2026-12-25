package com.example.facefinder

import android.graphics.Bitmap
import android.graphics.Canvas
import android.graphics.Paint
import java.time.LocalTime

/** A camera frame kept at the moment the chosen person was found. Held in memory only. */
data class Snapshot(val image: Bitmap, val time: LocalTime, val score: Float)

/** Newest first, at most [max] items. */
fun <T> List<T>.pushNewest(item: T, max: Int): List<T> = (listOf(item) + this).take(max)

/**
 * Score to record for a snapshot of this frame, or null when none should be taken: no alert, or the
 * person is not matching in this very frame (briefly out of view or blurred; the 3-of-5 rule keeps
 * them "found" through such frames, but a snapshot is meant as proof).
 */
fun snapshotScore(alert: Boolean, faces: List<ShownFace>, threshold: Float): Float? =
    if (alert) faces.filter { it.confirmed && it.similarity >= threshold }.maxOfOrNull { it.similarity } else null

/** Copy of [frame] with a green box and "name score" drawn on each confirmed face, like the live view. */
fun annotate(frame: Bitmap, faces: List<ShownFace>, name: String): Bitmap {
    val copy = frame.copy(Bitmap.Config.ARGB_8888, true)
    val canvas = Canvas(copy)
    val unit = copy.width / 120f // about 4 px on a 480-px-wide frame
    val green = 0xFF2ECC71.toInt() // same green as the live box
    val boxPaint = Paint().apply { color = green; style = Paint.Style.STROKE; strokeWidth = unit }
    val textPaint = Paint(Paint.ANTI_ALIAS_FLAG).apply { color = green; textSize = unit * 5 }
    val shade = Paint().apply { color = 0x80000000.toInt() }
    for (face in faces.filter { it.confirmed }) {
        val b = face.box
        canvas.drawRect(b.left, b.top, b.right, b.bottom, boxPaint)
        val label = "$name ${"%.2f".format(face.similarity)}" // name stays out of the format string
        val top = (b.top - textPaint.textSize - unit).coerceAtLeast(0f)
        canvas.drawRect(b.left, top, b.left + textPaint.measureText(label) + unit, top + textPaint.textSize + unit, shade)
        canvas.drawText(label, b.left + unit / 2, top + textPaint.textSize, textPaint)
    }
    return copy
}
