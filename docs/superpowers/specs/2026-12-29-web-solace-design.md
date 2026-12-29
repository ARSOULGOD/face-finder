# Face Finder on the web, through Solace — design

Status: approved in chat, 2026-12-29. Built up over several messages the same day; the decision log at
the end says which message settled what. The user's whiteboard: Phone —(heartbeat + video frames)→
Solace broker → Server (matching); heartbeat acks flow back Server → Solace → Phone.

## Why

The Android app cannot run on iPhones and only helps the one phone holding it. The next step is a
system: any phone (iPhone or Android) opens a website and becomes a camera. Frames travel as events
through a Solace PubSub+ broker to one server that does the matching and alerts the moment it finds the
person. Example the user gave: a person is lost in Mumbai; the admin (say, in Delhi) sends the search to
the 10 phones in Mumbai, not to a phone in Assam. It is a college demo of event-driven architecture that
should grow to around 100 phones, with the server in control. Classmates who take part have agreed.

## What the user gets

Two roles on one website (RBAC):

- **Admin** (works on the laptop that runs the server, or through the same link):
  - logs in; adds and removes phone users (username + password)
  - **starts a search**: the person's name, up to 5 photos (the largest face in each is used; same notes
    as the app: "Using 2 of 3 photos; 1 had no face or couldn't be opened."), and who gets it:
    **all phones** or **selected phones**. Selecting is helped by "tick phones within N km of a phone",
    using the phones' logged locations. Phones can be added or removed while the search runs. One search
    runs at a time; starting a new one stops the old one. The admin can stop the search.
  - sees every phone user: online, lost (missed heartbeats) or offline; last heartbeat; last location
    (coordinates); its location history; can clear a phone's location log
  - sees alerts as they happen: snapshot with the green box and "name score", phone, device ID, frame
    number, time, score, location
  - **History**: every past search with its name, who started it, start and stop time, which phones,
    photos, and its alerts. Kept until the admin deletes that search.
  - changes settings live: frame interval (default 500 ms), JPEG quality (0.7), match threshold (0.50,
    to be re-tuned), heartbeat interval (60 s, also how often locations are logged)
  - sees the current public link as text and as a QR code; can copy it to send to far-away phones
- **Phone user** (normal user):
  - logs in on the phone's browser and taps Start. Start asks for the **camera and location**; the
    phone joins only when both are allowed. Without location it shows "Turn on location to start".
  - status line: "connected · last ack 12 s ago · round trip 80 ms", "server not answering", or
    "disconnected, retrying"
  - not in a search: "Waiting for the admin to start a search"; sends heartbeats (with location) only
  - in a search: "Searching for <name>"; sends frames. Phones get **only the name**, never the photos.
  - on an alert for this phone: full-screen FOUND banner with the name and score, a beep, and on
    Android a vibration (iPhones cannot vibrate from a web page)
- A phone never sees another phone's camera, location, searches or alerts. Only the phone that saw the
  person and the admin get the alert. A phone outside the search never learns the search exists.
- Phones connect once and stay connected. A new search reaches them by itself; nothing to copy or
  click per search.

## How it fits together

```
Phone browser ──wss://<link>/mqtt──▶ Cloudflare tunnel ──▶ website ──ws──▶ Solace ──▶ matching server ─▶ SQLite
                                                                  Solace ◀── acks, searches, alerts ◀──┘
Admin browser ── same website (or localhost on the laptop); live feed from Solace, images over HTTPS
```

- **One HTTPS address.** Browsers allow the camera and location only on HTTPS (or localhost). The
  website serves the pages and forwards `/mqtt` WebSocket traffic to Solace's MQTT-over-WebSocket port.
  The phone's MQTT session is still with Solace; the website only forwards bytes, and only for logged-in
  users.
- **Reached from anywhere through Cloudflare** (no same-Wi-Fi mode). Start modes, same code:
  - `run.sh quick` (now): a Cloudflare quick tunnel, no account. Free, but the link changes every time
    the tunnel restarts, so far-away phones need the new link each run, log in again and allow camera
    and location again; at most 200 requests in flight; no uptime promise. Fine for building and testing.
  - `run.sh fixed` (before the Delhi–Mumbai demo): a named Cloudflare tunnel on the user's own domain,
    e.g. `https://facefinder.<domain>`. Needs a free Cloudflare account and a domain whose DNS is on
    Cloudflare. The link never changes and the quick-tunnel limits go away; needed for around 100 phones.
  - `run.sh local`: the laptop only, `http://localhost`, for development.
- **Only the website goes through the tunnel.** Broker ports (including the Broker Manager and SEMP on
  8080) are bound to 127.0.0.1.
- **The site is public**, so logins, Solace permissions and refusing unauthenticated broker clients are
  required from the first demo.
- The laptop needs internet for the whole demo.

### Topics (MQTT, all QoS 0 so a late frame is dropped, not queued)

