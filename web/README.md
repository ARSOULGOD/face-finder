# Face Finder on the web

Any phone's browser becomes a camera. It streams frames and its location over MQTT through a Solace
broker to a Python server on the laptop. The server finds the chosen person for the phones the admin
picked, and alerts the phone that saw them and the admin.

```
Phone --(heartbeat + frames)--> Solace broker --> Server (matching) --> SQLite
Phone <--(acks, search, alert)-- Solace broker <-- Server
```

Design: `../docs/superpowers/specs/2026-12-29-web-solace-design.md`. Why each choice was made:
`../decision.md`. The Android app (`../app/`) is not part of this folder.

## First-time setup

Needs Docker Desktop (open), Python 3.12 with `web/.venv`, `web/.tools/cloudflared`, and the FaceNet model
at `app/src/main/assets/facenet_512.tflite` (get it with `scripts/get-model.sh`). Where the broker is lives in
`broker/broker.env`; which face model to use lives in `web/model.env` (both explained below).

```bash
cd web
../broker/broker.sh                                            # creates broker.env, starts container ff-solace
.venv/bin/python -m facefinder_web.manage create-user NAME --role admin
.venv/bin/python -m facefinder_web.manage create-user PHONE1 --role phone
```

- Usernames: lowercase letters, digits, `_` and `-`, up to 32. Passwords: at least 6 characters.
- `create-user` only writes to the database. Broker accounts are synced when the server starts, so create
  users, then (re)start the server. Adding a user on the Users tab creates the broker login at once.
- The broker runs with 100 connections (about 97 phones). 1,000 connections need 5.51 GiB and Docker
  Desktop has 4.22 GiB. For more: raise Docker Desktop's memory to at least 6 GiB, remove the container
  (`docker rm -f ff-solace`), set `BROKER_MAX_CONNECTIONS=1000` in `broker/broker.env` and run
  `../broker/broker.sh` again.
- Test accounts for local checks are in `web/data/test-accounts.txt` (never in git).

## Running

| Command | Reach | Link |
|---|---|---|
| `./run.sh quick` | Cloudflare quick tunnel | new link every run; far-away phones need it resent, and must log in and allow camera and location again |
| `./run.sh fixed` | named tunnel on your own domain | never changes. **Not built yet** (needs your domain on Cloudflare, Task 12). Needed for around 100 phones: the quick tunnel allows 200 requests in flight |
| `./run.sh local` | this laptop only, `http://localhost:8001` | none |

`run.sh` starts the broker, the tunnel (quick) and the server, and prints the link to open on the phone
(also saved in `data/public_url.txt`). Only the website goes through the tunnel; broker ports are bound to
127.0.0.1. The laptop must stay online for the whole demo.

The admin opens the admin page on the laptop at `http://localhost:8001` (works in quick mode too), or
through the same public link as the phones.

## Pages

Every page has the same header: FaceFinder, the tabs for the role, the role (Admin or User), the
username and Log out. Pages are filled in by the server (`facefinder_web/pages.py`) from
`static/pages/layout.html` and one fragment per tab; colours, spacing and type are CSS variables at the top
of `static/style.css`.

| Role | Tab | What it shows |
|---|---|---|
| Admin | Search (`/admin/search`) | start a search: name, photos, all phones or chosen ones (with "within N km") |
| Admin | Alerts | the running search's alerts: snapshot, phone, device, time, score, location |
| Admin | Phones | online / lost / offline counts, the phone link and QR, every phone, its location log |
| Admin | History | every search, its photos and alerts; delete one |
| Admin | Users | add and remove accounts |
| Admin | Settings | frame and heartbeat interval, JPEG quality, match threshold |
| User | Camera (`/phone`) | the camera, the search name, connection state, the FOUND screen |
| User | Help (`/phone/help`) | how to take part |

## Roles and topics

Two roles, enforced twice: by website logins (each page and API checks the role; 5 wrong passwords for one
username within 5 minutes block it for 5 minutes) and by Solace ACL profiles using `$client-username`.

