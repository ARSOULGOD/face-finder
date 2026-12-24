# Face Finder Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** A native Android app that takes one photo of a person, then watches the rear camera and alerts (box, name, score, banner, vibration, beep) when that person's face is in view.

**Architecture:** CameraX delivers frames; ML Kit finds faces; a FaceNet model (LiteRT) turns each face into 512 numbers; cosine similarity against the reference decides a match; a 3-of-5-frames rule plus a 5 s cooldown decides the alert. Jetpack Compose for the two screens. All on-device, no internet permission.

**Tech Stack:** Kotlin (AGP built-in), Jetpack Compose, CameraX 1.7.0, ML Kit face detection 16.1.7 (bundled), LiteRT 1.4.2 Interpreter API, JUnit 4.

**Spec:** `docs/superpowers/specs/2026-12-24-face-finder-design.md`

## Global Constraints

- Package / applicationId `com.example.facefinder`; app label "Face Finder"; one module `app`.
- minSdk 28 (so `ImageDecoder` applies EXIF rotation), compileSdk 37 (Compose 1.12+ requires it; SDK package `platforms;android-37.0`), targetSdk 36. Java 17 source/target.
- AGP `9.5.3`, Gradle wrapper `9.6.0` (AGP 9.5 minimum). Gradle runs on the installed JDK 25 (supported from Gradle 9.1.0).
- Built-in Kotlin: **do not** apply `org.jetbrains.kotlin.android` (AGP 9 fails the build). Apply `org.jetbrains.kotlin.plugin.compose` version `2.5.0`, which also aligns KGP to 2.5.0.
- Dependencies, exact: `androidx.compose:compose-bom:2026.12.00` (ui, ui-graphics, material3, ui-tooling-preview; ui-tooling as debugImplementation), `androidx.activity:activity-compose:1.13.1`, `androidx.camera:camera-camera2|camera-lifecycle|camera-view:1.7.0`, `com.google.mlkit:face-detection:16.1.7`, `com.google.ai.edge.litert:litert:1.4.2` (classes in `org.tensorflow.lite`), `junit:junit:4.13.2` (test).
- Model: `app/src/main/assets/facenet_512.tflite`, exactly 47,058,600 bytes, from `https://raw.githubusercontent.com/shubham0204/OnDevice-Face-Recognition-Android/e8d51c97aff6edd2c3d10acc6850617b3385d499/app/src/main/assets/facenet_512.tflite` (deepface Facenet512 converted to TFLite). Input `[1,160,160,3]` float32 RGB, output `[1,512]`. Preprocessing: per-image standardisation `(x - mean) / max(std, 1/sqrt(N))` over raw 0–255 values, `std` = population standard deviation over all N = 160·160·3 values. Not committed to git.
- Matching values: default threshold `0.6`, slider range `0.3..0.9`; confirm = 3 matches in a face's last 5 frames; alert cooldown 5000 ms; at most the 3 largest faces checked per frame; crop margin 10 % per side; reference photo decoded with long side ≤ 1280 px.
- Manifest declares `CAMERA` and `VIBRATE` only. **No `INTERNET` permission.** Portrait only, rear camera only. Nothing saved between launches.
- `local.properties` (`sdk.dir=/home/arnav-rinawa/Android/Sdk`), `build/`, `.gradle/`, the `.tflite` file: all git-ignored.
- Every download needs the student's OK first: Gradle 9.6.0 (140,681,093 bytes), `platforms;android-37.0`, Maven libraries fetched by Gradle, the model (47,058,600 bytes).

## Review Focus

