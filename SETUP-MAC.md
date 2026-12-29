# Setting up Face Finder (website version) on a MacBook

This moves the whole system (Solace broker, matching server, database, website) onto a Mac. The Mac then
plays the laptop's role: phones anywhere reach it through a Cloudflare link. How the demo itself runs is in
[`web/README.md`](web/README.md).

## What the Mac needs

- **An Apple Silicon Mac (M1 or later).** The face-model runtime (`ai-edge-litert`) has Mac builds for Apple
  Silicon only, so an Intel Mac cannot run the server. Check: Apple menu → About This Mac → "Chip: Apple M…".
- **macOS 15 (Sequoia) or later** for the OpenCV version this project pins. On macOS 13 or 14, see step 4.
- About 6 GB free memory for Docker, 5 GB of disk, internet, and an admin password for installing software.

## 1. Copy the project

**Option A — copy the folder (recommended).** On the Linux laptop, make a zip that leaves out the parts that
only work on Linux (`web/.venv`, `web/.tools`, build folders) and the private data (`web/data`):

```bash
cd ~/Documents && zip -r FaceFinder.zip ObjectTrackingApp -x 'ObjectTrackingApp/web/.venv/*' 'ObjectTrackingApp/web/.tools/*' 'ObjectTrackingApp/web/data/*' 'ObjectTrackingApp/build/*' 'ObjectTrackingApp/app/build/*' 'ObjectTrackingApp/.gradle/*' 'ObjectTrackingApp/.superpowers/*' 'ObjectTrackingApp/local.properties' 'ObjectTrackingApp/broker/broker.env'
```

Copy `FaceFinder.zip` to the Mac (USB drive or AirDrop) and unzip it, e.g. into `~/Documents`. The zip keeps
the face model (`app/src/main/assets/facenet_512.tflite`), which is not in git.

`web/data/` is left out on purpose: it holds the secrets, every account, the searches with people's photos,
alert snapshots and every phone's location log. Without it the Mac starts clean with new secrets. Copy it
only if you need the old accounts and history on the Mac, and treat it as private (it shows classmates'
faces and locations).

**Option B — clone from GitHub.** The repository is private, so the Mac's GitHub account needs access.

```bash
cd ~/Documents && git clone https://github.com/ARSOULGOD/face-finder.git ObjectTrackingApp && cd ObjectTrackingApp
```

```bash
./scripts/get-model.sh
```

(`get-model.sh` downloads the face model, about 45 MB.)

The rest of this guide assumes the project is at `~/Documents/ObjectTrackingApp`.

## 2. Install the tools (once)

1. **Homebrew** (skip if `brew --version` already works): follow the one-line install on https://brew.sh.
2. **Python 3.12, the Cloudflare tunnel tool, and Node (Node is only for the JavaScript tests):**

   ```bash
   brew install python@3.12 cloudflared node
   ```

3. **Docker Desktop for Mac (Apple Silicon)** from https://www.docker.com/products/docker-desktop/. Open it
   once and accept its terms. In Settings → Resources, give it at least 4 GB of memory (the broker runs with
   100 connections; 1,000 connections need 6 GB or more — see `web/README.md`).

## 3. Open a terminal in the website folder

```bash
cd ~/Documents/ObjectTrackingApp/web
```

All commands below run from here.

## 4. Python environment

```bash
python3.12 -m venv .venv
```

```bash
.venv/bin/pip install -r requirements.txt
```

Check it worked (it should print `ok`):

```bash
.venv/bin/python -c "import cv2, ai_edge_litert, fastapi, paho.mqtt; print('ok')"
```

**On macOS 13 or 14:** the pinned OpenCV (5.1.0.95) only has Mac builds for macOS 15 and later, so pip tries
to build it from source and fails. Install the previous release instead, which has a build for macOS 13+
(not tested with this project, but it has the same face-finder API):

```bash
.venv/bin/pip install "opencv-python-headless==5.0.0.93"
```

## 5. The broker

With Docker Desktop running:

```bash
../broker/broker.sh
```

The first run creates `broker/broker.env` (the broker's settings and admin password, kept private) and downloads the Solace broker image (about 2.5 GB; it has an Apple Silicon build) and prints
`Solace ready`. It keeps running in Docker between demos.

## 6. Your admin account

It asks for the password twice:

```bash
.venv/bin/python -m facefinder_web.manage create-user arnav --role admin
```

Phone users are added later on the admin's Users tab (that also creates their broker login at once).

## 7. Run the demo

```bash
caffeinate -dims ./run.sh quick
```

- `caffeinate` keeps the Mac awake while the demo runs; keep it plugged in and online.
- It prints a link like `https://<words>.trycloudflare.com`. Phones open that link; the admin opens
  `http://localhost:8001` on the Mac (the admin's Phones tab also shows the link, a QR code and a Copy button).
- The link changes every time `run.sh` restarts: send the new one to the phones.
- Stop with Ctrl-C. The broker keeps running; `docker stop ff-solace` stops it too.
- For the Mac alone, without the tunnel: `./run.sh local`, then open `http://localhost:8001`.

`run.sh` uses `web/.tools/cloudflared` only if it runs on this machine (it is a Linux build), otherwise the
`cloudflared` from Homebrew.

## 8. Check everything works (optional, ~1 minute)

With the broker running and **no live demo running** (the tests use the same broker):

```bash
.venv/bin/python -m pytest -q
```

```bash
node --test tests/*.test.mjs
```

Expected: all Python tests and all JavaScript tests pass (222 and 11 on the Linux laptop).

## Troubleshooting

| What you see | What to do |
|---|---|
| `pip` builds OpenCV from source, or fails on `opencv-python-headless` | macOS is older than 15: step 4's macOS 13/14 line. |
| `No matching distribution found for ai-edge-litert` | Intel Mac (not supported), or Python isn't the Apple Silicon build: `python3.12 -c "import platform; print(platform.machine())"` must print `arm64`. Don't run the terminal under Rosetta. |
| `Solace did not become ready in 180 s` | Docker Desktop isn't running or has too little memory (step 2). See `docker logs ff-solace \| tail -20`. |
| `cloudflared not found` | `brew install cloudflared`. |
| `No tunnel link after 60 s` | No internet, or a network that blocks Cloudflare; see `data/cloudflared.log`. Try a phone hotspot. |
| `address already in use` on port 8001 | Another copy is running; stop it first. |
| Phones say "disconnected, retrying" | The Mac slept or lost internet. Use `caffeinate`, keep it plugged in. |
| A photo is refused as "Couldn't open that photo" | Probably an iPhone HEIC file: upload it from Safari or export it as JPEG. |

## The Android app (optional)

The Android app in `app/` is separate from the website. To build it on the Mac, open the project folder in
Android Studio (it needs JDK 21 for Gradle) and run it on a phone with USB debugging. The website version
does not need it.
