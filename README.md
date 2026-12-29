# Face Finder

An Android app for a college project demo. You pick up to 5 photos of a person. Then you walk around with the phone's camera, and the app looks at every face it sees. When it finds that person, it puts a green box around their face with their name and a match score, shows a **FOUND** banner, vibrates and beeps. Each find is kept as a snapshot you can open on the camera screen.

Everything runs on the phone. No account, and no internet needed.

## Build

Needs: Linux/macOS/Windows with a **JDK 17 or newer** (a full JDK with `javac`, not just a Java runtime) and the Android SDK with platform **37.1** installed.

```bash
bash scripts/get-model.sh          # downloads the 45 MB face model into app/src/main/assets/
./gradlew assembleDebug            # builds app/build/outputs/apk/debug/app-debug.apk
./gradlew testDebugUnitTest        # runs the unit tests for the matching logic
```

If your default Java is only a runtime, point Gradle at a JDK, for example `JAVA_HOME=/usr/lib/jvm/java-21-openjdk-amd64 ./gradlew assembleDebug`.
On a network without IPv6, if Gradle times out while downloading, add `GRADLE_OPTS=-Djava.net.preferIPv4Stack=true`.

## Install on a phone

1. On the phone: Settings → About phone → tap **Build number** 7 times. Then Settings → Developer options → turn on **USB debugging**.
2. Plug the phone into the computer and accept the "Allow USB debugging?" prompt.
3. Run `./gradlew installDebug`, then open **Face Finder** on the phone.

## How it works

1. **Find faces:** Google ML Kit finds every face in the camera picture and follows each face from frame to frame.
2. **Crop:** each face is cut out with a small margin and resized to 160×160 pixels.
3. **Fingerprint:** a FaceNet model turns the face into 512 numbers. Photos of the same person give similar numbers.
4. **Compare:** cosine similarity compares those numbers with each reference photo's numbers (1.0 = identical) and keeps the best. A face at or above the **match threshold** counts as a match.
5. **Decide:** a face must match in 3 of its last 5 frames before it turns green, so one lucky frame can't cause a false alarm. The alert repeats at most every 5 seconds.
6. **Snapshot:** on each alert, if the person matches in that very frame, the frame is kept with their box drawn on it (the newest 10).

Code map (`app/src/main/java/com/example/facefinder/`):

| File | Job |
|------|-----|
| `FaceMath.kt` | cosine similarity, image normalisation, crop and box maths |
| `MatchTracker.kt` | the 3-of-5 rule and the 5-second alert gap |
| `FaceEmbedder.kt` | runs the FaceNet model |
| `FacePipeline.kt` | ML Kit face detection + crop + fingerprint + compare |
| `FaceAnalyzer.kt` | runs the pipeline on each camera frame |
| `MultiPhoto.kt` | best match across several photos, and the note about skipped photos |
| `Snapshot.kt` | when to keep a snapshot, and drawing the box on it |
| `FaceFinderViewModel.kt` | app state: chosen photos, threshold, latest results, snapshots |
| `ui/ChooseScreen.kt`, `ui/SearchScreen.kt` | the two screens |

## Demo tips

- Use 3–5 clear reference photos from different angles and light (front, a little to each side). One photo works, but the person is missed more often when they turn.
- Faces need to be within a few metres and roughly facing the camera.
- Watch the scores on the grey boxes (other people) and on your classmate's face, then set the **Match threshold** slider between the two. The default is 0.50, set halfway between a wrong person (about 0.27) and the right person (about 0.70) in testing.
- To test alone, show the person's photo on a laptop screen to the camera.

## Limits

- Faces that are far away, turned sideways, in poor light, or behind a mask or sunglasses will often be missed.
- Look-alikes can score high, so tune the threshold.
- A photo of the person (printed or on a screen) also matches. There is no liveness check.
- The face model comes from the open-source [OnDevice-Face-Recognition-Android](https://github.com/shubham0204/OnDevice-Face-Recognition-Android) project (deepface's Facenet512 converted to TFLite). The licence of its trained weights is not stated, so use it for this demo only, not in a product.

## Privacy and consent

- Only scan people who have agreed to take part.
- Android app: Face Finder's own code never stores or uploads photos or faces. The reference photos and snapshots stay in memory and are gone when you tap Change or close the app.
- Web version: the laptop keeps reference photos, face crops, alert snapshots (which show bystanders) and every phone's location log in `web/data/` until the admin deletes them; ordinary camera frames are never stored. See the consent note in [`web/README.md`](web/README.md).
- Android app: Google's ML Kit library adds an internet permission. It never sends images or detection results, but when the phone is online it sends performance and usage metrics to Google ([ML Kit terms](https://developers.google.com/ml-kit/terms)). For a fully offline demo, turn on airplane mode: the app works the same.

## Web version

The `web-solace` branch adds a website version: any phone's browser (iPhone or Android) streams camera frames and its location through a Solace broker to a Python server on the laptop, which finds the chosen person and alerts the phone that saw them and the admin. Setup, running, capacity and the consent note are in [`web/README.md`](web/README.md). To move it onto a MacBook (Apple Silicon), follow [`SETUP-MAC.md`](SETUP-MAC.md).
