package com.example.facefinder

/** One face to draw on screen. [box] is in frame-bitmap pixels. */
data class ShownFace(val box: Box, val similarity: Float, val confirmed: Boolean)

/** Result of analysing one camera frame, handed from the camera thread to the UI. */
data class SearchFrame(
    val imageWidth: Int,
    val imageHeight: Int,
    val faces: List<ShownFace>,
    val alert: Boolean,
    val snapshot: Snapshot? = null,
) {
    val found: Boolean get() = faces.any { it.confirmed }
}
