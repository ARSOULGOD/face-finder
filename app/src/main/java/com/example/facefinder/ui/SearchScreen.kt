package com.example.facefinder.ui

import android.Manifest
import android.content.Intent
import android.content.pm.PackageManager
import android.net.Uri
import android.provider.Settings
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import androidx.camera.core.CameraSelector
import androidx.camera.core.ImageAnalysis
import androidx.camera.core.resolutionselector.AspectRatioStrategy
import androidx.camera.core.resolutionselector.ResolutionSelector
import androidx.camera.view.CameraController
import androidx.camera.view.LifecycleCameraController
import androidx.camera.view.PreviewView
import androidx.compose.foundation.Canvas
import androidx.compose.foundation.Image
import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.horizontalScroll
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.aspectRatio
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.navigationBarsPadding
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.statusBarsPadding
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.material3.Button
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.Slider
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.material3.rememberSliderState
import androidx.compose.runtime.Composable
import androidx.compose.runtime.DisposableEffect
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.draw.clipToBounds
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.geometry.Size
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.asImageBitmap
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.platform.LocalView
import androidx.compose.ui.semantics.LiveRegionMode
import androidx.compose.ui.semantics.liveRegion
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.drawText
import androidx.compose.ui.text.rememberTextMeasurer
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.compose.ui.viewinterop.AndroidView
import androidx.compose.ui.window.Dialog
import androidx.compose.ui.window.DialogProperties
import androidx.core.content.ContextCompat
import androidx.lifecycle.compose.LifecycleResumeEffect
import androidx.lifecycle.compose.LocalLifecycleOwner
import com.example.facefinder.Alerter
import com.example.facefinder.Reference
import com.example.facefinder.SearchFrame
import com.example.facefinder.Snapshot
import com.example.facefinder.mapToView
import java.time.format.DateTimeFormatter
import java.util.concurrent.Executors

private val FoundGreen = Color(0xFF1B873F)
private val MatchGreen = Color(0xFF2ECC71)