1. **Sideways or huge reference photo** (phone portrait photos carry EXIF rotation, 12+ MP): must decode upright and downscaled, else "no face found" or out-of-memory. → `scaledSize` test in Task 2; `ImageDecoder` decode in Task 4; device check in Task 6.
2. **Face cut off at the frame edge**: crop must stay inside the bitmap (`Bitmap.createBitmap` throws otherwise). → `expandAndClamp` edge test in Task 2.
3. **Boxes drawn off the faces** if preview and analysis frames have different shapes. → `mapToView` test in Task 2; both use cases forced to 4:3 in Task 5; device check in Task 6.
4. **Camera permission refused, incl. "don't ask again"**: explanation + "Allow camera" + "Open settings", never a blank or crashed screen. → Task 5 step; device check in Task 6.
5. **Crowded room on a slower phone**: only the 3 largest faces are embedded, frames dropped while busy, preview stays smooth. → Task 3 (cap) and Task 6 device check.

---

### Task 1: Project skeleton that builds

**Files:**
- Create: `.gitignore`, `settings.gradle.kts`, `build.gradle.kts`, `gradle.properties`, `local.properties`, `gradlew`, `gradle/wrapper/*` (generated)
- Create: `app/build.gradle.kts`, `app/src/main/AndroidManifest.xml`, `app/src/main/java/com/example/facefinder/MainActivity.kt`

**Interfaces:**
- Produces: a buildable app module with every dependency from Global Constraints already declared (later tasks do not touch Gradle files); `MainActivity : ComponentActivity` showing `Text("Face Finder")`.

- [ ] **Step 1: Get the student's OK for the downloads** listed in Global Constraints (sizes included). Stop if refused.
- [ ] **Step 2: `git init`**, write `.gitignore` (`/build`, `/app/build`, `.gradle/`, `local.properties`, `*.tflite`, `.idea/`).
- [ ] **Step 3: Install the platform**

Run: `~/Android/Sdk/cmdline-tools/latest/bin/sdkmanager "platforms;android-37.0"`
Expected: ends without error; `ls ~/Android/Sdk/platforms` shows an android-37 entry.

- [ ] **Step 4: Write the Gradle files.** `settings.gradle.kts`: `pluginManagement` and `dependencyResolutionManagement` (mode `FAIL_ON_PROJECT_REPOS`) with `google()`, `mavenCentral()` (+ `gradlePluginPortal()` for plugins), `rootProject.name = "FaceFinder"`, `include(":app")`. Root `build.gradle.kts`: `com.android.application` 9.5.3 and `org.jetbrains.kotlin.plugin.compose` 2.5.0, both `apply false`. `gradle.properties`: `org.gradle.jvmargs=-Xmx4g`, `android.useAndroidX=true`. `local.properties`: `sdk.dir=...`. `app/build.gradle.kts`: the two plugins, `namespace`, SDK levels, `buildFeatures { compose = true }`, `compileOptions` 17, `androidResources { noCompress += "tflite" }`, all dependencies.
- [ ] **Step 5: Manifest + placeholder activity.** Manifest: the two permissions, `<uses-feature android:name="android.hardware.camera.any" android:required="true"/>`, application label "Face Finder", theme `@android:style/Theme.Material.Light.NoActionBar`, `MainActivity` exported with MAIN/LAUNCHER and `android:screenOrientation="portrait"`.
- [ ] **Step 6: Generate the wrapper.** Download `gradle-9.6.0-bin.zip` into the session scratchpad, unzip there, run `<scratch>/gradle-9.6.0/bin/gradle wrapper --gradle-version 9.6.0` in the project root.
- [ ] **Step 7: Build**

Run: `./gradlew assembleDebug`
Expected: `BUILD SUCCESSFUL`; `app/build/outputs/apk/debug/app-debug.apk` exists. If AGP reports a missing compileSdk 37 platform, install exactly the SDK package name it prints and rebuild.

- [ ] **Step 8: Commit** — `git add -A && git commit -m "Project skeleton: Compose app that builds"`

---

### Task 2: Matching logic (pure Kotlin, test-first)

**Files:**
- Create: `app/src/main/java/com/example/facefinder/FaceMath.kt`, `app/src/main/java/com/example/facefinder/MatchTracker.kt`
- Test: `app/src/test/java/com/example/facefinder/FaceMathTest.kt`, `app/src/test/java/com/example/facefinder/MatchTrackerTest.kt`

