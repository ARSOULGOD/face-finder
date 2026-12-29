# Decisions

Who decided is in brackets: **[user]** = Arnav in chat, **[side chat]** = Arnav in a side chat, relayed by
another session, **[Claude]** = a call Claude made where the user left it open or delegated it. The
detailed reasoning lives in the design docs under `docs/superpowers/specs/`. If this file and a design
doc disagree, the newer entry wins; note the conflict here.

## Android app (branch `main`)

- **A1 — Native Android, on-device matching.** Kotlin + Jetpack Compose, CameraX, ML Kit face detection
  (with tracking IDs), FaceNet-512 TFLite embeddings, cosine similarity. [user: native Android; Claude: stack]
- **A2 — Matching rules.** A face is confirmed in 3 of its last 5 frames; alerts at most every 5 s; at
  most the 3 largest faces per frame; 10% crop margin. [Claude]
- **A3 — Threshold 0.50.** Tuned on the phone: wrong person ≤ 0.27, right person ≈ 0.70; midpoint
  chosen. Only one wrong person measured so far. [user approved after the phone test]
- **A4 — Up to 5 reference photos, best score wins.** A side view can match the side photo. [user]
- **A5 — Snapshots of the chosen person only**, taken on an alert frame that itself scores ≥ threshold;
  newest 10, in memory, cleared on Change or close. [user: chosen person only; Claude: the rest]
- **A6 — Nothing stored on the phone.** Photos and snapshots stay in memory. [Claude, from the consent
  framing of the demo]
- **A7 — FaceNet weights are git-ignored** (licence unclear, demo use only); `scripts/get-model.sh`
  fetches them. [Claude]

## Website + Solace (branch `web-solace`)

- **W1 — A website instead of the app**, so iPhones work. The Android app is kept as it is. [user]
- **W2 — Phone → Solace broker (MQTT) → server → Solace → phone.** Frames flow phone → server all the
  time; server → phone only for acks, search messages and alerts. [user, whiteboard]
- **W3 — Two roles (RBAC): admin and phone user**, enforced on the website and inside Solace with one
  ACL profile per role using `$client-username`. [user: RBAC; Claude: enforced in both places]
- **W4 — Heartbeat + acknowledgement** phone ↔ server, default every 60 s; lost after 2 missed; Solace
  "last will" marks a dropped phone offline at once. [user: 1–2 min; Claude: 60 s and the will]
- **W5 — Every alert identifies the phone**: username, device ID, search number, frame sequence number,
  time, location. IP not used (a tunnel hides it). [user]
- **W6 — Alerts go only to the phone that saw the person, plus the admin.** [user]
- **W7 — Matching moves to the server**, same model and rules as the app; OpenCV YuNet finds faces (the
  browser has no ML Kit); 3-of-5 is per phone. [Claude, approved with the design]
- **W8 — Reached from anywhere through Cloudflare; no same-Wi-Fi mode.** [side chat]
- **W9 — Quick tunnel now, own domain before the Delhi–Mumbai demo; both start modes kept**
  (`run.sh quick`, `run.sh fixed`). Rejected: ngrok (1 GB/month free), Tailscale Funnel (beta,
  unpublished bandwidth limit). [user]
- **W10 — Phones are told when a search starts, changes and stops**; they get only the person's name,
  never the photos; every frame carries the search number and old numbers are dropped. [side chat; user
  confirmed "phones only see the names"]
- **W11 — The admin sends each search to all phones or to selected phones**, and can change the phones
  while it runs; "within N km of a phone" helps pick them. Each phone gets its own search topic, so
  phones outside a search never learn of it. [user: both options; Claude: per-phone topics, km helper]
- **W12 — Every phone shares its location from Start**, logged with every heartbeat. No location, no
  start. [user]
- **W13 — SQLite database** on the laptop (`web/data/facefinder.db`): accounts, searches with photos,
  alerts with snapshots, location log. Kept until the admin deletes them; frames never stored.
  Rejected: PostgreSQL (only pays off with several servers), files + memory (lost on restart). [user: a
  database and logging; Claude: SQLite]
- **W14 — Login throttle** (5 wrong passwords lock that username for 5 minutes), because the site is
  public. [Claude]
