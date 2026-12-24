# Face Finder — design

Date: 2026-12-24 · Status: approved (Android confirmed over iOS: build machine is Linux, demo phone is Android)

## Why

A college project demo. The student picks a photo of a classmate (who has agreed), walks around a room with an Android phone, and the app spots that classmate among the people in view and alerts. Success = it works live, in front of examiners, without lag or wrong-person alerts, and the student can explain how it works in a viva.

## Goals

- Pick one reference photo of a person, give them a name.
- Live rear-camera view; every face in view gets checked against the reference.
- When the person is found: green box around their face with name and match score, a banner, vibration and a short sound.
- Fully offline: nothing leaves the phone, no account, no internet needed at the demo.
- Easy to follow on a projector/screen: boxes on all faces (so the audience sees it working), a clear "FOUND" state.

## Non-goals (for now)

- Several people at once (a list of named people). Small extension later if wanted.
- Taking the reference photo inside the app — use the phone camera app first, then pick it from the gallery.
- Saving photos, match history, or anything between app launches.
- Liveness / anti-spoofing: a printed photo or a photo on another screen of the person **will** trigger a match. Fine for a demo (it's also an easy way to test alone).
- iOS, tablets in landscape, cloud features.

## Anti-goals (would make it a failure even if it "works")

- Uploading or storing anyone's face.
- Alerting on the wrong person during the demo.
- Crashing when the chosen photo has no face, or several faces.

## Constraints

- Native Android, Kotlin. Single app module.
- Faces must be reasonably large in the frame: ML Kit needs roughly 100×100 pixels per face, so people within a few metres, facing the camera. Side-on, far away, masked or sunglasses = likely missed.
- Build machine: Android SDK at `~/Android/Sdk` (platform android-36, build-tools 35 and 36). No Android Studio — build with Gradle from the command line. JDK installed is 25; the builder must pick Gradle/AGP versions that run on it, or install a supported JDK.
- No emulator or system image installed, and no phone connected yet. Final check needs the student's Android phone over USB with USB debugging on.

## Approaches considered

1. **Matching model on the phone (picked).** ML Kit finds faces; a pretrained face-embedding model (FaceNet or MobileFaceNet, TensorFlow Lite format) turns each face into a vector ("face fingerprint"); compare to the reference vector. Offline, fast, explainable in a viva. Trade-off: model file comes from an open-source project whose weight licence is unclear — fine for a demo, not for selling.
2. **Cloud face service.** Less ML code, but needs internet, an account/API key, adds delay per check, and uploads classmates' faces. Rejected: demo risk and privacy.
3. **OpenCV's classic recogniser (LBPH).** Needs many photos per person; poor from a single photo. Dropped.

## How it works

**Screen 1 — Choose person**

```
┌──────────────────────────┐
│       Face Finder        │
│                          │
│   [ photo thumbnail ]    │
│   Name: [ Priya      ]   │
│                          │
│  [ Pick photo ]          │
│  [ Start searching ]     │  ← enabled once a face is found in the photo
│                          │
│  "No face found in this  │  ← error states shown here
│   photo, try another"    │
└──────────────────────────┘
```

- "Pick photo" opens the system photo picker (no storage permission needed).
- The app runs face detection on the photo. 0 faces → error, pick again. More than 1 → use the largest face and say so. 1 → show the cropped face as the thumbnail.
- The reference face is turned into a vector once and kept in memory.
- Name is optional; blank shows as "Person". "Change" on screen 2 returns here.

**Screen 2 — Searching**

```
┌──────────────────────────┐
│ [face] Priya   [Change]  │
│┌────────────────────────┐│
││   live camera preview  ││
││  ┌──┐        ┌──────┐  ││
││  └──┘ grey   │Priya │  ││  ← green box + name + score on a match
││              │ 0.82 │  ││
││              └──────┘  ││
│└────────────────────────┘│
│  ✅ FOUND: Priya          │  ← banner; "Searching…" otherwise
│  Sensitivity ──●──────   │  ← match threshold slider
└──────────────────────────┘
```

- Camera permission asked on first entry; if refused, explain and offer to retry.
- Rear camera, portrait only (keeps box positions simple).
- Each analysed frame: ML Kit finds faces (fast mode, tracking on). Each face is cropped, resized to the model's input size, turned into a vector, and compared to the reference by cosine similarity.
- A face counts as a match when similarity ≥ threshold. The threshold has a sensible default and a slider, so it can be tuned in the demo room's lighting.
- **No flicker:** a tracked face (ML Kit gives each face a tracking id across frames) must match in 3 of its last 5 frames before it turns green and the alert fires.
- **Alert:** banner + vibration + short tone. While the person stays in view, repeat at most every 5 seconds.
- Frames that arrive while the previous one is still being processed are dropped (CameraX "keep only latest"), so the preview never lags.

## Testing

- JVM unit tests for the pure logic: cosine similarity, threshold decision, the 3-of-5 rule, alert cooldown.
- Build check: the app compiles and unit tests pass from the command line.
- Manual check on the student's phone with consenting classmates (or a photo on a laptop screen): found / not found / wrong person / no face in reference photo / camera permission refused.

## Calls made by the designer (check these)

- One person at a time, not a list.
- Reference photo picked from the gallery, not taken in-app.
- Sensitivity slider on screen (so it can be tuned live).
- Grey boxes on non-matching faces (so the audience sees it working).
- Nothing persists between launches; you pick the photo again each time.
- App name "Face Finder", portrait only, rear camera only.

## Left to the builder

- Exact model file: FaceNet (as used in an Apache-2.0 Kotlin example app) first; fall back to MobileFaceNet if it's too slow on the phone. Default threshold is set from the chosen model and checked on real faces. *(Decided in the plan: FaceNet-512 from that project's history, at most 3 faces per frame, default threshold 0.6 tuned on the phone.)*
- UI toolkit (Jetpack Compose is the default), minimum Android version, library versions, Gradle/JDK setup.
- Face crop margin, image normalisation and rotation handling.
- Downloading the model file needs the student's OK first (file name, source, size).
