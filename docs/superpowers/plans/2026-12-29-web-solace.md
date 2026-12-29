# Face Finder on the web, through Solace — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Any phone's browser streams camera frames over MQTT through a Solace broker to a Python server
that finds the chosen person and alerts that phone and the admin, with admin/phone roles, heartbeats and
per-phone identification, reached from anywhere through a Cloudflare quick tunnel.

**Architecture:** A FastAPI website on the laptop serves the pages and forwards `/mqtt` WebSockets to a
Solace PubSub+ Standard container (ports bound to 127.0.0.1). A paho-mqtt client inside the same server
process feeds an `Engine` that keeps phone liveness, runs the ported FaceNet matcher (OpenCV YuNet finds
faces) on a worker thread, and publishes acks and alerts. Roles are enforced by website sessions and by
Solace ACL profiles using `$client-username`.

**Tech Stack:** Python 3.12, FastAPI + uvicorn, paho-mqtt 2, ai-edge-litert, opencv-python-headless,
NumPy, httpx, segno, pytest; plain HTML/JS with mqtt.js 5.18.1; Node 24 `node --test` for JS helpers; Docker
Desktop running `solace/solace-pubsub-standard`; cloudflared quick tunnel for phones.

**Spec:** `docs/superpowers/specs/2026-12-29-web-solace-design.md`

## Global Constraints

- All new code lives under `web/`; the Android app (`app/`) is not touched. Package `web/facefinder_web/`.
- Python: `web/.venv` (already created, packages installed). Run Python tests from `web/` with
  `.venv/bin/python -m pytest -q`; JS tests with `node --test tests/`. Pin installed versions in
  `web/requirements.txt` (Task 1), including `segno`.
- Git-ignore (root `.gitignore`): `web/.venv/`, `web/data/`, `web/.tools/`, `__pycache__/`, `.pytest_cache/`.
- No downloads beyond those already done, except Task 6's two public-domain test portraits.
  mqtt.js is served from `web/facefinder_web/static/vendor/mqtt.min.js`, never a CDN.
- Broker: container `ff-solace`, image `solace/solace-pubsub-standard:latest`, `--shm-size=1g`, ports
  `127.0.0.1:8080:8080` (SEMP), `127.0.0.1:1883:1883` (MQTT), `127.0.0.1:8000:8000` (MQTT WebSocket);
  message VPN `default`; SEMP base `http://127.0.0.1:8080/SEMP/v2/config`.
- Topics: `ff/frames/{user}`, `ff/hb/{user}`, `ff/ack/{user}`, `ff/alert/{user}`, `ff/status/{user}`,
  `ff/search`, `ff/admin/alerts`, `ff/admin/phones`. All QoS 0, never retained. Only the server publishes
  `ff/search`; every phone may subscribe to it.
- Payloads (JSON, camelCase): frame `{"device","search","seq","t","jpeg"(base64),"loc":{"lat","lon","acc"}|null}`;
  heartbeat `{"device","seq","t"}`; status (last will) `{"device","online":false}`;
  ack `{"seq"|null,"t","settings":{"frameMs","hbMs","jpegQuality"},"search":{"id","name"}|null}`;
  search `{"search":{"id","name"}|null,"t"}`; phone alert `{"id","name","score","frameSeq","t"}`;
  admin alert = phone alert + `{"user","device","loc","image":"/api/alerts/{id}/image"}`;
  admin phones `{"phones":[{"user","device","status","lastHb","lastFrameSeq","loc"}]}`.
- Defaults: frame every 500 ms (100–10000), heartbeat 60000 ms (10000–300000), JPEG quality 0.7
  (0.30–0.95), threshold 0.50 (0.30–0.90); online while last heartbeat ≤ 2×hb + 5000 ms old; 3 of last 5 frames, 5000 ms cooldown
  per phone; 3 largest faces; 10% crop margin; 160×160 RGB bilinear; references scaled to ≤ 1280 px long
  side; ≤ 5 photos, each ≤ 10 MB; frame JPEG ≤ 1,000,000 bytes; phone JPEG 640 px wide; newest 50 alerts
  kept; search numbers start at 1 and only grow.
- Reach: phones connect only through `run.sh tunnel` (Cloudflare quick tunnel to the website); `run.sh
  local` is for the laptop alone. No same-Wi-Fi mode and no self-signed certificates. Only the website
  goes through the tunnel.
- Login throttle (the site is public): 5 failed logins for one username within 5 minutes block that
  username for 5 minutes, answered with the same "Wrong username or password."