| Topic (QoS 0, never retained) | From -> to | Carries |
|---|---|---|
| `ff/frames/{user}` | phone -> server | device, search number, sequence, time, base64 JPEG, location |
| `ff/hb/{user}` | phone -> server | device, sequence, time, location |
| `ff/ack/{user}` | server -> phone | heartbeat sequence answered, settings, this phone's search or none |
| `ff/search/{user}` | server -> that phone | its current search (number, name) or none |
| `ff/alert/{user}` | server -> that phone | alert id, name, score, frame, time |
| `ff/status/{user}` | broker -> server | the phone's last will (`online: false`) |
| `ff/admin/alerts` | server -> admin | the alert plus search, phone, device, location, image link |
| `ff/admin/phones` | server -> admin | every phone's status and last location |

A phone may publish only its own `frames`, `hb`, `status` and subscribe only its own `ack`, `search`,
`alert`. The admin may only subscribe to `ff/admin/#`. Only the server publishes acks, searches and alerts.
The broker's `default` login is disabled. Phones see only the person's name, never the photos.

## Heartbeat, location and searches

- A phone sends a heartbeat (with location) right after connecting, then every heartbeat interval (60 s).
  The server answers at once with an ack carrying settings and the phone's search.
- Server side: **online** while the last heartbeat is at most 2 x interval + 5 s old, **lost** after that,
  **offline** after its last will, a logout, or if it has not connected since the server started.
- Phone side: no ack for 2 x interval + 5 s shows "server not answering". Without location the phone
  stops and shows "Turn on location to start". Every heartbeat's location is logged; frames' are not.
- One search at a time, with a number that is never reused. Phones get their own state on
  `ff/search/{user}`; every ack repeats it, so a late phone catches up within one heartbeat. Frames from
  phones outside the search, or with an old search number, are dropped.
- Matching (same rules as the app): YuNet finds up to 3 largest faces, 10% crop margin, 160x160, FaceNet-512,
  cosine similarity against each photo. Per phone, an alert needs 3 of the last 5 frames to match and
  5 s since that phone's last alert. Only each phone's newest waiting frame is matched.
- Settings changed on the admin page last until the server restarts (defaults return on restart).
- Defaults the admin can change live: frame interval 500 ms (100-10000), heartbeat 60000 ms
  (10000-300000), JPEG quality 0.7 (0.30-0.95), threshold 0.50 (0.30-0.90).

## Broker settings (`broker/broker.env`)

The server finds the broker through `broker/broker.env` (or the file in `FF_BROKER_FILE`), read when it
starts: `BROKER_HOST`, `BROKER_VPN`, the MQTT, WebSocket and management (SEMP) ports, `BROKER_TLS` and the
admin login. `../broker/broker.sh` creates the file on its first run from `broker/broker.example.env`.

- **Broker on this machine** (the default, `BROKER_HOST=127.0.0.1`): `run.sh` starts it for you.
- **Broker on another machine:** copy the `broker/` folder there and run `broker/broker.sh` on it with
  `BROKER_BIND=0.0.0.0` (so other machines can reach the ports). On the server machine, put a copy of that
  `broker.env` in `broker/` with `BROKER_HOST` set to the broker machine's address; `run.sh` then skips the
  local broker. Plain connections send passwords and frames unencrypted: only on a network you trust.
- **Encrypted / Solace Cloud:** set `BROKER_TLS=true` and that broker's ports, VPN name and management
  login. The server then uses `mqtts`, `wss` and `https`. (Not tried against Solace Cloud yet.)
- Restart the server after editing. Container settings (ports, bind address, connection limit, password)
  only change when the container is recreated: `docker rm -f ff-solace`, then `../broker/broker.sh`.

## Face model settings (`web/model.env`)