**Interfaces:**
- Produces (no `android.*` imports in these two files):
  - `data class Box(val left: Float, val top: Float, val right: Float, val bottom: Float)` with `val width: Float`, `val height: Float`
  - `fun cosineSimilarity(a: FloatArray, b: FloatArray): Float` — `require(a.size == b.size)`; returns `0f` if either vector is all zeros
  - `fun standardize(pixels: FloatArray): FloatArray`
  - `fun expandAndClamp(box: Box, margin: Float, maxWidth: Int, maxHeight: Int): Box` — each side grows by `margin × width` (left/right) or `margin × height` (top/bottom), then clamped to `0..maxWidth` / `0..maxHeight`
  - `fun mapToView(box: Box, imageWidth: Int, imageHeight: Int, viewWidth: Float, viewHeight: Float): Box` — PreviewView FILL_CENTER: `scale = max(viewW/imageW, viewH/imageH)`, centred
  - `fun scaledSize(width: Int, height: Int, maxSide: Int): Pair<Int, Int>` — keeps aspect, never upscales
  - `class MatchTracker(window: Int = 5, needed: Int = 3, cooldownMs: Long = 5_000)` with `data class Update(val confirmedIds: Set<Int>, val fireAlert: Boolean)` and `fun update(observations: List<Pair<Int?, Boolean>>, nowMs: Long): Update`. Rules: keeps the last `window` match flags per non-null id; ids missing from a frame are forgotten; null ids never confirm; `fireAlert` = some id confirmed and (never alerted or `nowMs - lastAlert >= cooldownMs`), and firing records `lastAlert = nowMs`.

- [ ] **Step 1: Write the failing tests**

```kotlin
// FaceMathTest.kt — use assertEquals(expected, actual, 1e-5f) for floats
@Test fun cosineIdenticalIsOne()      { assertEquals(1f, cosineSimilarity(floatArrayOf(1f,2f,3f), floatArrayOf(1f,2f,3f)), 1e-5f) }
@Test fun cosineOrthogonalIsZero()    { assertEquals(0f, cosineSimilarity(floatArrayOf(1f,0f), floatArrayOf(0f,1f)), 1e-5f) }
@Test fun cosineOppositeIsMinusOne()  { assertEquals(-1f, cosineSimilarity(floatArrayOf(1f,0f), floatArrayOf(-1f,0f)), 1e-5f) }
@Test fun cosineZeroVectorIsZero()    { assertEquals(0f, cosineSimilarity(floatArrayOf(0f,0f), floatArrayOf(1f,1f)), 1e-5f) }
@Test fun standardizeTwoLevels()      { assertArrayEquals(floatArrayOf(-1f,1f,-1f,1f), standardize(floatArrayOf(0f,255f,0f,255f)), 1e-5f) }
@Test fun standardizeConstantNoNaN()  { assertArrayEquals(floatArrayOf(0f,0f,0f,0f), standardize(floatArrayOf(5f,5f,5f,5f)), 1e-5f) }
@Test fun expandInside()              { assertEquals(Box(0f,0f,120f,120f), expandAndClamp(Box(10f,10f,110f,110f), 0.1f, 200, 200)) }
@Test fun expandClampsAtEdge()        { assertEquals(Box(140f,140f,200f,200f), expandAndClamp(Box(150f,150f,250f,250f), 0.1f, 200, 200)) }
@Test fun mapFillCenter()             { assertEquals(Box(120f,300f,420f,600f), mapToView(Box(100f,100f,200f,200f), 480, 640, 1080f, 1920f)) }
@Test fun scaleLandscapeDown()        { assertEquals(1280 to 960, scaledSize(4000, 3000, 1280)) }
@Test fun scalePortraitDown()         { assertEquals(960 to 1280, scaledSize(3000, 4000, 1280)) }
@Test fun scaleSmallUnchanged()       { assertEquals(800 to 600, scaledSize(800, 600, 1280)) }

// MatchTrackerTest.kt — helper: fun MatchTracker.see(id: Int?, match: Boolean, t: Long = 0) = update(listOf(id to match), t)
@Test fun confirmsOnThirdMatch()  { val m = MatchTracker(); m.see(7,true); assertTrue(m.see(7,true).confirmedIds.isEmpty()); val u = m.see(7,true); assertEquals(setOf(7), u.confirmedIds); assertTrue(u.fireAlert) }
@Test fun twoOfFiveNotConfirmed() { val m = MatchTracker(); listOf(true,false,true,false).forEach { m.see(1,it) }; assertTrue(m.see(1,false).confirmedIds.isEmpty()) }
@Test fun windowSlides()          { val m = MatchTracker(); listOf(true,true,true,false,false).forEach { m.see(1,it) }; assertTrue(m.see(1,false).confirmedIds.isEmpty()) } // last five: T,T,F,F,F
@Test fun leavingFrameForgets()   { val m = MatchTracker(); m.see(1,true); m.see(1,true); m.update(emptyList(), 0); assertTrue(m.see(1,true).confirmedIds.isEmpty()) }
@Test fun nullIdNeverConfirms()   { val m = MatchTracker(); repeat(4) { m.see(null,true) }; val u = m.see(null,true); assertTrue(u.confirmedIds.isEmpty()); assertFalse(u.fireAlert) }
@Test fun cooldownFiveSeconds()   { val m = MatchTracker(); m.see(1,true,0); m.see(1,true,0); assertTrue(m.see(1,true,0).fireAlert); assertFalse(m.see(1,true,1_000).fireAlert); assertTrue(m.see(1,true,5_000).fireAlert) }
```

