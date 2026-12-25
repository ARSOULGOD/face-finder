package com.example.facefinder

import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.BackHandler
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.compose.setContent
import androidx.activity.result.PickVisualMediaRequest
import androidx.activity.result.contract.ActivityResultContracts.PickMultipleVisualMedia
import androidx.activity.result.contract.ActivityResultContracts.PickVisualMedia
import androidx.activity.viewModels
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Surface
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.runtime.remember
import androidx.compose.ui.Modifier
import androidx.core.view.WindowCompat
import com.example.facefinder.ui.ChooseScreen
import com.example.facefinder.ui.SearchScreen

private const val MAX_PHOTOS = 5

class MainActivity : ComponentActivity() {
    private val vm: FaceFinderViewModel by viewModels()

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        // The app is always light-themed, so system bar icons must be dark to show.
        WindowCompat.getInsetsController(window, window.decorView).apply {
            isAppearanceLightStatusBars = true
            isAppearanceLightNavigationBars = true
        }
        setContent {
            MaterialTheme {
                Surface(Modifier.fillMaxSize()) {
                    val reference by vm.reference.collectAsState()
                    val pickState by vm.pickState.collectAsState()
                    val picker = rememberLauncherForActivityResult(PickMultipleVisualMedia(MAX_PHOTOS), vm::onPhotosPicked)
                    val ref = reference
                    if (ref == null) {
                        ChooseScreen(
                            state = pickState,
                            onPick = { picker.launch(PickVisualMediaRequest(PickVisualMedia.ImageOnly)) },
                            onStart = vm::startSearch,
                        )
                    } else {
                        val frame by vm.frame.collectAsState()
                        val threshold by vm.threshold.collectAsState()
                        val snapshots by vm.snapshots.collectAsState()
                        val analyzer = remember(ref) {
                            FaceAnalyzer(vm.pipeline, ref.embeddings, ref.name, { vm.threshold.value }, vm::onFrame)
                        }
                        BackHandler { vm.changePerson() }
                        SearchScreen(
                            reference = ref,
                            frame = frame,
                            snapshots = snapshots,
                            threshold = threshold,
                            onThresholdChange = { vm.threshold.value = it },
                            onChange = vm::changePerson,
                            analyzer = analyzer,
                        )
                    }
                }
            }
        }
    }
}