@Composable
fun SearchScreen(
    reference: Reference,
    frame: SearchFrame?,
    snapshots: List<Snapshot>,
    threshold: Float,
    onThresholdChange: (Float) -> Unit,
    onChange: () -> Unit,
    analyzer: ImageAnalysis.Analyzer,
) {
    val context = LocalContext.current
    fun cameraGranted() =
        ContextCompat.checkSelfPermission(context, Manifest.permission.CAMERA) == PackageManager.PERMISSION_GRANTED

    var hasCamera by remember { mutableStateOf(cameraGranted()) }
    var asked by remember { mutableStateOf(false) }
    val permission = rememberLauncherForActivityResult(ActivityResultContracts.RequestPermission()) { granted ->
        hasCamera = granted
        asked = true
    }
    LaunchedEffect(Unit) { if (!hasCamera) permission.launch(Manifest.permission.CAMERA) }
    // Picks up a permission granted in system Settings when the user comes back.
    LifecycleResumeEffect(Unit) {
        hasCamera = cameraGranted()
        onPauseOrDispose { }
    }

    // The phone must not go to sleep in the middle of a demo.
    val view = LocalView.current
    DisposableEffect(view) {
        view.keepScreenOn = true
        onDispose { view.keepScreenOn = false }
    }

    val alerter = remember { Alerter(context) }
    DisposableEffect(alerter) { onDispose { alerter.close() } }
    LaunchedEffect(frame) { if (frame?.alert == true) alerter.alert() }

    var opened by remember { mutableStateOf<Snapshot?>(null) }
    opened?.let { SnapshotViewer(it, reference.name, onClose = { opened = null }) }

    Column(Modifier.fillMaxSize()) {
        Row(
            modifier = Modifier.fillMaxWidth().statusBarsPadding().padding(horizontal = 16.dp, vertical = 8.dp),
            verticalAlignment = Alignment.CenterVertically,
        ) {
            Image(
                bitmap = reference.face.asImageBitmap(),
                contentDescription = null,
                contentScale = ContentScale.Crop,
                modifier = Modifier.size(48.dp).clip(CircleShape),
            )
            Text(
                reference.name,
                style = MaterialTheme.typography.titleMedium,
                modifier = Modifier.weight(1f).padding(start = 12.dp),
            )
            TextButton(onClick = onChange) { Text("Change") }
        }

        Box(Modifier.weight(1f).fillMaxWidth().clipToBounds()) {
            if (hasCamera) {
                CameraPreview(analyzer, Modifier.fillMaxSize())
                FaceOverlay(frame, reference.name, Modifier.fillMaxSize())
            } else if (asked) {
                CameraPermissionMessage(
                    name = reference.name,
                    onAllow = { permission.launch(Manifest.permission.CAMERA) },
                    onOpenSettings = {
                        context.startActivity(
                            Intent(Settings.ACTION_APPLICATION_DETAILS_SETTINGS, Uri.fromParts("package", context.packageName, null)),
                        )
                    },
                    modifier = Modifier.fillMaxSize(),
                )
            }
        }

        Column(Modifier.fillMaxWidth().navigationBarsPadding().padding(16.dp)) {
            if (snapshots.isNotEmpty()) SnapshotStrip(snapshots, onOpen = { opened = it })
            val found = frame?.found == true
            Surface(
                color = if (found) FoundGreen else MaterialTheme.colorScheme.surfaceVariant,
                shape = MaterialTheme.shapes.medium,
                modifier = Modifier.fillMaxWidth().semantics { liveRegion = LiveRegionMode.Polite },
            ) {
                Text(
                    if (found) "FOUND: ${reference.name}" else "Searching…",
                    color = if (found) Color.White else MaterialTheme.colorScheme.onSurfaceVariant,
                    style = MaterialTheme.typography.titleMedium,
                    modifier = Modifier.padding(12.dp),
                )
            }
            Text("Match threshold: %.2f".format(threshold), modifier = Modifier.padding(top = 12.dp))
            val sliderState = rememberSliderState(threshold, trackRange = 0.3f..0.9f)
            Slider(
                state = sliderState,
                onValueChange = {
                    sliderState.value = it
                    onThresholdChange(it)
                },
            )
        }
    }
}

@Composable
private fun CameraPreview(analyzer: ImageAnalysis.Analyzer, modifier: Modifier) {
    val context = LocalContext.current
    val lifecycleOwner = LocalLifecycleOwner.current
    val executor = remember(analyzer) { Executors.newSingleThreadExecutor() }
    val controller = remember(analyzer) {
        // Same 4:3 shape for preview and analysis, so face boxes line up with the picture.
        val fourByThree = ResolutionSelector.Builder()
            .setAspectRatioStrategy(AspectRatioStrategy.RATIO_4_3_FALLBACK_AUTO_STRATEGY)
            .build()
        LifecycleCameraController(context).apply {
            cameraSelector = CameraSelector.DEFAULT_BACK_CAMERA
            setEnabledUseCases(CameraController.IMAGE_ANALYSIS)
            // App is portrait-only; otherwise tilting the phone rotates analysis frames and boxes drift off faces.
            isAutoRotationEnabled = false
            previewResolutionSelector = fourByThree
            imageAnalysisResolutionSelector = fourByThree
            setImageAnalysisAnalyzer(executor, analyzer)
        }
    }
    DisposableEffect(lifecycleOwner, controller) {
        controller.bindToLifecycle(lifecycleOwner)
        onDispose {
            controller.clearImageAnalysisAnalyzer()
            controller.unbind()
            executor.shutdown()
        }
    }
    AndroidView(
        factory = {
            PreviewView(it).apply {
                // TextureView respects clipping; the default SurfaceView spilled over the top bar
                // whenever the camera area got shorter than the 4:3 picture (e.g. with snapshots shown).
                implementationMode = PreviewView.ImplementationMode.COMPATIBLE
                this.controller = controller
            }
        },
        modifier = modifier,
    )
}

