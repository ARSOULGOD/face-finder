#!/usr/bin/env bash
# Starts (or creates) the Solace broker container on THIS machine and waits until it answers.
# Settings come from broker.env next to this script (or $FF_BROKER_FILE); the first run creates it from
# broker.example.env with a new admin password. Needs only Docker and curl, so it can run on its own machine.
# The container keeps the ports, bind address, connection limit and password it was created with: after
# changing those, recreate it with  docker rm -f ff-solace  and run this again.
set -euo pipefail
here="$(cd "$(dirname "$0")" && pwd)"
file="${FF_BROKER_FILE:-$here/broker.env}"
if [ ! -f "$file" ]; then
  # Reuse the password an older version kept in web/data/config.json, so an existing container still matches.
  pw=$(sed -n 's/.*"broker_admin_password": *"\([^"]*\)".*/\1/p' "$here/../web/data/config.json" 2>/dev/null || true)
  [ -n "$pw" ] || pw=$(LC_ALL=C tr -dc 'A-Za-z0-9' </dev/urandom 2>/dev/null | head -c 40 || true)
  (umask 077; sed "s/^BROKER_ADMIN_PASSWORD=.*/BROKER_ADMIN_PASSWORD=$pw/" "$here/broker.example.env" > "$file")
  echo "Created $file"
fi
set -a; . "$file"; set +a
: "${BROKER_VPN:=default}" "${BROKER_BIND:=127.0.0.1}" "${BROKER_MAX_CONNECTIONS:=100}"
: "${BROKER_MQTT_PORT:=1883}" "${BROKER_WS_PORT:=8000}" "${BROKER_SEMP_PORT:=8080}"
[ -n "${BROKER_ADMIN_PASSWORD:-}" ] || { echo "BROKER_ADMIN_PASSWORD is empty in $file" >&2; exit 1; }
if docker container inspect ff-solace >/dev/null 2>&1; then
  docker start ff-solace >/dev/null
else
  # The container's own admin login is always "admin"; BROKER_ADMIN_USER is for brokers run elsewhere.
  docker run -d --name ff-solace --shm-size=1g \
    --ulimit core=-1 --ulimit nofile=2448:524288 \
    --env "system_scaling_maxconnectioncount=$BROKER_MAX_CONNECTIONS" \
    --env username_admin_globalaccesslevel=admin --env "username_admin_password=$BROKER_ADMIN_PASSWORD" \
    -p "$BROKER_BIND:$BROKER_SEMP_PORT:8080" -p "$BROKER_BIND:$BROKER_MQTT_PORT:1883" \
    -p "$BROKER_BIND:$BROKER_WS_PORT:8000" \
    solace/solace-pubsub-standard:latest >/dev/null
fi
probe=$BROKER_BIND; [ "$probe" = 0.0.0.0 ] && probe=127.0.0.1
for _ in $(seq 90); do
  code=$(curl -s -o /dev/null -w '%{http_code}' -u "admin:$BROKER_ADMIN_PASSWORD" \
    "http://$probe:$BROKER_SEMP_PORT/SEMP/v2/config/msgVpns/$BROKER_VPN" || true)
  if [ "$code" = 200 ]; then echo "Solace ready"; exit 0; fi
  sleep 2
done
echo "Solace did not become ready in 180 s" >&2; exit 1
