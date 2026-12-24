package com.example.facefinder

import kotlin.math.max
import kotlin.math.roundToInt
import kotlin.math.sqrt

/** Rectangle in pixels. Plain Kotlin, not android.graphics.Rect, so JVM unit tests can use it. */
data class Box(val left: Float, val top: Float, val right: Float, val bottom: Float) {
    val width: Float get() = right - left
    val height: Float get() = bottom - top
}

/** 1 = same direction, 0 = unrelated, -1 = opposite. 0 if either vector is all zeros. */
fun cosineSimilarity(a: FloatArray, b: FloatArray): Float {
    require(a.size == b.size) { "Vectors differ in size: ${a.size} vs ${b.size}" }
    var dot = 0.0
    var normA = 0.0
    var normB = 0.0
    for (i in a.indices) {
        dot += a[i] * b[i]
        normA += a[i] * a[i]
        normB += b[i] * b[i]
    }
    if (normA == 0.0 || normB == 0.0) return 0f
    return (dot / (sqrt(normA) * sqrt(normB))).toFloat()
}

/** FaceNet input normalisation: (x - mean) / max(std, 1/sqrt(n)), std = population std. */
fun standardize(pixels: FloatArray): FloatArray {
    val n = pixels.size
    val mean = pixels.average()
    var sumSq = 0.0
    for (p in pixels) sumSq += (p - mean) * (p - mean)
    val std = max(sqrt(sumSq / n), 1.0 / sqrt(n.toDouble()))
    return FloatArray(n) { ((pixels[it] - mean) / std).toFloat() }
}

/** Grows each side by [margin] of the box size, then keeps it inside a maxWidth x maxHeight image. */
fun expandAndClamp(box: Box, margin: Float, maxWidth: Int, maxHeight: Int): Box {
    val dx = box.width * margin
    val dy = box.height * margin
    return Box(
        (box.left - dx).coerceIn(0f, maxWidth.toFloat()),
        (box.top - dy).coerceIn(0f, maxHeight.toFloat()),
        (box.right + dx).coerceIn(0f, maxWidth.toFloat()),
        (box.bottom + dy).coerceIn(0f, maxHeight.toFloat()),
    )
}

/** Image pixels to on-screen pixels for PreviewView's default FILL_CENTER scaling. */
fun mapToView(box: Box, imageWidth: Int, imageHeight: Int, viewWidth: Float, viewHeight: Float): Box {
    val scale = max(viewWidth / imageWidth, viewHeight / imageHeight)
    val dx = (viewWidth - imageWidth * scale) / 2
    val dy = (viewHeight - imageHeight * scale) / 2
    return Box(box.left * scale + dx, box.top * scale + dy, box.right * scale + dx, box.bottom * scale + dy)
}

/** Size that fits within maxSide on the long edge, keeping the aspect ratio; never upscales. */
fun scaledSize(width: Int, height: Int, maxSide: Int): Pair<Int, Int> {
    val longest = max(width, height)
    if (longest <= maxSide) return width to height
    val scale = maxSide.toFloat() / longest
    return (width * scale).roundToInt() to (height * scale).roundToInt()
}
