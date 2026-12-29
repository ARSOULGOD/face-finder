#!/usr/bin/env bash
# ./run.sh quick  - website through a Cloudflare quick tunnel (new link every start)
# ./run.sh local  - website on this laptop only
# Works with macOS's bash 3.2 too (no negative array indexes, no empty arrays under set -u).
set -euo pipefail
cd "$(dirname "$0")"
mode=${1:-}
case "$mode" in quick|local) ;; *) echo "usage: ./run.sh quick|local" >&2; exit 2;; esac
# Start the broker here only when broker.env says it is on this machine (the first run creates the file).
bf=${FF_BROKER_FILE:-../broker/broker.env}
host=127.0.0.1
[ -f "$bf" ] && host=$( set -a; . "$bf" >/dev/null 2>&1; echo "${BROKER_HOST:-127.0.0.1}" )
case "$host" in
  127.0.0.1|localhost|::1) ../broker/broker.sh ;;
  *) echo "Broker at $host (from $bf): not started here" ;;
esac
mkdir -p data
tunnel_pid= server_pid=
trap 'kill $tunnel_pid $server_pid 2>/dev/null || true' EXIT INT TERM
if [ "$mode" = quick ]; then
  # The bundled .tools/cloudflared is a Linux build; on a Mac use the one from Homebrew.
  cf=.tools/cloudflared
  "$cf" --version >/dev/null 2>&1 || cf=$(command -v cloudflared || true)
  [ -n "$cf" ] || { echo "cloudflared not found (on a Mac: brew install cloudflared)" >&2; exit 1; }
  : > data/cloudflared.log
  "$cf" tunnel --url http://127.0.0.1:8001 >data/cloudflared.log 2>&1 &
  tunnel_pid=$!
  link=
  for _ in $(seq 60); do
    link=$(grep -o 'https://[a-z0-9-]*\.trycloudflare\.com' data/cloudflared.log | grep -v '^https://api\.' | head -1 || true)
    [ -n "$link" ] && break
    sleep 1
  done
  [ -n "$link" ] || { echo "No tunnel link after 60 s, see data/cloudflared.log" >&2; exit 1; }
  echo "$link" > data/public_url.txt
  echo "Open on the phone: $link"
  .venv/bin/python -m facefinder_web --host 127.0.0.1 --port 8001 --public-url "$link" &
else
  echo "Open: http://localhost:8001"
  .venv/bin/python -m facefinder_web --host 127.0.0.1 --port 8001 &
fi
server_pid=$!
wait "$server_pid"
