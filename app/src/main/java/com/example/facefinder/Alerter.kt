package com.example.facefinder

import android.content.Context
import android.media.AudioManager
import android.media.ToneGenerator
import android.os.VibrationEffect
import android.os.Vibrator
import java.io.Closeable

/** Vibrates and beeps when the person is found. */
class Alerter(context: Context) : Closeable {
    private val vibrator = context.getSystemService(Vibrator::class.java)

    // Can fail to initialise on some devices; the app still works without the beep.
    private val tone = runCatching { ToneGenerator(AudioManager.STREAM_NOTIFICATION, 100) }.getOrNull()

    fun alert() {
        vibrator?.vibrate(VibrationEffect.createOneShot(300, VibrationEffect.DEFAULT_AMPLITUDE))
        tone?.startTone(ToneGenerator.TONE_PROP_BEEP, 200)
    }

    override fun close() {
        tone?.release()
    }
}
