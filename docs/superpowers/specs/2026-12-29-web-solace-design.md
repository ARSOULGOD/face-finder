# Face Finder on the web, through Solace — design

Status: approved in chat, 2026-12-29 ("Only the phone that saw the person, plus the admin … yes").
Updated the same day with two decisions the user made in a side chat (relayed by another session):
phones reach the laptop only through a tunnel, and phones are told when a search starts and stops.
The user's whiteboard: Phone —(heartbeat + video frames)→ Solace broker → Server (matching);
heartbeat acks flow back Server → Solace → Phone.

## Why

The Android app cannot run on iPhones, and it only ever helps the one phone holding it. The next step is a
system: any phone (iPhone or Android) opens a website and becomes a camera. Frames travel as events
through a Solace PubSub+ broker to one server that does the matching and alerts the moment it finds the
person. It is a college demo of event-driven architecture that should grow to many phones, with the server
in control. Classmates who appear on camera have agreed to it.

## What the user gets

Two roles on one website (RBAC):

- **Admin** (on the laptop that runs the server):
  - logs in; adds and removes phone users (username + password)
  - sets the person: a name and up to 5 photos (the largest face in each is used; same notes as the app:
    "Using 2 of 3 photos; 1 had no face or couldn't be opened.")
  - sees a live list of phones: online, lost (missed heartbeats) or offline
  - sees alerts as they happen: snapshot with the green box and "name score", phone username, device ID,
    frame number, time, score, and location when the phone shares it
  - changes settings live: frame interval (default 500 ms), JPEG quality (default 0.7), match threshold
    (default 0.50, to be re-tuned), heartbeat interval (default 60 s)
  - sees the current public link as text and as a QR code for phones to scan (the link changes every run)
  - clears alerts and the person's photos
- **Phone user** (normal user):
  - logs in on the phone's browser and taps Start (the tap also unlocks sound and keeps the screen awake)
  - sees the camera and a status line: "connected · last ack 12 s ago", "server not answering", or
    "disconnected, retrying"
  - until the admin starts a search the screen says "Waiting for the admin to start a search" and the
    phone sends heartbeats only; during a search it says "Searching for <name>" and sends frames; when
    the admin stops the search it stops sending. The phone gets only the name, never the photos.
  - can tick "Share my location" (the browser asks permission); off by default
  - on an alert for this phone: a full-screen FOUND banner with the name and score, a beep, and on Android
    a vibration (iPhones cannot vibrate from a web page)
- A phone never sees another phone's camera, location or alerts. Only the phone that saw the person and
  the admin get the alert.

## How it fits together

```
Phone browser ──wss://<link>/mqtt──▶ Cloudflare tunnel ──▶ website ──ws──▶ Solace ──▶ matching server
                                                                  Solace ◀── alerts, acks, search ◀──┘
Admin browser ── same website (or localhost on the laptop); live feed from Solace, images over HTTPS
```

- **One HTTPS address.** Browsers only allow the camera on HTTPS (or localhost). The website serves the
  pages and forwards `/mqtt` WebSocket traffic to Solace's MQTT-over-WebSocket port, so each phone has
  one address to reach. The phone's MQTT session is still with Solace; the website only forwards bytes,
  and only for logged-in users.
