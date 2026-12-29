# CLAUDE.md

Guidance for Claude Code in this repository.

## Project

Face Finder: find one chosen person with phone cameras, for a college demo. Everyone who appears on
camera has agreed; only point cameras at people who have.

- `main`: the Android app (Kotlin, Compose, CameraX, ML Kit, FaceNet-512 on the phone).
- `web-solace`: the website version: phone browsers stream frames over MQTT through a Solace broker to
  a Python server that matches and alerts. Contains the app too (it grew from `main`).

Read first: `ARCHITECTURE.md` (map), `decision.md` (why; the newest entry wins), then the specs and plans in
`docs/superpowers/`. For any UI work also read `PRODUCT.md` (who it's for) and `DESIGN.md` (the visual
system). When you decide something the user left open, add it to `decision.md`.

## Commands

Android (needs JDK 21 for Gradle):
```bash
JAVA_HOME=/usr/lib/jvm/java-21-openjdk-amd64 GRADLE_OPTS=-Djava.net.preferIPv4Stack=true ./gradlew testDebugUnitTest
JAVA_HOME=/usr/lib/jvm/java-21-openjdk-amd64 GRADLE_OPTS=-Djava.net.preferIPv4Stack=true ./gradlew installDebug
```

Website (from `web/`, on `web-solace`):
```bash
../broker/broker.sh               # create broker/broker.env, start the Solace container (Docker Desktop open)
.venv/bin/python -m pytest -q     # Python tests (broker tests need the broker running)
node --test tests/*.test.mjs      # JS helper tests
./run.sh quick                    # website through a Cloudflare quick tunnel (link changes each run)
./run.sh local                    # laptop only, http://localhost:8001
.venv/bin/python -m facefinder_web.manage create-user NAME --role admin|phone
```

## Rules

- Plan before code: design doc → plan → test-first (superpowers workflow). No production code without
  a failing test first.
- `app/src/main/assets/facenet_512.tflite` is git-ignored (licence unclear, demo only); get it with
  `scripts/get-model.sh`. The web server reads it from there.
- Never commit `web/.venv/`, `web/data/` (secrets, database, tunnel credentials), `web/.tools/` or
  `broker/broker.env` (broker admin password).
- Broker address and login: `broker/broker.env` (template `broker/broker.example.env`). Face model:
  `web/model.env`. Don't hard-code either in Python.
- Frames are never stored. Photos, alerts and locations live only in `web/data/facefinder.db` until the
  admin deletes them.
- Solace ports stay bound to 127.0.0.1; only the website goes through the tunnel.
- New downloads beyond those listed in the web design need the user's OK.
- When watching the phone over adb, only look at Face Finder's own screens; other apps' content is private.
- Commits end with `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`.
