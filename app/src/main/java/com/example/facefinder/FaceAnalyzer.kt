package com.example.facefinder

import android.graphics.Bitmap
import android.graphics.Matrix
import android.os.SystemClock
import android.util.Log
import androidx.camera.core.ImageAnalysis
import androidx.camera.core.ImageProxy
import java.time.LocalTime

/**
 * Runs on CameraX's analysis thread for each frame: find faces, compare with the reference,
 * apply the 3-of-5 rule, and hand the result to the UI. Frames arriving while one is being
 * processed are dropped by CameraX (keep-only-latest), so the preview never lags.
 */
class FaceAnalyzer(
    private val pipeline: FacePipeline,
    private val references: List<FloatArray>,
    private val name: String,
    private val threshold: () -> Float,
    private val onFrame: (SearchFrame) -> Unit,
    private val tracker: MatchTracker = MatchTracker(),
    private val clock: () -> Long = SystemClock::elapsedRealtime,
) : ImageAnalysis.Analyzer {

    override fun analyze(image: ImageProxy) {
        try {
            val frame = upright(image.toBitmap(), image.imageInfo.rotationDegrees)
            val hits = pipeline.search(frame, references)
            val limit = threshold()
            val update = tracker.update(hits.map { it.trackingId to (it.similarity >= limit) }, clock())
            val faces = hits.map { hit ->
                ShownFace(hit.box, hit.similarity, hit.trackingId != null && hit.trackingId in update.confirmedIds)
            }
            val snapshot = snapshotScore(update.fireAlert, faces, limit)?.let { Snapshot(annotate(frame, faces, name), LocalTime.now(), it) }
            onFrame(SearchFrame(frame.width, frame.height, faces, update.fireAlert, snapshot))
        } catch (e: Exception) {
            Log.w("FaceFinder", "Skipped a frame", e) // one bad frame must not stop the search
        } finally {
            image.close()
        }
    }

    private fun upright(bitmap: Bitmap, degrees: Int): Bitmap {
        if (degrees == 0) return bitmap
        val rotation = Matrix().apply { postRotate(degrees.toFloat()) }
        return Bitmap.createBitmap(bitmap, 0, 0, bitmap.width, bitmap.height, rotation, true)
    }
}
