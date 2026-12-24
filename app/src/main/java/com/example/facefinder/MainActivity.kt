package com.example.facefinder

import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.compose.setContent
import androidx.activity.result.PickVisualMediaRequest
import androidx.activity.result.contract.ActivityResultContracts.PickVisualMedia
import androidx.activity.viewModels
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.ui.Modifier
import com.example.facefinder.ui.ChooseScreen

class MainActivity : ComponentActivity() {
    private val vm: FaceFinderViewModel by viewModels()

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        setContent {
            MaterialTheme {
                Surface(Modifier.fillMaxSize()) {
                    val reference by vm.reference.collectAsState()
                    val pickState by vm.pickState.collectAsState()
                    val picker = rememberLauncherForActivityResult(PickVisualMedia()) { uri ->
                        uri?.let(vm::onPhotoPicked)
                    }
                    val ref = reference
                    if (ref == null) {
                        ChooseScreen(
                            state = pickState,
                            onPick = { picker.launch(PickVisualMediaRequest(PickVisualMedia.ImageOnly)) },
                            onStart = vm::startSearch,
                        )
                    } else {
                        Text("Searching for ${ref.name}")
                    }
                }
            }
        }
    }
}