`web/model.env` (or the file in `FF_MODEL_FILE`) says which face model and face finder to use; paths are
relative to the file. Any TFLite face model taking `[1, height, width, 3]` float RGB and giving `[1, N]`
numbers works: its input size and N are read from the model. Set `FACE_NORMALIZE` to how the model was
trained (`per-image` for FaceNet, `127.5` for many MobileFaceNet/ArcFace models), `DETECTOR_SCORE` (0–1)
for how sure the face finder must be, and `MATCH_THRESHOLD` (0.30–0.90) for that model's default
threshold. Changing the model makes stored searches' fingerprints useless: start new searches after a
change. Restart the server after editing.

## Search photos

Any clear photo of the person works: close-ups and selfies, a face filling the whole picture, a small
face in a big or group photo (the largest face is used), and photos taken sideways or upside down. Faces
are found on a copy at most 640 px on the long side, then on bigger copies, a copy with a border and
turned copies if needed; the face is always cut from the full photo (kept up to 4096 px). The admin page
shrinks phone photos that are bigger than 4096 px or 8 MB before uploading, after turning them upright.
Formats: JPEG, PNG, WebP, BMP and TIFF (checked). iPhone HEIC photos are not checked: if one is refused,
upload it from Safari (which converts it) or export it as JPEG first.

## What is stored

In `web/data/` (git-ignored; the database file is readable only by you): `facefinder.db` (SQLite) with
accounts, searches, reference photos, face crops and fingerprints, alerts with snapshots and locations,
and the location log (one row per heartbeat per phone). `config.json` holds the website's generated secrets
(the broker's admin password is in `broker/broker.env`, also git-ignored);
`public_url.txt` and `cloudflared.log` come from `run.sh quick`. Ordinary frames are never stored.
Everything stays until the admin deletes it (deleting a search deletes its photos and alerts; a phone's
location log can be cleared).

## Data use and capacity

Measured so far, on this laptop:

- Phone to broker to server round trip (loopback heartbeat to ack): 14-17 ms. Over a tunnel and mobile
  data it is much longer; the live test will say how much.
- One 640 px frame at quality 0.7 is about 21 KB of JPEG, about 28 KB as base64 in JSON (measured on a
  laptop test frame; real camera scenes may differ). At 2 frames/s that is about 56 KB/s, about 200 MB per
  hour per streaming phone. Phones outside a search send only one small heartbeat a minute.
- Matched frames per second with two phones streaming, and the time from stepping into view to the
  banner: **to be measured in the live test.**

What that means for 100 phones: one laptop cannot match video from 100 phones at once, so send a search
only to the phones near the person (the admin page's "within N km of a phone" helper), and use
`run.sh fixed`. Phones outside the search cost almost nothing.

## Consent note

Everyone in front of a phone in a search is sent to the laptop through Cloudflare. The laptop keeps the
person's photos, alert snapshots (which show bystanders) and every phone's location log until the admin
deletes them. Only point cameras at people who have agreed.

## Live test results (to be filled in)

With a consenting classmate, two phones in the search (one iPhone, one Android) and one outside it, through
`./run.sh quick`:

- Best score, right person: _to be measured in the live test_
- Best score, other people: _to be measured in the live test_
- Matched frames/s with both phones streaming: _to be measured in the live test_
- Step into view to banner: _to be measured in the live test_
- Threshold: 0.50 until the scores show a clearer midpoint.

## Demo checklist

- Laptop charged and online; a phone hotspot ready as backup internet.
- Docker Desktop running; `../broker/broker.sh` says "Solace ready" (or the broker machine is up).
- `./run.sh quick` (or `fixed`) running; link opened on every phone.
- Phones logged in, camera and location allowed, status says "connected".
- Search started with the person's photos and sent to the right phones.
- A test alert before the audience arrives (show the person's photo to a phone in the search).

## Tests

Don't run the test suite while a live session is running: it uses the same broker.

```bash
cd web
.venv/bin/python -m pytest -q     # broker tests need ../broker/broker.sh first
node --test tests/*.test.mjs      # JS helpers (Node 24 rejects a bare directory)
```
