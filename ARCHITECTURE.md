# Architecture overview

Face Finder finds one chosen person with phone cameras, for a college demo where every classmate who
appears has agreed. There are two versions. This page is the map; the full designs are linked.

## 1. Android app (branch `main`)

One phone does everything: pick up to 5 photos of the person, point the camera around, and the phone
alerts (green box, FOUND banner, vibration, beep) when that person is in view.

```
Camera frame → ML Kit (find faces) → crop → FaceNet-512 (fingerprint) → best cosine score vs the photos
            → 3 of 5 frames ≥ 0.50 → alert + snapshot
```

Full designs: `docs/superpowers/specs/2026-12-24-face-finder-design.md`,
`…/2026-12-25-snapshots-design.md`, `…/2026-12-25-multi-photo-design.md`.

## 2. Website + Solace (branch `web-solace`)

Any phone (iPhone or Android) opens a website and becomes a camera; one server does the matching.

```
Phone browser ──wss://<link>/mqtt──▶ Cloudflare tunnel ──▶ website ──ws──▶ Solace ──▶ matching server ─▶ SQLite
                                                                  Solace ◀── acks, searches, alerts ◀──┘
Admin browser ── same website: start searches, pick phones, watch alerts, history, locations
```

- **Roles:** admin and phone user, enforced by website logins and by Solace permissions.
- **Phones:** log in, tap Start (camera + location required), wait for a search, stream frames while in
  one, get a FOUND alert only if they saw the person. They see only the person's name.
- **Admin:** starts a search (name, up to 5 photos, all or selected phones), changes phones mid-search,
  sees phones online/lost/offline with locations, live alerts with snapshots, and the history.
- **Events (MQTT topics):** `ff/frames/{user}`, `ff/hb/{user}`, `ff/ack/{user}`, `ff/search/{user}`,
  `ff/alert/{user}`, `ff/status/{user}` (last will), `ff/admin/alerts`, `ff/admin/phones`.
- **Pages:** one header on every page (FaceFinder, the role's tabs, Admin or User, Log out). Admin tabs:
  Search, Alerts, Phones, History, Users, Settings. Phone tabs: Camera, Help. Glass panels and tables;
  the palette is CSS variables in `web/facefinder_web/static/style.css`; the visual system is `DESIGN.md`.
  Mockups: `docs/mockups/`.
- **Storage:** SQLite on the laptop: accounts, searches with photos, alerts with snapshots, location log.
  Frames are never stored.
- **Reach:** `run.sh quick` (free changing link) now; `run.sh fixed` (own domain) before the remote demo.

Full design: `docs/superpowers/specs/2026-12-29-web-solace-design.md`.
Build plan: `docs/superpowers/plans/2026-12-29-web-solace.md`.
Why each choice was made: `decision.md`.