| Topic | From → to | Carries |
|---|---|---|
| `ff/frames/{user}` | phone → server | device ID, search number, frame sequence number, time, JPEG, location |
| `ff/hb/{user}` | phone → server | device ID, heartbeat sequence number, time, location |
| `ff/ack/{user}` | server → phone | the heartbeat sequence it answers, time, settings, this phone's search or none |
| `ff/search/{user}` | server → that phone | this phone's current search (number and name), or none |
| `ff/alert/{user}` | server → that phone | alert ID, person's name, score, frame sequence, time |
| `ff/status/{user}` | broker → server | the phone's "last will": sent by Solace when the phone drops |
| `ff/admin/alerts` | server → admin | the alert plus search, phone, device, location; image fetched over HTTPS |
| `ff/admin/phones` | server → admin | the phone list with status and last location |

`{user}` is the login name: lowercase letters, digits, `_` and `-` (no `/`: Solace's per-user
permission rule needs the name to be one whole topic level).

### Roles enforced twice

- **Website:** each account has a role; admin pages and APIs refuse phone users, the phone page refuses
  admins, and nothing works logged out. Five wrong passwords for one username within 5 minutes block that
  username for 5 minutes, answered exactly like a wrong password.
- **Solace:** every account is also a Solace client username. One ACL profile for all phones, using
  `$client-username`, allows publishing only to that phone's own `frames`, `hb` and `status` topics and
  subscribing only to its own `ack`, `search` and `alert` topics. The admin profile may only subscribe
  to `ff/admin/#`. Only the server's account publishes acks, searches and alerts. The catch-all
  `default` username is disabled and the VPN uses internal authentication, so unknown logins are refused.
- Each account has two secrets: the website password (stored hashed) and a random broker password the
  server generates, keeps, and hands to that user's page after login.

### Heartbeat, liveness and location

- The phone sends a heartbeat, carrying its location, right after connecting and then every heartbeat
  interval; the server answers at once with an ack carrying the settings and this phone's search. When
  the admin changes a setting, the server also pushes an ack to every online phone.
- Every heartbeat's location is written to the location log. Frames carry the location too (alerts keep
  it), but are not logged.
- Server side: a phone user is **online** while its last heartbeat is at most 2 intervals + 5 s old,
  **lost** after that, and **offline** when its last-will message arrives, it logged out, or it has not
  connected since the server started.
- Phone side: no ack for 2 intervals + 5 s → "server not answering". Location turned off → the phone
  stops and shows "Turn on location to start".
- A web page reads the location only while it is open, so phones keep the page open (they already must
  for the camera).

### Searches

- A search has a number (never reused, counting up across restarts), the person's name, photos, who
  started it, and its phones: all phone users, or a chosen list.
- On any change (start, stop, phones changed) every phone user is sent its own state on
  `ff/search/{user}`: the search if it is in it, otherwise none. Every ack repeats the state, so a phone
  that joins late or misses a push catches up within one heartbeat.
- Phones send frames only while they are in a search, and each frame carries the search number. The
  server drops frames from phones not in the search, or whose number is not the current search, so a
  frame sent just before a switch cannot alert for the previous person.
- After a server restart the running search continues with the same number and phones.

### Matching (on the server)

Ported from the Android app, same rules, so the same model gives the same scores:

- Face finder: OpenCV's YuNet detector. Up to the 3 largest faces per frame.
- Crop: face box grown by 10% each side, kept inside the image; resized to 160×160 RGB (bilinear);
  per-image standardisation `(x − mean) / max(std, 1/√n)`; FaceNet-512 (`facenet_512.tflite`, the app's
  file, git-ignored, read from `app/src/main/assets/`); cosine similarity; best score across the photos.
- Reference photos are scaled to at most 1280 px on the long side before finding faces.
- Confirmation, **per phone**: a frame is a hit when any checked face scores ≥ threshold; the alert fires
  on a hit frame when 3 of that phone's last 5 frames were hits and its last alert was ≥ 5 s ago.
  Every phone's history resets when the search changes.
- Snapshot: the alert frame with a green box and "name score" on the best face.
- Frames are handled newest-first per phone: if the matcher is busy, an older waiting frame from the
  same phone is replaced, so a slow laptop never builds a backlog.
