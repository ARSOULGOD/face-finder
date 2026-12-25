package com.example.facefinder

import android.content.Context
import android.graphics.Bitmap
import com.google.android.gms.tasks.Tasks
import com.google.mlkit.vision.common.InputImage
import com.google.mlkit.vision.face.Face
import com.google.mlkit.vision.face.FaceDetection
import com.google.mlkit.vision.face.FaceDetector
import com.google.mlkit.vision.face.FaceDetectorOptions
import java.io.Closeable

/** One face seen in a camera frame. [box] is in frame-bitmap pixels. */
data class FaceHit(val trackingId: Int?, val box: Box, val similarity: Float)

sealed interface ReferenceResult {
    data object NoFace : ReferenceResult
    data class Found(val face: Bitmap, val embedding: FloatArray, val faceCount: Int) : ReferenceResult
}

/**
 * ML Kit finds the faces, [FaceEmbedder] turns each one into numbers, cosine similarity compares them.
 * Both functions block (they wait on ML Kit): never call them on the main thread.
 */
class FacePipeline(context: Context) : Closeable {
    private val embedder = FaceEmbedder(context)
    private val photoDetector = FaceDetection.getClient(
        FaceDetectorOptions.Builder()
            .setPerformanceMode(FaceDetectorOptions.PERFORMANCE_MODE_ACCURATE)
            .build(),
    )
    private val liveDetector = FaceDetection.getClient(
        FaceDetectorOptions.Builder()
            .setPerformanceMode(FaceDetectorOptions.PERFORMANCE_MODE_FAST)
            .enableTracking()
            .build(),
    )

    /** Finds the largest face in the reference photo and makes its fingerprint. */
    fun reference(photo: Bitmap): ReferenceResult {
        val faces = detect(photoDetector, photo)
        val largest = faces.maxByOrNull { it.area() } ?: return ReferenceResult.NoFace
        val face = crop(photo, largest) ?: return ReferenceResult.NoFace
        return ReferenceResult.Found(face, embedder.embed(face), faces.size)
    }

    /** Compares the largest faces in a camera frame against the reference fingerprints (best match wins). */
    fun search(frame: Bitmap, references: List<FloatArray>): List<FaceHit> =
        detect(liveDetector, frame)
            .sortedByDescending { it.area() }
            .take(MAX_FACES_PER_FRAME) // keeps a crowded room from slowing every frame down
            .mapNotNull { face ->
                val crop = crop(frame, face) ?: return@mapNotNull null
                FaceHit(face.trackingId, face.box(), bestSimilarity(embedder.embed(crop), references))
            }

    override fun close() {
        photoDetector.close()
        liveDetector.close()
        embedder.close()
    }

    private fun detect(detector: FaceDetector, bitmap: Bitmap): List<Face> =
        Tasks.await(detector.process(InputImage.fromBitmap(bitmap, 0)))

    /** Face plus a margin, kept inside the image; null if nothing of the face is inside it. */
    private fun crop(bitmap: Bitmap, face: Face): Bitmap? {
        val box = expandAndClamp(face.box(), CROP_MARGIN, bitmap.width, bitmap.height)
        val width = box.width.toInt()
        val height = box.height.toInt()
        if (width < 1 || height < 1) return null
        return Bitmap.createBitmap(bitmap, box.left.toInt(), box.top.toInt(), width, height)
    }

    private fun Face.box() =
        Box(boundingBox.left.toFloat(), boundingBox.top.toFloat(), boundingBox.right.toFloat(), boundingBox.bottom.toFloat())

    private fun Face.area() = boundingBox.width() * boundingBox.height()

    private companion object {
        const val MAX_FACES_PER_FRAME = 3
        const val CROP_MARGIN = 0.1f
    }
}