- [ ] **Step 2: Run to see them fail**

Run: `./gradlew testDebugUnitTest`
Expected: compilation fails (unresolved `cosineSimilarity`, `MatchTracker`, …).

- [ ] **Step 3: Implement `FaceMath.kt` and `MatchTracker.kt`** with the signatures above.
- [ ] **Step 4: Run tests**

Run: `./gradlew testDebugUnitTest`
Expected: `BUILD SUCCESSFUL`, 18 tests, 0 failures.

- [ ] **Step 5: Commit** — `git add app/src && git commit -m "Matching logic: cosine, crop, view mapping, 3-of-5 tracker"`

---

### Task 3: Face model and pipeline

**Files:**
- Create: `scripts/get-model.sh`, `app/src/main/java/com/example/facefinder/FaceEmbedder.kt`, `app/src/main/java/com/example/facefinder/FacePipeline.kt`

**Interfaces:**
- Consumes: `Box`, `standardize`, `cosineSimilarity`, `expandAndClamp` (Task 2).
- Produces:
  - `class FaceEmbedder(context: Context) : Closeable` — `@Synchronized fun embed(face: Bitmap): FloatArray` (size 512); `close()`
  - `data class FaceHit(val trackingId: Int?, val box: Box, val similarity: Float)` — `box` in frame-bitmap pixels
  - `sealed interface ReferenceResult { data object NoFace; data class Found(val face: Bitmap, val embedding: FloatArray, val faceCount: Int) }`
  - `class FacePipeline(context: Context) : Closeable` — `fun reference(photo: Bitmap): ReferenceResult`, `fun search(frame: Bitmap, reference: FloatArray): List<FaceHit>`, `close()`. Both functions block (they use `Tasks.await`); never call on the main thread.

- [ ] **Step 1: `scripts/get-model.sh`** — `curl -fL` the model URL to `app/src/main/assets/facenet_512.tflite`; if the file size isn't 47058600, delete it and exit 1.
- [ ] **Step 2: Run it**

Run: `bash scripts/get-model.sh && stat -c %s app/src/main/assets/facenet_512.tflite`
Expected: `47058600`

