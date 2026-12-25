# Several reference photos per person — design

Status: approved in chat ("first check the snapshot feature then build it"), 2026-12-25.

## Why

One photo is one angle, one lighting, glasses on or off. When the person turns or the light changes,
their live score drops and the app can miss them. Several photos give several fingerprints to match.

## What the user gets

- "Pick photo" becomes "Pick photos": the system photo picker in multi-select, up to 5.
  Picking again replaces the set. One photo still works exactly as before.
- Each photo's largest face is used. Photos with no face (or that cannot be opened) are skipped:
  "Using 2 of 3 photos; 1 had no face or couldn't be opened."
- The choose screen shows the first face large and the others as small thumbnails below it, and a
  tip: "Tip: 3–5 photos from different angles and light work best."
- Matching: each live face's score is its best cosine similarity across all photos. The 3-of-5 rule,
  cooldown, slider and snapshots are unchanged. The camera screen shows the first face by the name.

## Goals / non-goals / anti-goals

- Goal: higher scores for the right person across angles and lighting.
- Non-goals: adding photos one at a time, removing single photos, saving the set between runs.
- Anti-goal: a stranger matching more easily. Each extra photo is one more chance of a close
  stranger, so the threshold is re-tuned on the phone afterwards (already planned).

## Approaches

1. **Best match across photos (chosen).** Keeps each angle's fingerprint, so a side view can match
   the side photo. Cost: slightly more false-match chances; 5 cosine comparisons per face (negligible).
2. Average the photos' embeddings into one. Fewer false matches, but blurs the angles together and
   loses most of the benefit.
3. Majority vote across photos. More code, no clear gain at 5 photos.

## Calls made by the builder

- Single-photo messages stay word for word. With several photos, "none usable" reads
  "None of these photos had a usable face. Try others."
- The group-photo note becomes "N photos had several faces; using the largest face in each."
  for several photos (single photo keeps "Found N faces, using the largest one.").
