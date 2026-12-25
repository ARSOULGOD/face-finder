package com.example.facefinder.ui

import androidx.compose.foundation.Image
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.safeDrawingPadding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.Button
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.asImageBitmap
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.unit.dp
import com.example.facefinder.PickState

@Composable
fun ChooseScreen(state: PickState, onPick: () -> Unit, onStart: (String) -> Unit) {
    var name by rememberSaveable { mutableStateOf("") }
    Column(
        // Scrolls so nothing gets squashed when the keyboard takes half the screen.
        modifier = Modifier.fillMaxSize().safeDrawingPadding().verticalScroll(rememberScrollState()).padding(24.dp),
        horizontalAlignment = Alignment.CenterHorizontally,
        verticalArrangement = Arrangement.spacedBy(16.dp),
    ) {
        Text("Face Finder", style = MaterialTheme.typography.headlineMedium)
        Box(
            modifier = Modifier
                .size(160.dp)
                .clip(MaterialTheme.shapes.medium)
                .background(MaterialTheme.colorScheme.surfaceVariant),
            contentAlignment = Alignment.Center,
        ) {
            when (state) {
                is PickState.Ready -> Image(
                    bitmap = state.face.asImageBitmap(),
                    contentDescription = "Chosen face",
                    contentScale = ContentScale.Crop,
                    modifier = Modifier.fillMaxSize(),
                )
                PickState.Working -> CircularProgressIndicator()
                else -> Text("No photo yet", color = MaterialTheme.colorScheme.onSurfaceVariant)
            }
        }
        OutlinedTextField(
            value = name,
            onValueChange = { name = it },
            label = { Text("Name") },
            singleLine = true,
        )
        Button(onClick = onPick, enabled = state != PickState.Working) { Text("Pick photo") }
        Button(onClick = { onStart(name) }, enabled = state is PickState.Ready) { Text("Start searching") }
        when (state) {
            is PickState.Error -> Text(state.message, color = MaterialTheme.colorScheme.error)
            is PickState.Ready ->
                if (state.faceCount > 1) Text("Found ${state.faceCount} faces, using the largest one.")
            else -> Unit
        }
    }
}
