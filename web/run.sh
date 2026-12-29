#!/usr/bin/env bash
# ./run.sh quick  - website through a Cloudflare quick tunnel (new link every start)
# ./run.sh local  - website on this laptop only
set -euo pipefail
cd "$(dirname "$0")"
mode=${1:-}
case "$mode" in quick|local) ;; *) echo "usage: ./run.sh quick|local" >&2; exit 2;; esac
./broker.sh
mkdir -p data
pids=()
trap 'kill "${pids[@]}" 2>/dev/null || true' EXIT INT TERM
extra=()
if [ "$mode" = quick ]; then
  : > data/cloudflared.log
  .tools/cloudflared tunnel --url http://127.0.0.1:8001 >data/cloudflared.log 2>&1 &
  pids+=($!)
  link=
  for _ in $(seq 60); do
    link=$(grep -o 'https://[a-z0-9-]*\.trycloudflare\.com' data/cloudflared.log | grep -v '^https://api\.' | head -1 || true)
    [ -n "$link" ] && break
    sleep 1
  done
  [ -n "$link" ] || { echo "No tunnel link after 60 s, see data/cloudflared.log" >&2; exit 1; }
  echo "$link" > data/public_url.txt
  extra=(--public-url "$link")
  echo "Open on the phone: $link"
else
  echo "Open: http://localhost:8001"
fi
.venv/bin/python -m facefinder_web --host 127.0.0.1 --port 8001 "${extra[@]}" &
pids+=($!)
wait "${pids[-1]}"