- Usernames match `^[a-z0-9_-]{1,32}$`; `ff-server` (the server's broker login) and `default` are reserved.
- Exact copy: "Wrong username or password." · "Username: lowercase letters, digits, _ and - only, up to 32." ·
  "Password: at least 6 characters." · "That username is taken." · "Role must be admin or phone." ·
  "You can't remove yourself." · "Type the person's name." · "Pick at most 5 photos." ·
  "Each photo must be under 10 MB." · "Couldn't open that photo. Try another one." ·
  "No face found in this photo. Try another one." · "None of these photos had a usable face. Try others." ·
  "Frame interval: 100–10000 ms." · "Heartbeat interval: 10000–300000 ms." · "Threshold: 0.30–0.90." ·
  "JPEG quality: 0.30–0.95." · "Waiting for the admin to start a search" · "Searching for {name}" ·
  "Passwords don't match." · phone status "connected · last ack {n} s ago · round trip {ms} ms",
  "server not answering", "disconnected, retrying" · banner "FOUND {name}" / "score {0.00}".
- Frames are never written to disk. `web/data/` holds only `config.json`, `users.json` and
  `public_url.txt`.
- Commits end with `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`.

## Review Focus

1. A slow matcher with several phones: frames must not queue up; only each phone's newest waiting frame is
   matched (test in Task 7).
2. A malformed or undecodable frame must not stop the worker; the next good frame is still matched (Task 7).
3. A phone user the admin removes must lose broker access, including an already open connection (Task 1).
4. The same phone open in two tabs must not knock itself off in a reconnect loop: each page load gets its
   own MQTT client ID (Task 5).
5. Changing the person must clear every phone's 3-of-5 history, and frames still carrying the old search
   number must be dropped, so nothing alerts for the previous person (Task 7).

---

### Task 1: Project skeleton, secrets and the broker with per-user permissions

**Files:**
- Modify: `.gitignore`
- Create: `web/requirements.txt`, `web/pytest.ini`, `web/broker.sh`, `web/facefinder_web/__init__.py`,
  `web/facefinder_web/config.py`, `web/facefinder_web/broker_admin.py`
- Test: `web/tests/conftest.py`, `web/tests/mqtt_helpers.py`, `web/tests/test_config.py`,
  `web/tests/test_broker_admin.py`

**Interfaces:**
- Produces:
  - `config.Config` (frozen dataclass): `data_dir: Path`, `session_secret: str`,
    `broker_admin_password: str`, `server_mqtt_password: str`, `semp_url: str`, `mqtt_host: str`,
    `mqtt_port: int`, `mqtt_ws_url: str` (`ws://127.0.0.1:8000`), `facenet_path: Path`
    (`<repo>/app/src/main/assets/facenet_512.tflite`), `yunet_path: Path`
    (`web/models/face_detection_yunet_2023mar.onnx`).
  - `config.load_or_create(data_dir: Path) -> Config`; `config.WEB_DIR`, `config.DEFAULT_DATA_DIR`.
  - `broker_admin.SERVER_USER = "ff-server"`.
  - `broker_admin.BrokerAdmin(semp_url: str, admin_password: str, vpn: str = "default")` with
    `ensure_setup(server_password: str) -> None`, `put_user(username: str, password: str, role: str) -> None`
    (role `"phone"`/`"admin"`), `delete_user(username: str) -> None` (missing user is not an error).
  - Test helpers: `mqtt_helpers.connect(user, password) -> paho Client` (raises on refused login),
    `subscribe(client, topic) -> bool` (True when granted), `collect(client, topic, seconds) -> list[bytes]`,
    `is_connected_after(client, seconds) -> bool`.

- [ ] **Step 1: Git-ignore, pin packages, pytest config**

Add the Global Constraints ignore lines. Write `web/requirements.txt` from
`.venv/bin/pip freeze` filtered to the top-level packages (fastapi, uvicorn, paho-mqtt, ai-edge-litert,
opencv-python-headless, numpy, python-multipart, itsdangerous, httpx, pytest) with `==` versions.
`web/pytest.ini`: `testpaths = tests`, marker `broker: needs ./broker.sh running`.

- [ ] **Step 2: Write the failing config tests**

```python
def test_creates_secrets_once(tmp_path):
    a = load_or_create(tmp_path); b = load_or_create(tmp_path)
    assert a == b
    assert len({a.session_secret, a.broker_admin_password, a.server_mqtt_password}) == 3
    assert all(len(s) >= 32 for s in (a.session_secret, a.broker_admin_password, a.server_mqtt_password))

def test_secrets_file_is_private(tmp_path):
    load_or_create(tmp_path)
    assert (tmp_path / "config.json").stat().st_mode & 0o777 == 0o600
```

- [ ] **Step 3: Run them — Expected: FAIL (ModuleNotFoundError: facefinder_web.config)**

Run: `cd web && .venv/bin/python -m pytest tests/test_config.py -q`

- [ ] **Step 4: Implement `config.py`** — secrets from `secrets.token_urlsafe(32)`, written once to
`data_dir/config.json` with mode 0600 (create the directory if missing).

- [ ] **Step 5: Run — Expected: 2 passed**

- [ ] **Step 6: Write `broker.sh`**

Reads `broker_admin_password` via `.venv/bin/python -c` from `load_or_create(DEFAULT_DATA_DIR)`; if
container `ff-solace` exists, `docker start` it, else `docker run -d` with the Global Constraints ports,
`--shm-size=1g`, `--env username_admin_globalaccesslevel=admin --env username_admin_password=…`. Then
polls `GET {semp}/msgVpns/default` with basic auth `admin` until HTTP 200 (max 180 s), prints
`Solace ready`. Never prints the password.

Run: `cd web && ./broker.sh && docker port ff-solace`
Expected: `Solace ready`; every port line starts with `127.0.0.1:`.

- [ ] **Step 7: Write the failing broker tests** (marker `broker`; `conftest.py` fixture `broker` builds
`BrokerAdmin` from the dev config and skips only if SEMP does not answer; each test creates users
`t-alice`, `t-bob`, `t-boss` with fresh random passwords and deletes them afterwards)

```python
def test_setup_twice_is_harmless(broker, config):
    broker.ensure_setup(config.server_mqtt_password); broker.ensure_setup(config.server_mqtt_password)

def test_unknown_login_refused(broker):
    with pytest.raises(Exception): connect("t-nobody", "whatever")

def test_phone_publishes_only_its_own_frames(broker, users, config):   # server sees t-alice's frame, not the forged t-bob one
    server = connect(SERVER_USER, config.server_mqtt_password); alice = connect("t-alice", users["t-alice"])
    got = start collecting "ff/frames/#" on server
    alice.publish("ff/frames/t-alice", b"mine"); alice.publish("ff/frames/t-bob", b"forged")
    assert collected topics == ["ff/frames/t-alice"]

def test_phone_hears_only_its_own_alerts(broker, users):
    alice = connect("t-alice", users["t-alice"])
    assert subscribe(alice, "ff/alert/t-alice") and not subscribe(alice, "ff/alert/t-bob")
    assert not subscribe(alice, "ff/frames/#")

def test_only_server_announces_searches(broker, users, config):
    server = connect(SERVER_USER, config.server_mqtt_password); alice = connect("t-alice", users["t-alice"])
    assert subscribe(alice, "ff/search")
    start collecting "ff/search" on both; alice.publish("ff/search", b"forged"); server.publish("ff/search", b"real")
    assert alice's collected == [b"real"] and server's collected == [b"real"]

def test_admin_reads_only_admin_topics(broker, users):
    boss = connect("t-boss", users["t-boss"])
    assert subscribe(boss, "ff/admin/#") and not subscribe(boss, "ff/frames/#")

def test_removed_user_loses_access(broker, users):            # Review Focus 3
    alice = connect("t-alice", users["t-alice"]); broker.delete_user("t-alice")
    assert not is_connected_after(alice, 5)
    with pytest.raises(Exception): connect("t-alice", users["t-alice"])
```

- [ ] **Step 8: Run — Expected: FAIL (ImportError: broker_admin)**

Run: `cd web && .venv/bin/python -m pytest tests/test_broker_admin.py -q`

- [ ] **Step 9: Implement `BrokerAdmin`** with httpx and basic auth `admin`:
- `ensure_setup`: `PATCH /msgVpns/default` `{"authenticationBasicType": "internal"}`; `PATCH
  /msgVpns/default/clientUsernames/default` `{"enabled": false}`; ACL profiles (create if missing):
  `ff-phone` (connect allow, publish and subscribe disallow; publish exceptions, syntax `mqtt`:
  `ff/frames/$client-username`, `ff/hb/$client-username`, `ff/status/$client-username`; subscribe
  exceptions: `ff/ack/$client-username`, `ff/alert/$client-username`, `ff/search`), `ff-admin` (publish disallow,
  subscribe disallow except `ff/admin/#`), `ff-server` (all allow); then `put_user(SERVER_USER, …)` with
  profile `ff-server`.
- Create-if-missing = `POST`, treating a SEMP error whose `meta.error.status` is `ALREADY_EXISTS` as
  success; any other non-2xx raises with the SEMP error text. Endpoints:
  `/msgVpns/{vpn}/aclProfiles`, `…/aclProfiles/{p}/publishTopicExceptions`
  (`publishTopicException`, `publishTopicExceptionSyntax`), `…/subscribeTopicExceptions`
  (`subscribeTopicException`, `subscribeTopicExceptionSyntax`).
- `put_user`: `PUT /msgVpns/{vpn}/clientUsernames/{u}` `{"clientUsername", "password", "aclProfileName":
  "ff-phone"|"ff-admin"|"ff-server", "clientProfileName": "default", "enabled": true}`.
- `delete_user`: disable it first (`PATCH enabled false`), then `DELETE`; a 404 / `NOT_FOUND` is fine.
  If Step 10 shows an open connection survives, also disconnect it through the SEMP action API
  (`/SEMP/v2/action/msgVpns/{vpn}/clients/{clientName}/disconnect`) for every client of that username.

- [ ] **Step 10: Run all tests — Expected: 9 passed, 0 skipped**

Run: `cd web && .venv/bin/python -m pytest -q`

- [ ] **Step 11: Commit** — `git add .gitignore web/ && git commit -m "Web: broker setup with per-user permissions"`
(the commit must not contain `web/.venv`, `web/data` or `web/.tools`; check with `git show --stat HEAD`).
Also commit `web/models/face_detection_yunet_2023mar.onnx` and `web/facefinder_web/static/vendor/mqtt.min.js`
(both MIT-licensed) in this commit.

### Task 2: Messages, settings and phone liveness

**Files:**
- Create: `web/facefinder_web/messages.py`, `web/facefinder_web/settings.py`, `web/facefinder_web/phones.py`
- Test: `web/tests/test_messages.py`, `web/tests/test_settings.py`, `web/tests/test_phones.py`

**Interfaces:**
- Produces:
  - `messages`: `topic(kind: str, user: str) -> str`; `user_of(topic: str) -> tuple[str, str] | None`;
    `ADMIN_ALERTS`, `ADMIN_PHONES`; `MAX_JPEG = 1_000_000`;
    `Location(lat: float, lon: float, acc: float | None)`;
    `Frame(device: str, search: int, seq: int, t: int, jpeg: bytes, loc: Location | None)`;
    `Search(id: int, name: str)`;
    `Heartbeat(device: str, seq: int, t: int)`; `parse_frame(payload: bytes) -> Frame | None`;
    `parse_heartbeat(payload: bytes) -> Heartbeat | None`; `parse_status(payload: bytes) -> bool | None`;
    `make_ack(hb_seq: int | None, now_ms: int, settings: Settings, search: Search | None) -> bytes`;
    `make_search(search: Search | None, now_ms: int) -> bytes`; `SEARCH = "ff/search"`;
    `location_json(loc: Location | None) -> dict | None`.
  - `settings`: `Settings(frame_ms: int = 500, hb_ms: int = 60000, jpeg_quality: float = 0.7,
    threshold: float = 0.5)` frozen;
    `parse_settings(data: dict, current: Settings) -> Settings` (keys `frameMs`, `hbMs`, `jpegQuality`, `threshold`, each
    optional; raises `ValueError` with the exact copy); `settings_json(s) -> dict`.
  - `phones`: `phone_status(now_ms: int, last_hb_ms: int | None, hb_ms: int, offline: bool) -> str`
    (`"online"`/`"lost"`/`"offline"`); `PhoneRegistry` with `heartbeat(user, device, now_ms)`,
    `frame(user, device, seq, loc)`, `offline(user)`, `snapshot(now_ms, hb_ms) -> list[dict]` (sorted by
    user; keys `user, device, status, lastHb, lastFrameSeq, loc`), `online_users(now_ms, hb_ms) -> list[str]`.

- [ ] **Step 1: Write the failing tests**

```python
def test_topics():
    assert topic("frames", "alice") == "ff/frames/alice"
    assert user_of("ff/hb/bob") == ("hb", "bob")
    assert user_of("ff/admin/alerts") is None and user_of("ff/frames/a/b") is None

def test_parse_frame_valid():
    p = json.dumps({"device": "d1", "search": 2, "seq": 7, "t": 1000, "jpeg": base64.b64encode(b"\xff\xd8x").decode(),
                    "loc": {"lat": 12.9, "lon": 77.6, "acc": 15}}).encode()
    assert parse_frame(p) == Frame("d1", 2, 7, 1000, b"\xff\xd8x", Location(12.9, 77.6, 15.0))

@pytest.mark.parametrize("change", [  # each makes a valid frame invalid
    {"seq": "7"}, {"seq": True}, {"seq": -1}, {"device": ""}, {"device": "x" * 65},
    {"jpeg": "not base64!"}, {"jpeg": base64.b64encode(b"x" * 1_000_001).decode()},
    {"loc": {"lat": 91, "lon": 0}}, {"t": None}, {"search": None}, {"search": "2"}])
def test_parse_frame_rejects(change): ...  # -> None
def test_parse_frame_rejects_non_json(): assert parse_frame(b"\x00garbage") is None
def test_heartbeat_and_status(): parse_heartbeat valid -> Heartbeat("d1", 3, 5); parse_status(b'{"device":"d1","online":false}') is False
def test_make_ack():
    assert json.loads(make_ack(3, 5000, Settings(), Search(2, "Shivi"))) == {"seq": 3, "t": 5000,
        "settings": {"frameMs": 500, "hbMs": 60000, "jpegQuality": 0.7}, "search": {"id": 2, "name": "Shivi"}}
def test_make_search_stopped(): assert json.loads(make_search(None, 9)) == {"search": None, "t": 9}

def test_settings_partial_update(): parse_settings({"frameMs": 1000}, Settings()) == Settings(frame_ms=1000)
@pytest.mark.parametrize("data,msg", [({"frameMs": 99}, "Frame interval: 100–10000 ms."),
    ({"hbMs": 300001}, "Heartbeat interval: 10000–300000 ms."), ({"threshold": 0.95}, "Threshold: 0.30–0.90."),
    ({"jpegQuality": 0.2}, "JPEG quality: 0.30–0.95."),
    ({"frameMs": "fast"}, "Frame interval: 100–10000 ms.")])
def test_settings_out_of_range(data, msg): ...  # pytest.raises(ValueError, match=re.escape(msg))

def test_status_window():
    assert phone_status(125_000, 0, 60_000, False) == "online"
    assert phone_status(125_001, 0, 60_000, False) == "lost"
    assert phone_status(1, 0, 60_000, True) == "offline"
    assert phone_status(1, None, 60_000, False) == "lost"
def test_heartbeat_after_offline_is_online(): reg.heartbeat(...); reg.offline("alice"); reg.heartbeat(...) -> status "online"
def test_snapshot_fields_and_order(): two users, frame() sets lastFrameSeq and loc; sorted by user
```

- [ ] **Step 2: Run — Expected: FAIL (ImportError)**

Run: `cd web && .venv/bin/python -m pytest tests/test_messages.py tests/test_settings.py tests/test_phones.py -q`

- [ ] **Step 3: Implement the three modules.** `parse_*` return None on any problem and never raise;
`base64.b64decode(..., validate=True)`; booleans are not integers.

- [ ] **Step 4: Run — Expected: all pass; then the whole suite passes**

- [ ] **Step 5: Commit** — `git commit -m "Web: messages, settings and phone liveness"`

### Task 3: Engine heartbeats and the server's MQTT connection

**Files:**
- Create: `web/facefinder_web/engine.py`, `web/facefinder_web/bus.py`
- Test: `web/tests/test_engine_heartbeat.py`, `web/tests/test_bus.py`

**Interfaces:**
- Consumes: Task 2 modules; `broker_admin.SERVER_USER`.
- Produces:
  - `engine.now_ms() -> int`.
  - `engine.Engine(matcher, publish: Callable[[str, bytes], None], clock: Callable[[], int] = now_ms,
    max_alerts: int = 50)` with, in this task: `on_message(topic: str, payload: bytes) -> None`,
    `tick() -> None`, `settings` (property), `set_settings(s: Settings) -> None`, `phones() -> list[dict]`,
    `search` (property, `Search | None`; always None until Task 7). Every ack carries the current search.
    `matcher` is stored for Task 7 (may be None in tests here). Frames already update the registry and the
    per-user waiting slot (`self._pending[user] = frame`, newest replaces older).
  - `bus.Bus(host: str, port: int, username: str, password: str, on_message: Callable[[str, bytes], None])`
    with `start()`, `publish(topic: str, payload: bytes)`, `stop()`. Subscribes `ff/frames/+`, `ff/hb/+`,
    `ff/status/+` on every (re)connect; client id `ff-server`; reconnects by itself.

- [ ] **Step 1: Write the failing engine tests** (a `sent` list as `publish`, a settable fake clock)

```python
def test_heartbeat_gets_ack_and_admin_update(engine, sent):
    engine.on_message("ff/hb/alice", hb(seq=4))
    assert ("ff/ack/alice", {"seq": 4, "t": NOW, "settings": {"frameMs": 500, "hbMs": 60000, "jpegQuality": 0.7},
                             "search": None}) in decoded(sent)
    assert last_phones(sent)[0]["status"] == "online"
def test_last_will_marks_offline(engine, sent): hb then status online:false -> phones()[0]["status"] == "offline"
def test_tick_reports_lost_once(engine, sent, clock):
    engine.on_message("ff/hb/alice", hb()); sent.clear(); clock.advance(125_001)
    engine.tick(); engine.tick()
    assert [t for t, _ in sent] == ["ff/admin/phones"]
def test_settings_change_pushes_ack_to_online_phones_only(...):   # alice online, bob lost
    engine.set_settings(Settings(frame_ms=1000))
    acks = [(t, p) for t, p in decoded(sent) if t.startswith("ff/ack/")]
    assert acks == [("ff/ack/alice", {"seq": None, "t": NOW2,
                     "settings": {"frameMs": 1000, "hbMs": 60000, "jpegQuality": 0.7}, "search": None})]
def test_bad_messages_ignored(engine, sent):
    for t, p in [("ff/hb/alice", b"junk"), ("ff/other/alice", b"{}"), ("ff/frames/alice", b"{}")]:
        engine.on_message(t, p)
    assert sent == []
```

- [ ] **Step 2: Run — Expected: FAIL (ImportError: engine)**

- [ ] **Step 3: Implement the heartbeat side of `Engine`.** Thread-safe (one `threading.Lock`): it is
called from the paho thread, the HTTP threads and later the worker. `tick()` also logs, at INFO, one line
per online phone: `"{user}: {n/elapsed:.1f} frames/s, {avg KB:.0f} KB/frame"` (frames counted since the
previous tick; the KB figure is the data-use measurement).

- [ ] **Step 4: Run — Expected: pass**

- [ ] **Step 5: Write the failing bus test** (marker `broker`): `ensure_setup`, `put_user("t-alice", pw,
"phone")`; `Bus(…, SERVER_USER, config.server_mqtt_password, engine.on_message)` with
`Engine(None, bus.publish)`; `t-alice` subscribes `ff/ack/t-alice` and publishes a heartbeat seq 9.
Expected: an ack with `"seq": 9` arrives within 3 s.

- [ ] **Step 6: Run — Expected: FAIL (ImportError: bus)**

- [ ] **Step 7: Implement `Bus`** with `paho.mqtt.client.Client(CallbackAPIVersion.VERSION2,
client_id="ff-server")`, `connect_async` + `loop_start`, `reconnect_delay_set(1, 10)`; `on_message` is
passed topic and payload bytes; publishing while disconnected drops the message.

- [ ] **Step 8: Run the whole suite — Expected: all pass, 0 skipped**

- [ ] **Step 9: Commit** — `git commit -m "Web: engine heartbeats and the server's broker connection"`

### Task 4: Accounts, login and roles

**Files:**
- Create: `web/facefinder_web/users.py`, `web/facefinder_web/app.py`, `web/facefinder_web/manage.py`,
  `web/facefinder_web/static/login.html`, `web/facefinder_web/static/style.css`, placeholder
  `static/phone.html` and `static/admin.html` (each just a title; filled in Tasks 5 and 8)
- Test: `web/tests/test_users.py`, `web/tests/test_app_auth.py`, `web/tests/test_manage.py`

**Interfaces:**
- Consumes: `Config`, `Engine`, `BrokerAdmin` (only its `put_user`/`delete_user`, so tests pass a
  `RecordingBroker` fake from `conftest.py` that records calls).
- Produces:
  - `users.User(username, role, password_hash, broker_password)` frozen;
    `users.UserStore(path: Path)` with `add(username, password, role) -> User` (raises `ValueError` with
    the exact copy), `remove(username) -> bool`, `get(username) -> User | None`,
    `check(username, password) -> User | None`, `all() -> list[User]`.
  - `users.LoginThrottle(max_failures: int = 5, window_ms: int = 300_000, clock=now_ms)` with
    `blocked(username) -> bool`, `failed(username)`, `succeeded(username)`; `POST /login` checks it first
    and answers a blocked username exactly like a wrong password.
  - `app.create_app(config: Config, users: UserStore, engine: Engine, broker) -> FastAPI`. Session via
    Starlette `SessionMiddleware(secret_key=config.session_secret, https_only=True, same_site="strict")`,
    session key `"user"`. Helpers `current_user(request) -> User | None`; guards `require(role)`:
    logged out → 401 for `/api/*`, 303 to `/login` for pages; wrong role → 403.
  - Routes: `GET /` → 303 to `/admin`, `/phone` or `/login`; `GET /login`; `POST /login` (form fields
    `username`, `password`) → 303 `/` or 303 `/login?error=1` (page shows "Wrong username or password.");
    `POST /logout` → 303 `/login`; `GET /phone` (phone); `GET /admin` (admin);
    `GET /api/me` → `{"username", "role", "brokerPassword"}`; `/static/*`.
  - `manage.main(argv: list[str], getpass=getpass.getpass) -> int`:
    `create-user NAME --role admin|phone`, asks the password twice; returns 1 and prints
    "Passwords don't match." on mismatch, or the `ValueError` text; data dir `DEFAULT_DATA_DIR`
    unless `--data DIR`.

- [ ] **Step 1: Write the failing tests**

```python
def test_add_and_check(store): u = store.add("alice", "secret2", "phone"); assert store.check("alice", "secret2") == u
def test_wrong_password(store): ... check(...,"nope") is None
def test_password_not_stored_plainly(store, path): store.add(...); assert "secret2" not in path.read_text()
def test_broker_passwords_random(store): a, b = two users -> len >= 32 and a != b
@pytest.mark.parametrize("name", ["Alice", "a/b", "", "x" * 33, "a b"])
def test_bad_usernames(store, name): raises "Username: lowercase letters, digits, _ and - only, up to 32."
@pytest.mark.parametrize("name", ["ff-server", "default"]) -> "That username is taken."
def test_duplicate -> "That username is taken."; def test_short_password -> "Password: at least 6 characters."
def test_bad_role -> "Role must be admin or phone."
def test_persists_privately(path): reopen -> get works; mode 0o600
def test_remove(store): True then False
def test_throttle_blocks_after_five(clock): 5 x failed("boss") -> blocked("boss") and not blocked("alice")
def test_throttle_releases_after_window(clock): ...advance 300_001 -> not blocked
def test_throttle_success_clears(clock): 4 failed, succeeded, 4 failed -> not blocked
def test_login_blocked_looks_like_wrong_password(client): 5 wrong posts, then the right password -> 303 "/login?error=1"

# app (TestClient(app, base_url="https://testserver"), users boss/admin, alice/phone)
def test_root_logged_out_goes_to_login(client): r = client.get("/", follow_redirects=False); r.status_code == 303 and r.headers["location"] == "/login"
def test_wrong_login(client): post /login -> 303 "/login?error=1"
def test_admin_lands_on_admin(client): login boss -> GET / -> 303 "/admin"
def test_roles_enforced(client): alice GET /admin -> 403; boss GET /phone -> 403; logged out GET /api/me -> 401
def test_me_gives_only_own_broker_password(client, store):
    login alice; assert client.get("/api/me").json() == {"username": "alice", "role": "phone",
                                                         "brokerPassword": store.get("alice").broker_password}
def test_logout(client): ... then /api/me -> 401
def test_session_cookie_flags(client): set-cookie of the login response contains "secure", "httponly", "samesite=strict"

def test_manage_creates_admin(tmp_path): main(["create-user", "boss", "--role", "admin", "--data", str(tmp_path)],
                                             getpass=lambda _: "secret1") == 0; store has boss as admin
def test_manage_mismatch(tmp_path, capsys): getpass alternating -> returns 1, prints "Passwords don't match."
```

- [ ] **Step 2: Run — Expected: FAIL (ImportError)**

- [ ] **Step 3: Implement.** Passwords: `hashlib.scrypt(n=2**14, r=8, p=1)` with a 16-byte salt, stored
`scrypt$<salt b64>$<hash b64>`, compared with `hmac.compare_digest`. Broker password
`secrets.token_urlsafe(32)`. Write `users.json` atomically (temp file + `os.replace`), mode 0600. The
login page is a plain form posting to `/login`.

- [ ] **Step 4: Run the whole suite — Expected: all pass**

- [ ] **Step 5: Commit** — `git commit -m "Web: accounts, login and roles"`

### Task 5: A phone connects through the website (checkpoint with the user)

**Files:**
- Create: `web/facefinder_web/__main__.py`, `web/facefinder_web/static/logic.js`,
  `web/facefinder_web/static/phone.js`, `web/run.sh`
- Modify: `web/facefinder_web/app.py` (WebSocket `/mqtt`), `web/facefinder_web/broker_admin.py`
  (`sync_broker`), `web/facefinder_web/static/phone.html`, `style.css`
- Test: `web/tests/test_proxy.py`, `web/tests/test_sync.py`, `web/tests/logic.test.mjs`

**Interfaces:**
- Consumes: everything above.
- Produces:
  - `broker_admin.sync_broker(broker, users: UserStore, server_password: str) -> None`:
    `ensure_setup(server_password)` then `put_user(u.username, u.broker_password, u.role)` for every user.
  - WebSocket `/mqtt`: requires a session (else close code 4401 before accepting); accepts subprotocol
    `mqtt`; opens `websockets.connect(config.mqtt_ws_url, subprotocols=["mqtt"])` and copies binary
    messages both ways until either side closes.
  - `python -m facefinder_web [--host H] [--port P] [--cert F --key F] [--data DIR]`: load config and
    users, `sync_broker`, `FaceMatcher` (from Task 6 on; until then None), `Engine`, `Bus`, a thread calling
    `engine.tick()` every 5 s, then `uvicorn.run(create_app(...))`.
  - `logic.js` (ES module): `statusLine(nowMs, lastAckMs, rttMs, hbMs, connected) -> string`,
    `clientId(user, device, rand = () => Math.random().toString(36).slice(2, 6)) -> string`
    (`"{user}-{first 8 of device}-{rand()}"`), `deviceId(storage) -> string` (creates and keeps
    `ff-device` in `storage` with `crypto.randomUUID()`).
  - `logic.js` also: `searchLine(search) -> string` (`"Waiting for the admin to start a search"` for null,
    `"Searching for Shivi"`).
  - `python -m facefinder_web` also takes `--public-url URL` (shown on the admin page in Task 8).
  - `run.sh tunnel|local`.

- [ ] **Step 1: Write the failing tests**

```python
def test_sync_broker_order(tmp_path): RecordingBroker calls == [("ensure_setup", pw), ("put_user", "alice", alice_bp, "phone"), ...]

@pytest.mark.broker
def test_proxy_refuses_logged_out(client):
    with pytest.raises(WebSocketDisconnect) as e: client.websocket_connect("/mqtt", subprotocols=["mqtt"]).__enter__()
    assert e.value.code == 4401
@pytest.mark.broker
def test_proxy_reaches_broker(client, real_broker_user):        # alice exists in the broker with her broker password
    login alice; with client.websocket_connect("/mqtt", subprotocols=["mqtt"]) as ws:
        ws.send_bytes(mqtt_connect_packet("t-alice-1", "t-alice", broker_pw)); assert ws.receive_bytes() == b"\x20\x02\x00\x00"
@pytest.mark.broker
def test_proxy_wrong_broker_password(client, real_broker_user): CONNACK last byte != 0
```

```js
test("fresh ack", () => assert.equal(statusLine(20_000, 8_000, 80, 60_000, true), "connected · last ack 12 s ago · round trip 80 ms"));
test("stale ack", () => assert.equal(statusLine(125_001, 0, 80, 60_000, true), "server not answering"));
test("disconnected", () => assert.equal(statusLine(1, 0, 80, 60_000, false), "disconnected, retrying"));
test("client ids differ per page load", () => {                       // Review Focus 4
  assert.equal(clientId("alice", "0123456789abcdef", () => "ab12"), "alice-01234567-ab12");
  assert.notEqual(clientId("alice", "0123456789abcdef"), clientId("alice", "0123456789abcdef")); });
test("search line", () => { assert.equal(searchLine(null), "Waiting for the admin to start a search");
  assert.equal(searchLine({id: 2, name: "Shivi"}), "Searching for Shivi"); });
test("device id is kept", () => { const s = new Map(); const st = {getItem: k => s.get(k) ?? null, setItem: (k, v) => s.set(k, v)};
  assert.equal(deviceId(st), deviceId(st)); });
```

`mqtt_connect_packet(client_id, user, password) -> bytes` (MQTT 3.1.1 CONNECT, clean session, keep-alive
30) lives in `tests/mqtt_helpers.py`.

- [ ] **Step 2: Run — Expected: FAIL** (`node --test tests/` fails to import `logic.js`; pytest ImportError)

- [ ] **Step 3: Implement `sync_broker`, the proxy, `logic.js`, `__main__.py`.**

- [ ] **Step 4: Implement the phone page (first version).** After `GET /api/me`: connect with mqtt.js to
`wss://{location.host}/mqtt` (`ws://` on http), `username`, `password: brokerPassword`,
`clientId(...)`, `clean: true`, `keepalive: 30`, `reconnectPeriod: 2000`, `protocolVersion: 4`, will
`{topic: "ff/status/{user}", payload: '{"device":…,"online":false}', qos: 0, retain: false}`. Subscribe
`ff/ack/{user}` and `ff/search`; the current search comes from `ff/search` and from every ack, and the page
shows `searchLine(search)`. A Start button gets the back camera (`facingMode: {ideal: "environment"}`, video element
`playsinline muted autoplay`). Heartbeat right after connecting and every `hbMs`; remember send times by
seq to compute round trip. Only while a search is on, every `frameMs`, unless the previous frame is still
being sent: draw the video to a 640-px-wide canvas, `toBlob("image/jpeg", jpegQuality)`, publish the frame
JSON with the current search id (`loc: null` for now). Acks update `frameMs`/`hbMs`/`jpegQuality`. Status line from `statusLine` refreshed every second. Log out publishes
`{"device":…,"online":false}` to `ff/status/{user}`, ends the MQTT connection, then posts `/logout`.

- [ ] **Step 5: Run the whole suite and the JS tests — Expected: all pass, 0 skipped**

- [ ] **Step 6: Write `run.sh`.** Both modes run `./broker.sh` first and bind the server to
`127.0.0.1:8001` only. `tunnel`: start `.tools/cloudflared tunnel --url http://127.0.0.1:8001` with its
output in `data/cloudflared.log`, wait up to 60 s for a `https://…trycloudflare.com` link in it, write the
link to `data/public_url.txt`, start the server with `--public-url` set to it, and print the link.
`local`: server only, print `http://localhost:8001`. Ctrl-C stops everything it started except the broker.

- [ ] **Step 7: Checkpoint with the user — real phones.** Create a phone user
(`.venv/bin/python -m facefinder_web.manage create-user phone1 --role phone`, the user types the
password), `./run.sh tunnel`, and ask the user to open the printed link on an iPhone and an Android phone
(one on mobile data), log in and tap Start. To exercise frames before Task 7 exists, publish a test
search from the laptop as the server user (`ff/search` with `{"search": {"id": 1, "name": "Test"}}`).
Expected: each phone shows "Waiting for the admin to start a search", then "Searching for Test" and
"connected · last ack … · round trip … ms"; the server log shows `phone1: ~2.0 frames/s, … KB/frame`.
Record in the ledger the round-trip times and KB per frame for each phone; README gets them in Task 10.

- [ ] **Step 8: Commit** — `git commit -m "Web: phones stream frames through the website to Solace"`

### Task 6: Face math and the matcher

**Files:**
- Create: `web/facefinder_web/facemath.py`, `web/facefinder_web/matcher.py`, `web/tests/data/face_a.jpg`,
  `web/tests/data/face_b.jpg`, `web/tests/data/SOURCES.md`
- Test: `web/tests/test_facemath.py`, `web/tests/test_matcher.py`

**Interfaces:**
- Produces:
  - `facemath.Box(left, top, right, bottom)` (NamedTuple, floats; `width`, `height`, `area`);
    `cosine_similarity(a, b) -> float`; `standardize(pixels: np.ndarray) -> np.ndarray` (float32);
    `expand_and_clamp(box, margin, max_w, max_h) -> Box`; `scaled_size(w, h, max_side) -> tuple[int, int]`;
    `best_similarity(embedding, refs) -> float`; `photo_summary(picked: int, face_counts: list[int]) -> str | None`
    — all ported from the Android app's `FaceMath.kt` / `MultiPhoto.kt`, same results.
  - `matcher.FaceHit(box: Box, similarity: float)`; `matcher.decode_jpeg(data: bytes) -> np.ndarray | None`
    (BGR); `matcher.annotate(image_bgr, hit: FaceHit, name: str) -> bytes` (JPEG; green `(113, 204, 46)`
    BGR box and `"{name} {sim:.2f}"` label on a half-black background, sizes scaled with image width/120
    like the app); `matcher.FaceMatcher(facenet_path: Path, yunet_path: Path)` with
    `embed(face_rgb: np.ndarray) -> np.ndarray` (512 float32), `reference(image_bgr) -> tuple[np.ndarray, int] | None`
    (embedding of the largest face, face count; image first scaled to ≤ 1280 px), `search(image_bgr,
    refs: list[np.ndarray]) -> list[FaceHit]` (up to 3 largest faces, largest first). One lock around the
    interpreter and detector.

- [ ] **Step 1: Get two test portraits.** Two public-domain (US government work) official portraits of
two different adults from Wikimedia Commons, each with one face, saved at ≤ 800 px as
`tests/data/face_a.jpg` and `face_b.jpg`; `SOURCES.md` lists each file's Commons URL and licence.

- [ ] **Step 2: Write the failing tests** — face math: copy every case from
`app/src/test/java/com/example/facefinder/FaceMathTest.kt` (cosine identical/orthogonal/opposite/zero;
standardize two levels → [-1, 1, -1, 1] and constant → zeros; expand inside → Box(0,0,120,120); expand at
edge → Box(140,140,200,200); scaled sizes 4000×3000→1280×960, 3000×4000→960×1280, 800×600 unchanged) and
from `MultiPhotoTest.kt` (bestSimilarity max and single; photoSummary's four cases with their exact
strings). Matcher (skip with a reason if `facenet_512.tflite` is missing):

```python
def test_embed_shape(m): e = m.embed(np.random.randint(0, 255, (160, 160, 3), np.uint8)); assert e.shape == (512,) and np.isfinite(e).all()
def test_blank_has_no_face(m): img = np.zeros((480, 640, 3), np.uint8); assert m.reference(img) is None and m.search(img, [ref]) == []
def test_reference_counts_one_face(m): assert m.reference(face_a)[1] == 1
def test_same_person_scores_high(m):
    ref, _ = m.reference(face_a); small = cv2.resize(face_a, None, fx=0.7, fy=0.7)
    assert m.search(small, [ref])[0].similarity >= 0.9
def test_different_people_score_low(m): ref_b = m.reference(face_b)[0]; assert m.search(face_a, [ref_b])[0].similarity < 0.5
def test_decode_garbage(): assert decode_jpeg(b"not a jpeg") is None
def test_annotate_is_jpeg(m): hit = m.search(face_a, [ref])[0]; assert annotate(face_a, hit, "A").startswith(b"\xff\xd8")
```

- [ ] **Step 3: Run — Expected: FAIL (ImportError)**

- [ ] **Step 4: Implement.** Crop = `expand_and_clamp(face, 0.1, w, h)`, skip crops under 1 px; BGR →
RGB; `cv2.resize(..., (160, 160), interpolation=cv2.INTER_LINEAR)`; `standardize`; interpreter from
`ai_edge_litert.interpreter.Interpreter(model_path=…, num_threads=4)` (check input `[1,160,160,3]` and
output `[1,512]`, raise "Wrong model file" otherwise). YuNet: `cv2.FaceDetectorYN.create(path, "", (w, h))`
with OpenCV's sample default score threshold, `setInputSize` per image; boxes from columns 0–3 (x, y, w, h).

- [ ] **Step 5: Run the whole suite — Expected: all pass, 0 skipped**

- [ ] **Step 6: Commit** — `git commit -m "Web: FaceNet matcher ported from the app"`

### Task 7: Matching in the engine: frames become alerts

**Files:**
- Create: `web/facefinder_web/tracker.py`
- Modify: `web/facefinder_web/engine.py`, `web/facefinder_web/__main__.py` (real matcher, start the worker)
- Test: `web/tests/test_tracker.py`, `web/tests/test_engine_matching.py`

**Interfaces:**
- Consumes: `FaceMatcher`, `FaceHit`, `decode_jpeg`, `annotate`, `photo_summary`, `Settings`.
- Produces:
  - `tracker.PhoneTracker(window: int = 5, needed: int = 3, cooldown_ms: int = 5000)` with
    `update(user: str, hit: bool, now_ms: int) -> bool` and `reset() -> None`. Fires only on a hit frame
    (so every alert has a matching face for its snapshot), when ≥ `needed` of that user's last `window`
    frames were hits and that user's last alert is ≥ `cooldown_ms` old.
  - `engine.Target(name: str, refs: list[np.ndarray], faces: list[bytes])` (faces = JPEG crops for the
    admin page); `engine.Alert(id: int, user, device, name, score: float, frame_seq: int, t: int,
    loc: Location | None, image: bytes)`.
  - `Engine` adds: `set_target(name: str, photos: list[bytes]) -> str | None` (returns the note; raises
    `ValueError` with the exact copy; starts search `Search(previous id + 1, name)` and publishes it on
    `ff/search`), `clear_target()` (search becomes None, published on `ff/search`), `target` (property), `process_pending() -> int`
    (matches every waiting frame, returns how many), `start()` (worker thread that waits on an event and
    calls `process_pending`), `alerts() -> list[Alert]` (newest first), `alert(id) -> Alert | None`,
    `clear_alerts()`.
  - On an alert: publish `ff/alert/{user}` (phone alert JSON) and `ff/admin/alerts` (admin alert JSON).

- [ ] **Step 1: Write the failing tests** (`StubMatcher`: `reference` returns a set result per photo,
`search` returns the next scripted list of `FaceHit`s and records which frame seqs it saw; frames carry a
real tiny JPEG from `cv2.imencode`)

```python
def test_three_of_five_fires_once(): t = PhoneTracker(); assert [t.update("a", h, i * 100) for i, h in enumerate([1, 0, 1, 1])] == [0, 0, 0, 1]
def test_two_hits_never_fire(); def test_miss_frame_never_fires(); def test_window_forgets_old_hits()
def test_cooldown_per_phone():   # a fires at 0; a blocked at 4999, allowed at 5000; b unaffected by a's cooldown
def test_reset_clears()

def test_alert_reaches_that_phone_and_admin(engine, sent):
    engine.set_target("Shivi", [jpeg]); for seq in 1..3: frame(alice, seq, hit 0.71); engine.process_pending()
    assert ("ff/alert/alice", {"id": 1, "name": "Shivi", "score": 0.71, "frameSeq": 3, "t": NOW}) in decoded(sent)
    admin = payload of "ff/admin/alerts"; assert admin["user"] == "alice" and admin["image"] == "/api/alerts/1/image"
    assert engine.alert(1).image.startswith(b"\xff\xd8")
    assert not any(t.startswith("ff/alert/") and t != "ff/alert/alice" for t, _ in sent)
def test_no_target_no_alert()
def test_only_newest_waiting_frame_is_matched():       # Review Focus 1
    frame(alice, 1); frame(alice, 2); engine.process_pending(); assert stub.seen == [2]
def test_bad_jpeg_does_not_stop_matching():            # Review Focus 2
    frame(alice, 1, jpeg=b"junk"); frame(bob, 2); engine.process_pending(); assert stub.seen == [2]
def test_new_person_clears_history():                  # Review Focus 5
    two hits; engine.set_target("Other", [jpeg]); one hit -> no alert
def test_threshold_from_settings(): set_settings(threshold=0.8); three 0.71 frames -> no alert
def test_search_is_announced(): set_target("Shivi") -> ("ff/search", {"search": {"id": 1, "name": "Shivi"}, "t": NOW});
    set_target("Other") -> id 2; clear_target() -> {"search": None, ...}; a heartbeat ack then carries "search": None
def test_old_search_frames_dropped():                  # Review Focus 5
    set_target("A"); set_target("B"); three hit frames with search=1 -> stub.seen == [] and no alert
def test_keeps_newest_50_alerts(); def test_clear_alerts()
@pytest.mark.parametrize("photos,results,error", [
    ([b"junk"], [...], "Couldn't open that photo. Try another one."),
    ([jpeg], [None], "No face found in this photo. Try another one."),
    ([jpeg, jpeg], [None, None], "None of these photos had a usable face. Try others."),
    ([jpeg] * 6, ..., "Pick at most 5 photos.")])
def test_target_errors(...); def test_empty_name -> "Type the person's name."
def test_target_note(): three photos, one with 2 faces, one None -> "Using 2 of 3 photos; 1 had no face or couldn't be opened.\n1 photo had several faces; using the largest one."
```

- [ ] **Step 2: Run — Expected: FAIL (ImportError: tracker)**

- [ ] **Step 3: Implement.** Hit = best face similarity ≥ `settings.threshold`; a frame with no faces is a
miss. Snapshot = `annotate` on the best face. Matching happens outside the engine lock; only state changes
take it. Each matched frame with faces logs at INFO `"{user} frame {seq}: best {score:.2f}"` (used for
threshold tuning in Task 10). `__main__` now builds the real `FaceMatcher` and calls `engine.start()`.

- [ ] **Step 4: Run the whole suite — Expected: all pass, 0 skipped**

- [ ] **Step 5: Commit** — `git commit -m "Web: frames from phones become alerts"`

### Task 8: Admin APIs and the admin page

**Files:**
- Modify: `web/facefinder_web/app.py`, `web/facefinder_web/static/admin.html`, `style.css`
- Create: `web/facefinder_web/static/admin.js`
- Test: `web/tests/test_app_admin.py`

**Interfaces:**
- Consumes: `UserStore`, `Engine` (Task 7 API), broker `put_user`/`delete_user`.
- Produces (admin only; phone → 403, logged out → 401; errors are `400 {"error": "<exact copy>"}`):
  - `GET /api/users` → `[{"username", "role"}]`; `POST /api/users` JSON `{"username", "password", "role"}`
    → 201 and `broker.put_user(name, broker_password, role)`; `DELETE /api/users/{name}` → 204 and
    `broker.delete_user(name)`, 404 if unknown, 400 "You can't remove yourself."
  - `GET /api/target` → `{"name", "faces": ["/api/target/faces/0", …]}` or `null`; `POST /api/target`
    multipart `name` + `photos` (≤ 5 files, each ≤ 10 MB, else the exact copy) → `{"name", "note"}`;
    `GET /api/target/faces/{i}` → `image/jpeg`; `DELETE /api/target` → 204.
  - `GET /api/settings` / `PUT /api/settings` → `{"frameMs", "hbMs", "jpegQuality", "threshold"}`.
  - `GET /api/link` → `{"url": str | null}` (the `--public-url`); `GET /api/link/qr.svg` → `image/svg+xml`
    QR code of it from `segno`, 404 when there is no link. `create_app` gains `public_url: str | None = None`.
  - `GET /api/phones` → the engine's phone list; `GET /api/alerts` → admin alert JSON list, newest first,
    no image bytes; `GET /api/alerts/{id}/image` → `image/jpeg` or 404; `DELETE /api/alerts` → 204.

- [ ] **Step 1: Write the failing tests** (TestClient over https, `RecordingBroker`, `Engine` with `StubMatcher`)

```python
@pytest.mark.parametrize("method,url", [("get", "/api/users"), ("post", "/api/users"), ("delete", "/api/users/x"),
    ("get", "/api/target"), ("post", "/api/target"), ("delete", "/api/target"), ("get", "/api/settings"),
    ("put", "/api/settings"), ("get", "/api/phones"), ("get", "/api/alerts"), ("delete", "/api/alerts")])
def test_phone_users_are_refused(phone_client, method, url): assert getattr(phone_client, method)(url).status_code == 403
def test_add_user_also_creates_broker_login(admin_client, store, broker):
    r = admin_client.post("/api/users", json={"username": "phone2", "password": "secret3", "role": "phone"}); r.status_code == 201
    assert broker.calls[-1] == ("put_user", "phone2", store.get("phone2").broker_password, "phone")
def test_add_user_error(admin_client): bad name -> 400 {"error": "Username: lowercase letters, digits, _ and - only, up to 32."}
def test_remove_user(admin_client, broker): 204; broker.calls[-1] == ("delete_user", "alice"); again -> 404
def test_cannot_remove_self(admin_client): DELETE /api/users/boss -> 400 {"error": "You can't remove yourself."}
def test_set_target(admin_client): two photos -> 200 {"name": "Shivi", "note": None}; GET /api/target faces has 2 urls; face url -> image/jpeg
def test_photo_too_big(admin_client): 10 MB + 1 byte -> 400 {"error": "Each photo must be under 10 MB."}
def test_settings_roundtrip(admin_client): PUT {"frameMs": 1000} -> 200 {"frameMs": 1000, "hbMs": 60000, "jpegQuality": 0.7, "threshold": 0.5}
def test_link_and_qr(admin_client_with_url): /api/link -> {"url": "https://x.trycloudflare.com"}; qr.svg starts with b"<svg" or b"<?xml"
def test_no_link_no_qr(admin_client): /api/link -> {"url": None}; qr.svg -> 404
def test_settings_invalid_unchanged(admin_client): PUT {"threshold": 2} -> 400 "Threshold: 0.30–0.90."; GET unchanged
def test_alerts_listing_and_image(admin_client, engine): after a stubbed alert: list has 1 without bytes; image -> image/jpeg; /api/alerts/99/image -> 404; DELETE -> list empty
```

- [ ] **Step 2: Run — Expected: FAIL (404/405 from missing routes)**

- [ ] **Step 3: Implement the routes.** Read uploads with a size cap (stop reading past 10 MB).

- [ ] **Step 4: Implement the admin page.** At the top: the public link as text and its QR code (or "Not
running through the tunnel" when there is none). Sections: Person (name, multi-file picker `accept="image/*"`,
Set, current faces, note or error, Clear), Phones (user, device, status, last heartbeat as "N s ago", last
frame number, location as plain "lat, lon (±acc m)" — no map links), Alerts (snapshot, user, device,
frame number, time, score, location; Clear), Users (add form with role select; list with Remove), Settings
(frame interval ms, heartbeat s, JPEG quality, threshold; Save; errors shown). Initial data from the APIs; live updates
from MQTT as the admin (`/api/me` broker password, client id `clientId(user, "admin-page")`), subscribed to
`ff/admin/#`: alerts are prepended, phones re-rendered.

- [ ] **Step 5: Run the whole suite — Expected: all pass, 0 skipped**

- [ ] **Step 6: Manual check** — `./run.sh tunnel`, log in as the admin at `http://localhost:8001`, check
the link and QR code (scanning it opens the login page on a phone), set a
person from `tests/data/face_a.jpg`, add and remove a user, change the frame interval. Expected: no errors
in the browser console; a phone left running shows "Searching for …" and its status changes live.

- [ ] **Step 7: Commit** — `git commit -m "Web: admin page"`

### Task 9: The phone page alerts

**Files:**
- Modify: `web/facefinder_web/static/phone.js`, `phone.html`, `style.css`, `logic.js`
- Test: `web/tests/logic.test.mjs`

**Interfaces:**
- Consumes: phone alert JSON on `ff/alert/{user}`.
- Produces: `logic.js` adds `alertText({name, score}) -> {title, detail}` (`{"title": "FOUND Shivi",
  "detail": "score 0.71"}`) and `locationOf(position) -> {lat, lon, acc}` (acc rounded to whole metres).

- [ ] **Step 1: Write the failing JS tests**

```js
test("alert text", () => assert.deepEqual(alertText({name: "Shivi", score: 0.714}), {title: "FOUND Shivi", detail: "score 0.71"}));
test("location", () => assert.deepEqual(locationOf({coords: {latitude: 12.9, longitude: 77.6, accuracy: 14.6}}), {lat: 12.9, lon: 77.6, acc: 15}));
```

- [ ] **Step 2: Run — Expected: FAIL (alertText is not exported)**

Run: `cd web && node --test tests/`

- [ ] **Step 3: Implement.** Subscribe `ff/alert/{user}`. On an alert: full-screen banner (`alertText`),
closes on tap or after 5 s; a 300 ms 880 Hz beep from an `AudioContext` created on the Start tap;
`navigator.vibrate?.([300, 100, 300])`. Start also requests `navigator.wakeLock?.request("screen")` and
requests it again when the page becomes visible. A "Share my location" checkbox (off by default) starts
`navigator.geolocation.watchPosition`; frames carry the latest `locationOf` or null.

- [ ] **Step 4: Run the JS tests and the whole Python suite — Expected: all pass**

- [ ] **Step 5: Manual check** — admin sets the person from `tests/data/face_a.jpg`; the phone points at
`face_a.jpg` shown full-screen on the laptop. Expected: banner "FOUND …" and a beep on the phone (and a
vibration on Android) within about 2 s, and the alert with its snapshot on the admin page; `face_b.jpg`
gives no alert.

- [ ] **Step 6: Commit** — `git commit -m "Web: phones show, sound and vibrate alerts"`

### Task 10: Live test, threshold and README

**Files:**
- Create: `web/README.md`
- Modify: `README.md` (root: a short "Web version" section pointing to `web/README.md`), and
  `web/facefinder_web/settings.py` only if the data calls for a new default threshold

- [ ] **Step 1: Live test (checkpoint with the user).** With a consenting classmate: their 3–5 photos set
as the person; two phones (one iPhone, one Android) searching at once, in the mode Task 5 showed works.
Collect from the server log the best scores for the right person and for at least two other people, and
time from the person stepping into view to the banner (phone video or stopwatch).
Expected: the right person triggers an alert on the phone that sees them and on the admin page only; the
other phone gets nothing; no alerts from other people.

- [ ] **Step 2: Threshold.** If the scores show a clearer midpoint than 0.50 between right and wrong
people, change `Settings.threshold`'s default and the `Global Constraints` value in the README, with the
numbers in the commit message. Otherwise leave it.

- [ ] **Step 3: Write `web/README.md`**: what it is (the whiteboard flow), first-time setup (Docker
Desktop open, `./broker.sh`, `create-user` for the admin), running (`run.sh tunnel|local`; the link
changes every run, phones scan the QR code; a fixed link needs a named tunnel and a domain on Cloudflare,
not done), roles and topics table, heartbeat and search rules, data use per phone measured in Task 5, what
is stored and for how long, the consent note ("everyone in front of a phone is sent to the laptop, through
Cloudflare"), the demo checklist (laptop charged and online with a phone hotspot as backup internet, Docker
Desktop running, phones logged in and on "connected", person set, a test alert before the audience
arrives), and tests (`pytest`, `node --test`).

- [ ] **Step 4: Run every test — Expected: all pass, 0 skipped**

Run: `cd web && .venv/bin/python -m pytest -q && node --test tests/`

- [ ] **Step 5: Commit** — `git commit -m "Web: README, live test results"`