- [ ] **Step 3: `FaceEmbedder`.** Memory-map the asset via `assets.openFd(...)` → `FileInputStream(fd.fileDescriptor).channel.map(READ_ONLY, startOffset, declaredLength)`; `Interpreter(buffer, Interpreter.Options().setNumThreads(4))`. In `init`, `check` input shape is `[1,160,160,3]` and output `[1,512]`, message `"Wrong model file: expected facenet_512.tflite"`. `embed`: `Bitmap.createScaledBitmap(face, 160, 160, true)` → `getPixels` → R,G,B floats 0–255 → `standardize` → direct native-order `ByteBuffer` → `run` into `Array(1) { FloatArray(512) }`.
- [ ] **Step 4: `FacePipeline`.** Two ML Kit detectors: reference = `PERFORMANCE_MODE_ACCURATE`; live = `PERFORMANCE_MODE_FAST` + `enableTracking()`. `reference`: detect; none → `NoFace`; else take the largest by box area, crop `expandAndClamp(box, 0.1f, w, h)`, embed, return `Found(crop, embedding, faces.size)`. `search`: detect, sort by area descending, `take(3)`, crop + embed each, return `FaceHit(face.trackingId, box, cosineSimilarity(embedding, reference))`.
- [ ] **Step 5: Build** — Run: `./gradlew assembleDebug testDebugUnitTest` · Expected: `BUILD SUCCESSFUL`.
- [ ] **Step 6: Commit** — `git add scripts app/src && git commit -m "FaceNet embedder and ML Kit face pipeline"`

---

### Task 4: Choose-person screen

**Files:**
- Create: `app/src/main/java/com/example/facefinder/SearchFrame.kt`, `app/src/main/java/com/example/facefinder/FaceFinderViewModel.kt`, `app/src/main/java/com/example/facefinder/ui/ChooseScreen.kt`
- Modify: `app/src/main/java/com/example/facefinder/MainActivity.kt`

**Interfaces:**
- Consumes: `FacePipeline`, `ReferenceResult` (Task 3); `scaledSize`, `Box` (Task 2).
- Produces:
  - In `SearchFrame.kt`: `data class ShownFace(val box: Box, val similarity: Float, val confirmed: Boolean)` and `data class SearchFrame(val imageWidth: Int, val imageHeight: Int, val faces: List<ShownFace>, val alert: Boolean)` with `val found: Boolean get() = faces.any { it.confirmed }`
  - `data class Reference(val name: String, val face: Bitmap, val embedding: FloatArray)`
  - `sealed interface PickState { data object Idle; data object Working; data class Error(val message: String); data class Ready(val face: Bitmap, val embedding: FloatArray, val faceCount: Int) }`
  - `class FaceFinderViewModel(app: Application) : AndroidViewModel(app)` with `val pipeline: FacePipeline` (lazy), `val pickState: StateFlow<PickState>`, `val reference: StateFlow<Reference?>` (non-null ⇒ show search screen), `val threshold: MutableStateFlow<Float>` (0.6f), `val frame: StateFlow<SearchFrame?>`, `fun onPhotoPicked(uri: Uri)`, `fun startSearch(name: String)`, `fun changePerson()`, `fun onFrame(frame: SearchFrame)`; `onCleared()` closes the pipeline.
  - `@Composable fun ChooseScreen(state: PickState, onPick: () -> Unit, onStart: (String) -> Unit)`