- The threshold starts at 0.50 and must be re-checked (YuNet crops differ a little from ML Kit's).
- Phones are untrusted input: a frame or heartbeat that is not valid JSON, lacks a whole-number
  sequence, lacks a valid location, or whose JPEG is over 1 MB or will not decode is dropped. Photo
  uploads: at most 5, each at most 10 MB, and must decode as an image.

### Storage (SQLite)

One file, `web/data/facefinder.db` (git-ignored, readable only by the user), using Python's built-in
`sqlite3`: no download, no database server.

- Accounts (replaces a separate accounts file).
- Searches with their phones, photos, face crops and face fingerprints.
- Alerts with snapshots and locations.
- Location log: one row per heartbeat per phone.
- Never stored: ordinary frames.
- Kept until the admin deletes them: deleting a search deletes its photos and alerts; clearing a
  phone's location log deletes its rows.

### Identifying the phone

Every frame carries the username, a device ID (random, kept in the browser for that link), the search
number, a frame sequence number, the time and the location; the alert repeats them. The IP address is not
used: through a tunnel every phone arrives from the same address.

### Around 100 phones

- Solace Standard allows 100 client connections by default and up to 1,000; the broker is created with
  1,000.
- The quick tunnel's 200-in-flight limit is likely too tight for 100 live phones: use `run.sh fixed`.
- One laptop cannot match video from 100 phones at once; how many it can is measured when matching is
  built. Sending a search only to the phones near the person keeps the work in reach. Phones outside a
  search send one heartbeat a minute.
- Data: about 80 KB/s per streaming phone (estimate: 2 frames/s × ~40 KB; measured in the first phone
  test), roughly 290 MB an hour per phone; 10 streaming phones need roughly 6–7 Mbps at the laptop.

## Goals

- Any phone with a modern browser can be a camera, from anywhere.
- Phone → Solace → server → Solace → phone and admin, as on the whiteboard, with heartbeats and acks.
- Searches go only to the phones the admin chooses; alerts only to the finder and the admin.
- Admin and phone roles enforced on the website and in the broker.
- Photos, alerts and locations kept on the laptop and browsable as history.

## Non-goals

- Changing or retiring the Android app.
- Several searches at the same time; boxes drawn live on the phone; per-face tracking.
- Place names for locations (would send coordinates to an outside service); a map view.
- Password reset, user self-sign-up.

## Anti-goals (a failure even if it works)

- Frames stored anywhere.
- One phone able to see another phone's frames, location, searches or alerts.
- The broker reachable from the internet except through the logged-in website.

## Constraints

- Camera and location need HTTPS (or localhost). iPhones cannot vibrate from a web page. Solace "last
  will" messages are at most 1,600 bytes.
- Laptop: Python 3.12, Node 24 (JS tests only), Docker Desktop, 4 CPUs, 13 GB RAM.
- Downloaded and ready: Solace PubSub+ Standard image, Python packages (FastAPI, uvicorn, paho-mqtt,
  ai-edge-litert, OpenCV headless, NumPy, python-multipart, itsdangerous, httpx, segno, pytest), mqtt.js
  5.18.1, YuNet `face_detection_yunet_2023mar.onnx`, cloudflared 2026.12.2. Still to fetch: two
  public-domain test portraits.
- Privacy: everyone in front of a selected phone is sent to the laptop through Cloudflare (TLS ends at
  Cloudflare's edge); the laptop keeps the person's photos, alert snapshots (which show bystanders) and
  every phone's location log until the admin deletes them. The README's consent note says all of this.

## Approaches considered

1. **Browser → website's HTTPS address → forwarded to Solace's WebSocket port** (picked). One address,
   one tunnel; costs a small forwarding route in the server.
2. Browser → Solace's own secure WebSocket port. A second tunnel and a certificate inside the broker,
   and it puts the broker itself on the internet.
3. Browser → website over plain HTTP uploads, website publishes to Solace. The phone would no longer
   talk to the broker, which is the point of the whiteboard.

Storage: SQLite (picked: built in, one file, enough for this scale) over PostgreSQL in Docker (only pays
off with several servers sharing data) and over files plus memory (lost on restart).

Link: quick tunnel now, named tunnel with own domain before the remote demo (picked); Tailscale Funnel
(free fixed link but beta and an unpublished bandwidth limit) and ngrok (free plan allows 1 GB a month)
were set aside.

Search delivery: one message per phone on its own topic (picked) over one broadcast topic, so phones
outside a search never learn of it.

## Decision log

- Website so iPhones work; Android app set aside (main chat).
- Phone → Solace → server for frames; server → phone only for acks, searches and alerts (main chat).
- RBAC: admin and normal phone user (main chat).
- Heartbeat and acknowledgement about every 1–2 minutes (main chat).
- Each alert identifies the phone (main chat).
- Alerts go only to the phone that saw the person, plus the admin (main chat).
- All downloads approved up front (main chat).
- Tunnel only, no same-Wi-Fi mode; phones told when a search starts and stops; frames carry the
  search number (side chat, relayed by another session).
- Photos and alerts kept on the laptop; a database (main chat).
- Phones see only the person's name (main chat).
- Every phone shares its location from Start, and locations are logged (main chat).
- The admin sends a search to all phones or to selected phones; both options kept (main chat).
- Quick tunnel now, own domain before the Delhi–Mumbai demo; both start modes kept (main chat).

## My calls (left open by the user)

- Defaults: frame every 500 ms, heartbeat every 60 s, lost after 2 missed, threshold 0.50, JPEG 640 px
  wide at quality 0.7 (admin can set 0.30–0.95), sent as base64 inside JSON.
- One search at a time; selection helper is "within N km of a phone"; locations shown as coordinates.
- Images stored inside the database (one file to back up or delete).
- Admin's live feed through Solace (`ff/admin/#`); images over HTTPS.
- The first admin is made from the command line. QR code drawn by the server (`segno`).
- Code in a new `web/` folder; Python package `facefinder_web`; plain HTML and JavaScript, no build step.

## Left to the builder

- YuNet's confidence threshold (start from OpenCV's default) and exact page styling.
- Retry and back-off details for the browser's MQTT reconnects.
