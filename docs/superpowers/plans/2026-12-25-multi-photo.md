# Multi-photo Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task.

**Goal:** Let the user pick up to 5 photos of the person and match each live face against the best of them.

**Architecture:** `PickState.Ready` and `Reference` carry lists of faces and embeddings; `FacePipeline.search` scores against all; the choose screen shows them and a summary line.

**Tech Stack:** Kotlin, Compose, ActivityResultContracts.PickMultipleVisualMedia, JUnit 4.

**Spec:** `docs/superpowers/specs/2026-12-25-multi-photo-design.md`

## Global Constraints

- At most 5 photos. One photo behaves and reads exactly as today.
- Score = max cosine similarity over the photos' embeddings.

## Review Focus

- All photos unusable → an error, never a Ready state with no embeddings.
- A photo that fails to decode is skipped, not fatal, when others work.
- The picker returns an empty list when cancelled → nothing changes.

---

### Task 1: Matching and summary logic

**Files:** Modify `FaceMath.kt`, `FaceMathTest.kt`; Create `PhotoSummary.kt`, `PhotoSummaryTest.kt`

**Produces:** `fun bestSimilarity(embedding: FloatArray, references: List<FloatArray>): Float`;
`fun photoSummary(picked: Int, used: Int, groupPhotos: Int, firstFaceCount: Int): String?`

- [ ] Tests first: `bestSimilarityTakesMax`, `bestSimilaritySingleEqualsCosine`; summary: single photo one face → null; single photo 3 faces → "Found 3 faces, using the largest one."; 3 picked 2 used → "Using 2 of 3 photos; 1 had no face or couldn't be opened."; 3 picked 3 used 2 group → "2 photos had several faces; using the largest face in each."
- [ ] Run tests → fail (missing). Implement → pass.

### Task 2: Wire it up

**Files:** `FacePipeline.kt` (`search(frame, references: List<FloatArray>)`), `FaceAnalyzer.kt`, `FaceFinderViewModel.kt` (`onPhotosPicked(uris: List<Uri>)`), `MainActivity.kt` (PickMultipleVisualMedia(5)), `ui/ChooseScreen.kt`.

- [ ] `./gradlew testDebugUnitTest installDebug` → all pass, "Installed on 1 device."; commit.