- [ ] **Step 1: ViewModel.** `onPhotoPicked`: set `Working`, then on `Dispatchers.Default`: `ImageDecoder.decodeBitmap(ImageDecoder.createSource(contentResolver, uri))` with `setTargetSize(scaledSize(w, h, 1280))` and `allocator = ImageDecoder.ALLOCATOR_SOFTWARE`; run `pipeline.reference`. Copy, exact: decode failure → `Error("Couldn't open that photo. Try another one.")`; `NoFace` → `Error("No face found in this photo. Try another one.")`; `Found` → `Ready`. `startSearch(name)`: only from `Ready`; blank name → `"Person"`. `changePerson()`: `reference = null`, `frame = null`.
- [ ] **Step 2: `ChooseScreen`.** Title "Face Finder"; face thumbnail (or empty placeholder); `OutlinedTextField` labelled "Name"; button "Pick photo"; button "Start searching" enabled only in `Ready`; spinner in `Working`; error text in `Error`; when `faceCount > 1` show `"Found $faceCount faces, using the largest one."`. Use `Modifier.safeDrawingPadding()` (targetSdk 36 draws edge-to-edge).
- [ ] **Step 3: `MainActivity`.** `private val vm: FaceFinderViewModel by viewModels()`. In `setContent { MaterialTheme { … } }`: photo picker via `rememberLauncherForActivityResult(ActivityResultContracts.PickVisualMedia())` launched with `PickVisualMediaRequest(PickVisualMedia.ImageOnly)`; show `ChooseScreen` while `reference` is null (search screen arrives in Task 5; until then show `Text("Searching for ${ref.name}")`).
- [ ] **Step 4: Build** — Run: `./gradlew assembleDebug testDebugUnitTest` · Expected: `BUILD SUCCESSFUL`.
- [ ] **Step 5: Commit** — `git add app/src && git commit -m "Choose-person screen with photo picker"`

---

### Task 5: Search screen, live matching and alert

**Files:**
- Create: `app/src/main/java/com/example/facefinder/FaceAnalyzer.kt`, `app/src/main/java/com/example/facefinder/Alerter.kt`, `app/src/main/java/com/example/facefinder/ui/SearchScreen.kt`
- Modify: `app/src/main/java/com/example/facefinder/MainActivity.kt`

**Interfaces:**
- Consumes: `FacePipeline.search`, `FaceHit` (Task 3); `MatchTracker`, `mapToView`, `Box` (Task 2); `Reference`, `FaceFinderViewModel`, `SearchFrame`, `ShownFace` (Task 4).
- Produces:
  - `class FaceAnalyzer(pipeline: FacePipeline, reference: FloatArray, threshold: () -> Float, onFrame: (SearchFrame) -> Unit, tracker: MatchTracker = MatchTracker(), clock: () -> Long = SystemClock::elapsedRealtime) : ImageAnalysis.Analyzer`
  - `class Alerter(context: Context) : Closeable` — `fun alert()`, `close()`
  - `@Composable fun SearchScreen(reference: Reference, frame: SearchFrame?, threshold: Float, onThresholdChange: (Float) -> Unit, onChange: () -> Unit, analyzer: ImageAnalysis.Analyzer)`

