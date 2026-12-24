package com.example.facefinder

import android.content.Context
import android.graphics.Bitmap
import org.tensorflow.lite.Interpreter
import java.io.Closeable
import java.io.FileInputStream
import java.nio.ByteBuffer
import java.nio.ByteOrder
import java.nio.channels.FileChannel

/** Turns a cropped face into 512 numbers with FaceNet. Photos of the same person give similar numbers. */
class FaceEmbedder(context: Context) : Closeable {
    private val interpreter: Interpreter

    init {
        // Memory-mapped (needs the asset stored uncompressed, see noCompress in app/build.gradle.kts).
        val model = context.assets.openFd(MODEL_FILE).use { fd ->
            FileInputStream(fd.fileDescriptor).channel.use { channel ->
                channel.map(FileChannel.MapMode.READ_ONLY, fd.startOffset, fd.declaredLength)
            }
        }
        interpreter = Interpreter(model, Interpreter.Options().setNumThreads(4))
        check(
            interpreter.getInputTensor(0).shape().contentEquals(intArrayOf(1, SIZE, SIZE, 3)) &&
                interpreter.getOutputTensor(0).shape().contentEquals(intArrayOf(1, EMBEDDING_SIZE)),
        ) { "Wrong model file: expected $MODEL_FILE" }
    }

    /** Interpreter is not thread-safe, hence synchronized. */
    @Synchronized
    fun embed(face: Bitmap): FloatArray {
        val scaled = Bitmap.createScaledBitmap(face, SIZE, SIZE, true)
        val argb = IntArray(SIZE * SIZE)
        scaled.getPixels(argb, 0, SIZE, 0, 0, SIZE, SIZE)
        val rgb = FloatArray(SIZE * SIZE * 3)
        for (i in argb.indices) {
            val p = argb[i]
            rgb[i * 3] = ((p shr 16) and 0xFF).toFloat()
            rgb[i * 3 + 1] = ((p shr 8) and 0xFF).toFloat()
            rgb[i * 3 + 2] = (p and 0xFF).toFloat()
        }
        val input = ByteBuffer.allocateDirect(rgb.size * 4).order(ByteOrder.nativeOrder())
        input.asFloatBuffer().put(standardize(rgb))
        val output = Array(1) { FloatArray(EMBEDDING_SIZE) }
        interpreter.run(input, output)
        return output[0]
    }

    @Synchronized
    override fun close() = interpreter.close()

    private companion object {
        const val MODEL_FILE = "facenet_512.tflite"
        const val SIZE = 160
        const val EMBEDDING_SIZE = 512
    }
}
