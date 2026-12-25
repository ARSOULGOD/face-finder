package com.example.facefinder

import android.app.Application
import android.graphics.Bitmap
import android.graphics.ImageDecoder
import android.net.Uri
import android.util.Log
import androidx.lifecycle.AndroidViewModel
import androidx.lifecycle.viewModelScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch
import java.util.concurrent.ExecutionException

/** The person being searched for. */
data class Reference(val name: String, val face: Bitmap, val embedding: FloatArray)

sealed interface PickState {
    data object Idle : PickState
    data object Working : PickState
    data class Error(val message: String) : PickState
    data class Ready(val face: Bitmap, val embedding: FloatArray, val faceCount: Int) : PickState
}

class FaceFinderViewModel(app: Application) : AndroidViewModel(app) {
    private val pipelineDelegate = lazy { FacePipeline(app) }
    val pipeline: FacePipeline by pipelineDelegate

    private val _pickState = MutableStateFlow<PickState>(PickState.Idle)
    val pickState: StateFlow<PickState> = _pickState.asStateFlow()

    /** Non-null while searching. */
    private val _reference = MutableStateFlow<Reference?>(null)
    val reference: StateFlow<Reference?> = _reference.asStateFlow()

    val threshold = MutableStateFlow(DEFAULT_THRESHOLD)

    private val _frame = MutableStateFlow<SearchFrame?>(null)
    val frame: StateFlow<SearchFrame?> = _frame.asStateFlow()

    /** Moments the person was found, newest first. Memory only: never written to storage. */
    private val _snapshots = MutableStateFlow<List<Snapshot>>(emptyList())
    val snapshots: StateFlow<List<Snapshot>> = _snapshots.asStateFlow()

    fun onPhotoPicked(uri: Uri) {
        _pickState.value = PickState.Working
        viewModelScope.launch(Dispatchers.Default) {
            val photo = try {
                decode(uri)
            } catch (e: Exception) {
                Log.w(TAG, "Could not decode $uri", e)
                null
            }
            _pickState.value = when {
                photo == null -> PickState.Error("Couldn't open that photo. Try another one.")
                else -> try {
                    when (val result = pipeline.reference(photo)) {
                        ReferenceResult.NoFace -> PickState.Error("No face found in this photo. Try another one.")
                        is ReferenceResult.Found -> PickState.Ready(result.face, result.embedding, result.faceCount)
                    }
                } catch (e: ExecutionException) {
                    Log.w(TAG, "Face detection failed", e)
                    PickState.Error("Couldn't check that photo. Try another one.")
                }
            }
        }
    }

    fun startSearch(name: String) {
        val ready = _pickState.value as? PickState.Ready ?: return
        _frame.value = null // drop any late frame from a previous search
        _snapshots.value = emptyList()
        _reference.value = Reference(name.trim().ifBlank { "Person" }, ready.face, ready.embedding)
    }

    fun changePerson() {
        _reference.value = null
        _frame.value = null
        _snapshots.value = emptyList()
    }

    /** Called from the camera-analysis thread for every frame, so no snapshot is lost to StateFlow conflation. */
    fun onFrame(frame: SearchFrame) {
        _frame.value = frame
        frame.snapshot?.let { snap -> _snapshots.update { it.pushNewest(snap, MAX_SNAPSHOTS) } }
    }

    override fun onCleared() {
        if (pipelineDelegate.isInitialized()) pipeline.close()
    }

    /** Decodes upright (ImageDecoder applies EXIF rotation) and downscaled, with readable pixels. */
    private fun decode(uri: Uri): Bitmap {
        val source = ImageDecoder.createSource(getApplication<Application>().contentResolver, uri)
        return ImageDecoder.decodeBitmap(source) { decoder, info, _ ->
            val (width, height) = scaledSize(info.size.width, info.size.height, MAX_PHOTO_SIDE)
            decoder.setTargetSize(width, height)
            decoder.allocator = ImageDecoder.ALLOCATOR_SOFTWARE
        }
    }

    private companion object {
        const val TAG = "FaceFinder"
        const val DEFAULT_THRESHOLD = 0.6f
        const val MAX_PHOTO_SIDE = 1280
        const val MAX_SNAPSHOTS = 10
    }
}