- [ ] **Step 1: `FaceAnalyzer.analyze`.** `image.toBitmap()`, rotate by `image.imageInfo.rotationDegrees` (`Matrix.postRotate`), `pipeline.search`, `tracker.update(hits.map { it.trackingId to (it.similarity >= threshold()) }, clock())`, emit `SearchFrame(rotated.width, rotated.height, …, update.fireAlert)` with `confirmed = trackingId in confirmedIds`. Catch exceptions: log with tag `"FaceFinder"` and skip the frame. Always `image.close()` in `finally`.
- [ ] **Step 2: `Alerter`.** `getSystemService(Vibrator::class.java)?.vibrate(VibrationEffect.createOneShot(300, VibrationEffect.DEFAULT_AMPLITUDE))` and `ToneGenerator(AudioManager.STREAM_NOTIFICATION, 100).startTone(ToneGenerator.TONE_PROP_BEEP, 200)`; release the tone generator in `close()`.
- [ ] **Step 3: Camera permission in `SearchScreen`.** If `CAMERA` not granted, request it with `ActivityResultContracts.RequestPermission()`. If refused: text `"Face Finder needs the camera to look for ${reference.name}."`, button "Allow camera" (asks again), button "Open settings" (`Settings.ACTION_APPLICATION_DETAILS_SETTINGS` with `Uri.fromParts("package", packageName, null)`).
- [ ] **Step 4: Camera preview.** `AndroidView { PreviewView }` with a `LifecycleCameraController`: `cameraSelector = DEFAULT_BACK_CAMERA`, `setEnabledUseCases(CameraController.IMAGE_ANALYSIS)`, preview **and** analysis `ResolutionSelector` with `AspectRatioStrategy.RATIO_4_3_FALLBACK_AUTO_STRATEGY` (keeps boxes aligned), backpressure left at `STRATEGY_KEEP_ONLY_LATEST`, `setImageAnalysisAnalyzer(executor, analyzer)` on a single-thread executor, `bindToLifecycle(LocalLifecycleOwner.current)`. `DisposableEffect`: on dispose `clearImageAnalysisAnalyzer()` and `executor.shutdown()`. Also set `LocalView.current.keepScreenOn = true` while the screen is shown (the screen must not sleep mid-demo).
- [ ] **Step 5: Overlay and controls.** A `Canvas` over the preview: each face drawn at `mapToView(face.box, frame.imageWidth, frame.imageHeight, size.width, size.height)`; confirmed → green 4 dp stroke + label `"${reference.name} ${"%.2f".format(similarity)}"` (`rememberTextMeasurer`); others → grey 2 dp stroke + score. Top row: 48 dp thumbnail, name, `TextButton("Change")`. Bottom: banner `"FOUND: ${reference.name}"` on green when `frame.found`, else `"Searching…"`; `Slider(threshold, onThresholdChange, valueRange = 0.3f..0.9f)` labelled `"Match threshold: %.2f"`. `LaunchedEffect(frame) { if (frame?.alert == true) alerter.alert() }`, with `alerter` remembered and closed on dispose.
- [ ] **Step 6: Wire into `MainActivity`.** When `reference != null`: `val analyzer = remember(ref) { FaceAnalyzer(vm.pipeline, ref.embedding, { vm.threshold.value }, vm::onFrame) }`, show `SearchScreen(...)`, and `BackHandler { vm.changePerson() }`.
- [ ] **Step 7: Build and test** — Run: `./gradlew assembleDebug testDebugUnitTest` · Expected: `BUILD SUCCESSFUL`, 18 tests pass; `grep -c INTERNET app/src/main/AndroidManifest.xml` prints `0`.
- [ ] **Step 8: Commit** — `git add app/src && git commit -m "Search screen: live matching, overlay, alert"`

---

### Task 6: Check on the phone, then README

**Files:**
- Create: `README.md`

Needs the student's Android phone: Settings → About phone → tap Build number 7 times → Developer options → USB debugging on → plug in → accept the prompt.

- [ ] **Step 1: Install** — Run: `adb devices` (expect one `device`), then `./gradlew installDebug` · Expected: `Installed on 1 device.`
- [ ] **Step 2: Walk the checklist** with a consenting classmate (or their photo on a laptop screen), noting results:
  - photo with no face → "No face found…" message; group photo → "Found N faces, using the largest one."
  - a portrait photo straight from the phone camera → face found (Review Focus 1)
  - camera permission: deny once → explanation; "Allow camera" works; deny with "don't ask again" → "Open settings" works (Review Focus 4)
  - classmate in view → green box on their face within ~2 s, banner, vibration, beep; no repeat sooner than 5 s
  - boxes sit on the faces, including near the screen edges (Review Focus 2, 3)
  - other people in view → grey boxes, no alert; note their scores
  - 4+ people in view → preview stays smooth (Review Focus 5)
  - lock/unlock phone and switch apps → search resumes, no crash
- [ ] **Step 3: Tune the default threshold.** If wrong-person scores reach 0.6 or the classmate's scores sit below it, change the `0.6f` default to halfway between the highest wrong-person score and the classmate's typical score; rebuild, re-check, commit.
- [ ] **Step 4: README.md** — what it does; how to build (`bash scripts/get-model.sh`, `./gradlew assembleDebug`); how to install (`./gradlew installDebug`); how it works in five lines (detect → crop → 512-number embedding → cosine similarity → 3-of-5 + cooldown); limits (distance/angle/lighting/masks, photo-of-a-photo matches, model licence unclear so demo use only); consent: only scan people who agreed, nothing is stored or uploaded, app has no internet permission.
- [ ] **Step 5: Commit** — `git add README.md && git commit -m "README and on-device check"`