- **Reached from anywhere through a Cloudflare quick tunnel** (the user's decision; no same-Wi-Fi mode).
  `cloudflared` (no account) gives a trusted `https://…trycloudflare.com` link to the website, so phones
  on mobile data or any Wi-Fi can join and iPhones see no certificate warning. Limits: the link changes
  every run, at most 200 requests in flight, no uptime promise, and the laptop needs internet for the
  whole demo. A fixed link would need a named tunnel and a domain on Cloudflare: a later upgrade.
- **Only the website goes through the tunnel.** Broker ports (including the Broker Manager and SEMP on
  8080) are bound to 127.0.0.1. For working on the laptop alone, the website also runs on
  `http://localhost` without the tunnel.
- **The site is public**, so logins, Solace permissions and refusing unauthenticated broker clients are
  required from the first demo.

### Topics (MQTT, all QoS 0 so a late frame is dropped, not queued)

| Topic | From → to | Carries |
|---|---|---|
| `ff/frames/{user}` | phone → server | device ID, search number, frame sequence number, time, JPEG, location or null |
| `ff/hb/{user}` | phone → server | device ID, heartbeat sequence number, time |
| `ff/ack/{user}` | server → phone | the heartbeat sequence it answers, time, current settings, current search or none |
| `ff/alert/{user}` | server → that phone | alert ID, person's name, score, frame sequence, time |
| `ff/search` | server → every phone | the current search (number and person's name), or none when stopped |
| `ff/status/{user}` | broker → server | the phone's "last will": sent by Solace when the phone drops |
| `ff/admin/alerts` | server → admin | the alert plus phone, device, location; image fetched over HTTPS |
| `ff/admin/phones` | server → admin | the phone list with status |

`{user}` is the login name. Usernames are lowercase letters, digits, `_` and `-` (no `/`: Solace's
per-user permission rule needs the name to be one whole topic level).

### Roles enforced twice

- **Website:** each account has a role; admin pages and admin APIs refuse phone users, the phone page
  refuses admins, and nothing works logged out.
- **Solace:** every account is also a Solace client username. One ACL profile for all phones, using
  `$client-username`, allows publishing only to that phone's own `frames`, `hb` and `status` topics and
  subscribing only to its own `ack` and `alert` topics and to `ff/search`. Only the server may publish
  on `ff/search`. The admin profile may only subscribe to `ff/admin/#`. The server's own account may do everything. Solace's catch-all `default` username is
  disabled and the VPN switched to internal authentication, so unknown logins are refused.
- Each account has two secrets: the website password (stored hashed) and a random broker password the
  server generates, keeps, and hands to that user's page after login. Users never type the broker
  password.

### Heartbeat and liveness

- The phone sends a heartbeat every heartbeat interval; the server answers at once with an ack carrying
  the current settings. When the admin changes a setting, the server also pushes an ack to every online
  phone, so a new frame interval applies within a second.
- Server side: a phone is **online** while its last heartbeat is at most 2 intervals + 5 s old, **lost**
  after that, and **offline** when its last-will message arrives (the broker noticed the connection die)
  or it logged out. A new heartbeat makes it online again.
- Phone side: if no ack has arrived for 2 intervals + 5 s, the status line says "server not answering".

### Search state

- Setting the person starts a new search with the next search number (numbers only grow); clearing the
  person stops the search. Each change is published at once on `ff/search`, and every ack repeats the
  current state, so a phone that joins late (it sends a heartbeat as soon as it connects) or misses a
  push catches up within one heartbeat.
- Phones send frames only while a search is on, and each frame carries the search number. The server
  drops frames whose number is not the current search, so a frame sent just before a switch cannot
  alert for the previous person. The search message carries the name and number only, never photos.

### Matching (on the server)

Ported from the Android app, same rules, so the same model gives the same scores:

- Face finder: OpenCV's YuNet detector (the browser has no ML Kit). Up to the 3 largest faces per frame.
- Crop: face box grown by 10% each side, kept inside the image; resized to 160×160 RGB (bilinear);
  per-image standardisation `(x − mean) / max(std, 1/√n)`; FaceNet-512 (`facenet_512.tflite`, the
  app's file, git-ignored, read from `app/src/main/assets/`); cosine similarity; best score across the
  person's photos.
- Reference photos are scaled to at most 1280 px on the long side before finding faces, like the app.
- Confirmation, **per phone**: a frame is a hit when any checked face scores ≥ threshold; the alert fires
  when 3 of that phone's last 5 frames were hits and its last alert was ≥ 5 s ago. (The app tracked
  each face across frames with ML Kit IDs; YuNet has no IDs, and with one person to find, per-phone is
  enough.)
- Snapshot: the alert frame with a green box and "name score" drawn on the best face, only when that
  frame itself scores ≥ threshold (same rule as the app's snapshots).
- Frames are handled newest-first per phone: if the matcher is busy, an older waiting frame from the
  same phone is replaced, so a slow laptop never builds a backlog.
- The threshold starts at 0.50 (the app's tuned value) and must be re-checked, because YuNet crops
  differ a little from ML Kit's.
- With no person set, frames are dropped unmatched. A phone's 3-of-5 history resets when the person
  changes.
- Phones are untrusted input: a frame that is not valid JSON, lacks a whole-number sequence, or whose
  JPEG is over 1 MB or will not decode is dropped. Photo uploads: at most 5, each at most 10 MB, and
  must decode as an image.

### Restarts

The server re-applies its broker settings and every account at start-up, and doing so twice changes
nothing, so a fresh broker container just works. Phones reconnect by themselves.

### Identifying the phone

Every frame carries the username, a device ID (random, kept in the browser), a frame sequence number and
the time; the alert repeats them, plus the location if shared. The IP address is not used: through a
tunnel every phone arrives from the same address.

## Goals

- Any phone with a modern browser (Safari on iPhone, Chrome on Android) can be a camera.
- Phone → Solace → server → Solace → phone and admin, as on the whiteboard, with heartbeats and acks.
- Admin and phone roles enforced on the website and in the broker.
- An alert reaches the phone and the admin within about a second of the third matching frame.

## Non-goals

- Changing or retiring the Android app (it stays as it is).
- Several people searched for at once; boxes drawn live on the phone; per-face tracking.
- Many dozens of phones (one laptop does all matching; a handful is the target).
- Password reset, login rate limits, user self-sign-up.

## Anti-goals (a failure even if it works)

- Frames kept anywhere: they are matched in memory and dropped. Only alert snapshots and the person's
  photos stay on the laptop, in memory, until the admin clears them or the server stops.
- One phone able to see another phone's frames, alerts or location.
- The broker reachable from the network except through the logged-in website.

## Constraints

- Camera needs HTTPS (or localhost). iPhones cannot vibrate from a web page. Solace "last will" messages
  are at most 1,600 bytes.
- Laptop: Python 3.12, Node 24 (for JS tests only), Docker Desktop, 4 CPUs, 13 GB RAM.
- Downloads are approved and done: Solace PubSub+ Standard image, Python packages (FastAPI, uvicorn,
  paho-mqtt, ai-edge-litert, OpenCV headless, NumPy, python-multipart, itsdangerous, httpx, pytest),
  mqtt.js 5.18.1 (browser bundle), YuNet `face_detection_yunet_2023mar.onnx`, cloudflared 2026.12.2;
  segno 1.6.6 (QR codes); still to fetch: two public-domain test portraits.
- Privacy: everyone in front of a phone is sent to the laptop, through Cloudflare (TLS ends at
  Cloudflare's edge); the README's consent note says both.
- Data use: each phone uploads every frame. At 2 frames/s and roughly 40 KB a frame (an estimate, to
  be measured in the first phone test) that is about 80 KB/s, roughly 290 MB an hour per phone, so
  frame interval and JPEG quality are admin settings.
- The laptop needs a working internet connection for the whole demo.

## Approaches considered

1. **Browser → website's HTTPS address → forwarded to Solace's WebSocket port** (picked). One address,
   one tunnel link; costs a small forwarding route in the server.
2. Browser → Solace's own secure WebSocket port (8443). Needs a second tunnel link and a certificate set
   up inside the broker, and puts the broker itself on the internet.
3. Browser → website over plain HTTP uploads, website publishes to Solace. Simplest, but the phone no
   longer talks to the broker, which is the point of the whiteboard.

Face finding in the browser (a web face detector) was set aside: it needs a model on every phone and
drains phones; the server can do it for a handful of phones.

## What the user decided

- Build it as a website so iPhones work; set the Android app aside.
- Phone → Solace → server for frames; server → phone only for alerts and heartbeat acks.
- RBAC with admin (server side) and normal user (phone).
- Heartbeat and acknowledgement between phone and server, about every 1–2 minutes.
- Each alert identifies the phone (ID, sequence number, location).
- Alerts go only to the phone that saw the person, plus the admin.
- All downloads approved up front.
- Phones connect from anywhere through a tunnel; the same-Wi-Fi option is dropped (side chat).
- Phones are told when a search starts, changes and stops; they get the name, never the photos; frames
  carry the search number (side chat).

## My calls (left open by the user, settled here)

- Defaults: frame every 500 ms, heartbeat every 60 s, lost after 2 missed, threshold 0.50, JPEG 640 px
  wide at quality 0.7 (admin can set 0.30–0.95), sent as base64 inside JSON.
- Because the site is public: 5 wrong passwords for one username within 5 minutes block that username's
  logins for 5 minutes (same "Wrong username or password." message).
- The admin page's QR code is drawn by the server (`segno`); `run.sh tunnel` hands the server its link.
- Accounts in a JSON file under `web/data/` (git-ignored); the person, alerts and snapshots in memory.
  The first admin is made from the command line.
- Admin's live feed comes through Solace (`ff/admin/#`); snapshot images over HTTPS.
- Code in a new `web/` folder; Python package `facefinder_web`; plain HTML and JavaScript, no build step.

## Still open (the user's call)

- Should phones also see a photo of the person? Default until decided: name only.

## Left to the builder

- YuNet's confidence threshold (start from OpenCV's sample default) and exact page styling.
- Retry and back-off details for the browser's MQTT reconnects.
