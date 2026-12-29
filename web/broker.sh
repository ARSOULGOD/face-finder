#!/usr/bin/env bash
# Starts (or creates) the Solace broker container and waits until SEMP answers.
# 100 connections: 1000 needs 5.51 GiB, Docker Desktop has 4.22 GiB (valid values: 100, 1000, 10000, ...).
set -euo pipefail
cd "$(dirname "$0")"
PW=$(.venv/bin/python -c 'from facefinder_web.config import *; print(load_or_create(DEFAULT_DATA_DIR).broker_admin_password)')
if docker container inspect ff-solace >/dev/null 2>&1; then
  docker start ff-solace >/dev/null
else
  docker run -d --name ff-solace --shm-size=1g \
    --ulimit core=-1 --ulimit nofile=2448:524288 \
    --env system_scaling_maxconnectioncount=100 \
    --env username_admin_globalaccesslevel=admin --env "username_admin_password=$PW" \
    -p 127.0.0.1:8080:8080 -p 127.0.0.1:1883:1883 -p 127.0.0.1:8000:8000 \
    solace/solace-pubsub-standard:latest >/dev/null
fi
for _ in $(seq 90); do
  code=$(curl -s -o /dev/null -w '%{http_code}' -u "admin:$PW" http://127.0.0.1:8080/SEMP/v2/config/msgVpns/default || true)
  if [ "$code" = 200 ]; then echo "Solace ready"; exit 0; fi
  sleep 2
done
echo "Solace did not become ready in 180 s" >&2; exit 1