- **W15 — Around 100 phones**: Solace created with 1,000 connections; `run.sh fixed` needed at that
  size; searches sent only to nearby phones because one laptop cannot match 100 video streams. [Claude,
  from the user's 100-phone example]
- **W16 — One search at a time.** [Claude; revisit if two cities need searches at once]
- **W17 — Defaults**: frame 500 ms, JPEG 640 px at quality 0.7 (admin-adjustable), threshold 0.50 until
  re-tuned on the server. [Claude]

## Process

- **P1 — Plan before code** (brainstorm → design doc → plan → test-first build). [user]
- **P2 — All downloads for the website build approved up front.** [user, 2026-12-29]
- **P3 — Build the website plan subagent-driven; Claude decides on the user's behalf while they are in a
  meeting.** Decisions made that way are added below. [user, 2026-12-29]
- **P4 — Private GitHub repository**, `main` = Android app, `web-solace` = website (it also contains
  the app it grew from). [user: new repo, two branches; Claude: private, branch names]
- **P5 — FaceFinder may continue as a product after the demo.** `PRODUCT.md` describes the website
  (platform web); the Android app stays as it is. Who the product is for is still open. [user, 2026-12-30]

## Decided on the user's behalf during the build

(Appended as the build goes; each line says what was decided, why, and what it costs if wrong.)
- **B1 — Broker runs with 100 connections, not 1,000, for now.** Solace needs 5.51 GiB for 1,000 and
  Docker Desktop has 4.22 GiB; Solace only accepts 100, 1000, 10000…. Changing Docker Desktop's memory
  is your setting, so I left it. Cost: about 97 phones at once until Docker Desktop gets ≥ 6 GiB and the
  container is recreated with 1000 (`web/broker.sh`).
- **B2 — Steps that need real phones, a classmate or a domain wait for you.** I replace each with the
  closest laptop-only check (a Python client acting as a phone through the website) and list them as
  pending. Cost: iPhone- or Android-specific problems show up later.
- **B3 — Built in parallel to meet the 4:30 deadline.** Some tasks ran side by side on separate files,
  Task 10 was folded into Task 9, and the README was reviewed in the final review. Cost: none seen; the
  final review found no mixed-up commits.
- **B4 — JS tests run with `node --test tests/*.test.mjs`** (Node 24 rejects a bare folder).
- **B5 — Removing the only chosen phone stops the running search** instead of widening it to all phones.
- **B6 — The server's broker connection uses a unique client ID per run** (`ff-server-<random>`), so a
  test run can never knock a live server off; the broker username stays `ff-server`.
- **B7 — Request size capped at about 53 MB** (5 photos × 10 MB plus form fields), so strangers can't
  flood the public site before logging in.
- **B8 — A phone keeps running on a weak GPS signal**; only refusing location stops it.
- Full list of build rulings and deferred review findings: `docs/superpowers/plans/2026-12-29-web-solace-followups.md`.
- **B9 — Broker and face model are configurable.** The broker lives in its own `broker/` folder;
  `broker/broker.env` (git-ignored) says where it is (host, ports, VPN, encryption, admin login) and the
  server reads it at start-up; `run.sh` starts a local broker only when the host is this machine. The face
  model, its preparation, the face finder's score and the default threshold are in `web/model.env`; the
  model's input size is read from the file. [user: configurable broker in its own folder, configurable
  model; Claude: `KEY=value` files readable by both shell and Python, defaults identical to before]
- **B10 — UI redesign: FaceFinder with a header, tabs and tables.** Each admin tab is its own page
  (Search, Alerts, Phones, History, Users, Settings; the phone has Camera and Help), built by the server
  from one layout so the header never differs. Frosted-glass panels in the palette #6F5849, #A78B71,
  #E5BF89, #F6EBCE; all values are CSS variables, so a new palette is one block of `style.css`. Two other
  palettes are drawn in `docs/mockups/` (teal, amber) and not applied. [user: name, header with role and
  tabs, glassmorphism, palette, tables, not vibe-coded; Claude: server-filled templates rather than a JS
  framework, one admin script started per page, phone users labelled "User"]
- **B11 — The site switched to the aqua design.** Palette #E3FDFD, #CBF1F5, #A6E3E9, #71C9CE, with a deep
  teal (#1F6F74) added for text and buttons because the four colours are too pale to read on. Floating pill
  header, the current tab a white pill, pill buttons and fields, lighter glass, table headers in small
  capitals, a status dot on each count card, each phone's device ID under its name. The FOUND screen stays
  green. The brown, teal, amber and blue mockups stay in `docs/mockups/`. [user: switch to the aqua mockup;
  Claude: the deep teal, the green FOUND screen]
- **B12 — The visual system is written down in `DESIGN.md`** (with `.impeccable/design.json` for design
  tools), taken from `style.css` as it is. The old `design.md` map became `ARCHITECTURE.md`, because Macs
  treat `design.md` and `DESIGN.md` as the same file. Guiding image: "The Glass Control Room"; mood precise
  and trustworthy. [user: rename the map, keep the CSS colour names, precise and trustworthy; Claude: the
  guiding image]
