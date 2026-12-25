# Snapshots of the moment the person is found — design

Status: approved in chat ("Only the chosen person, go ahead"), 2026-12-25.

## Why

During the demo, show proof of each find: the exact camera moment the app recognised the chosen person.

## What the user gets

- Each time the FOUND alert fires (vibration + beep, at most once per 5 s), the app keeps that camera
  frame with a green box and "name score" drawn on the chosen person, plus the time and score.
- On the camera screen, above the FOUND / Searching banner, a row of thumbnails, newest first, labelled
  "Snapshots (N)". It appears only after the first snapshot.
- Tapping a thumbnail opens it full screen with "name · 10:42:13 · score 0.74"; a tap or Back closes it.
- The latest 10 are kept. "Change" or closing the app clears them.

## Goals / non-goals / anti-goals

- Goal: one snapshot per alert, at the exact frame of the alert.
- Non-goals: saving to the gallery, sharing, snapshots of other people.
- Anti-goals: storing classmates' images on the phone (the original design persists nothing);
  snapping bystanders.

## Approaches

1. **Keep the analysis frame (chosen).** The analyzer already holds the upright frame bitmap; keeping
   a copy is instant and is the exact moment. Cost: low resolution (CameraX analysis targets 640×480).
2. Take a full-resolution photo with CameraX ImageCapture. Sharper, but arrives a fraction of a second
   later (the person may have moved) and adds a second use case and more code.
3. Snap on every detected face. Rejected by the user: it would snap bystanders on every frame.

## Calls made by the builder

- No snapshot when the alert fires on a frame where the person is not visible (the matcher keeps a
  person "found" through brief detection gaps); the next alert, 5 s later, can take one.
- Snapshots are collected in the view model's `onFrame`, which sees every frame, so the StateFlow
  conflation that can drop an alert cannot drop a snapshot.
- Memory: about 1.2 MB per snapshot, 10 kept, about 12 MB at most.
