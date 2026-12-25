# Snapshots Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task.

**Goal:** Keep an annotated camera frame each time the chosen person triggers the alert, and show them on the camera screen.

**Architecture:** `FaceAnalyzer` builds a `Snapshot` on alert frames where the person is visible; it rides in `SearchFrame`; the view model collects the newest 10; `SearchScreen` shows a thumbnail row and a full-screen dialog.

**Tech Stack:** Kotlin, Compose, android.graphics.Canvas, JUnit 4.

**Spec:** `docs/superpowers/specs/2026-12-25-snapshots-design.md`

## Global Constraints

- In memory only; nothing written to storage. At most 10 kept, newest first.
- Snapshot only on `fireAlert` frames with at least one confirmed face visible.
- Never put the user-typed name into a format string (a `%` in it would crash `String.format`).

## Review Focus

- A name containing `%` must not crash or skip frames.
- Alert on a frame where the person is not visible: no snapshot, no exception.
- "Change" then a new search starts with no snapshots.

---

### Task 1: Snapshot logic

**Files:** Create `app/src/main/java/com/example/facefinder/Snapshot.kt`; Test `app/src/test/java/com/example/facefinder/SnapshotTest.kt`

**Produces:** `data class Snapshot(image: Bitmap, time: LocalTime, score: Float)`; `fun <T> List<T>.pushNewest(item: T, max: Int): List<T>`; `fun snapshotScore(alert: Boolean, faces: List<ShownFace>): Float?`; `fun annotate(frame: Bitmap, faces: List<ShownFace>, name: String): Bitmap`

- [ ] Tests first: `newestFirst` (`listOf(2,1).pushNewest(3, 10) == listOf(3,2,1)`), `keepsAtMostMax` (10 items + 1 → newest 10), `noAlertNoSnapshot` (null), `alertWithoutVisibleMatchNoSnapshot` (null), `alertTakesBestConfirmedScore` (max similarity of confirmed faces only).
- [ ] Run `./gradlew testDebugUnitTest` → fails (functions missing).
- [ ] Implement; run again → all pass.

### Task 2: Wire it up

**Files:** Modify `SearchFrame.kt` (`snapshot: Snapshot? = null`), `FaceAnalyzer.kt` (takes `name`), `FaceFinderViewModel.kt` (`snapshots` flow, cleared in `startSearch`/`changePerson`), `MainActivity.kt`, `ui/SearchScreen.kt` (thumbnail row + dialog).

- [ ] `./gradlew installDebug` → "Installed on 1 device."; whole suite passes; commit.