@Composable
private fun FaceOverlay(frame: SearchFrame?, name: String, modifier: Modifier) {
    val textMeasurer = rememberTextMeasurer()
    Canvas(modifier) {
        if (frame == null) return@Canvas
        for (face in frame.faces) {
            val box = mapToView(face.box, frame.imageWidth, frame.imageHeight, size.width, size.height)
            val color = if (face.confirmed) MatchGreen else Color.LightGray
            drawRect(
                color = color,
                topLeft = Offset(box.left, box.top),
                size = Size(box.width, box.height),
                style = Stroke(width = (if (face.confirmed) 4.dp else 2.dp).toPx()),
            )
            val score = "%.2f".format(face.similarity)
            drawText(
                textMeasurer = textMeasurer,
                text = if (face.confirmed) "$name $score" else score,
                topLeft = Offset(box.left, (box.top - 24.dp.toPx()).coerceAtLeast(0f)),
                style = TextStyle(color = color, fontSize = 16.sp, background = Color.Black.copy(alpha = 0.5f)),
            )
        }
    }
}

private val Clock = DateTimeFormatter.ofPattern("HH:mm:ss")

@Composable
private fun SnapshotStrip(snapshots: List<Snapshot>, onOpen: (Snapshot) -> Unit) {
    Column(Modifier.fillMaxWidth().padding(bottom = 12.dp)) {
        Text("Snapshots (${snapshots.size})", style = MaterialTheme.typography.labelLarge)
        Row(
            modifier = Modifier.fillMaxWidth().horizontalScroll(rememberScrollState()).padding(top = 8.dp),
            horizontalArrangement = Arrangement.spacedBy(8.dp),
        ) {
            for (snap in snapshots) {
                Image(
                    bitmap = snap.image.asImageBitmap(),
                    contentDescription = "Snapshot at ${snap.time.format(Clock)}",
                    modifier = Modifier
                        .height(72.dp)
                        .aspectRatio(snap.image.width.toFloat() / snap.image.height)
                        .clip(MaterialTheme.shapes.small)
                        .clickable { onOpen(snap) },
                )
            }
        }
    }
}

@Composable
private fun SnapshotViewer(snapshot: Snapshot, name: String, onClose: () -> Unit) {
    // Back closes it through onDismissRequest; a tap anywhere closes it too.
    Dialog(onDismissRequest = onClose, properties = DialogProperties(usePlatformDefaultWidth = false)) {
        Column(
            modifier = Modifier.fillMaxSize().background(Color.Black).clickable(onClick = onClose).padding(16.dp),
            verticalArrangement = Arrangement.spacedBy(12.dp, Alignment.CenterVertically),
            horizontalAlignment = Alignment.CenterHorizontally,
        ) {
            val time = snapshot.time.format(Clock)
            Image(
                bitmap = snapshot.image.asImageBitmap(),
                contentDescription = "$name found at $time",
                contentScale = ContentScale.Fit,
                // A fixed area lets Fit scale the small frame up to the screen width.
                modifier = Modifier.fillMaxWidth().weight(1f),
            )
            Text(
                "$name · $time · score ${"%.2f".format(snapshot.score)}",
                color = Color.White,
                style = MaterialTheme.typography.titleMedium,
            )
        }
    }
}

@Composable
private fun CameraPermissionMessage(name: String, onAllow: () -> Unit, onOpenSettings: () -> Unit, modifier: Modifier) {
    Column(
        modifier = modifier.padding(24.dp),
        verticalArrangement = Arrangement.spacedBy(12.dp, Alignment.CenterVertically),
        horizontalAlignment = Alignment.CenterHorizontally,
    ) {
        Text("Face Finder needs the camera to look for $name.", textAlign = TextAlign.Center)
        Button(onClick = onAllow) { Text("Allow camera") }
        OutlinedButton(onClick = onOpenSettings) { Text("Open settings") }
    }
}
