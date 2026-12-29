# The Solace broker

FaceFinder's phones and server talk through a Solace PubSub+ broker. This folder runs one in Docker and
holds the settings the server uses to find it.

| File | What it is |
|---|---|
| `broker.sh` | Starts (or creates) the broker container `ff-solace` on this machine and waits until it answers. Needs only Docker and curl. |
| `broker.example.env` | The settings template, committed. |
| `broker.env` | Your settings, made from the template on the first run with a new admin password. **Private and git-ignored.** |

## On the same machine as the server (default)

Nothing to do: `web/run.sh` runs `broker.sh` for you when `BROKER_HOST` is `127.0.0.1`. To run it by hand:

```bash
./broker/broker.sh
```

## On its own machine

1. Copy this folder to the broker machine (Docker must be installed there).
2. In `broker.env` set `BROKER_BIND=0.0.0.0`, so other machines can reach the ports, then run
   `./broker.sh`. Allow ports `BROKER_MQTT_PORT`, `BROKER_WS_PORT` and `BROKER_SEMP_PORT` through that
   machine's firewall to the server machine only.
3. On the server machine, put a copy of that `broker.env` in `broker/` and change `BROKER_HOST` to the
   broker machine's address. `run.sh` then leaves the local broker alone.

Without encryption, passwords and camera frames cross the network in the clear: only do this on a network
you trust.

## Solace Cloud or any encrypted broker

Set `BROKER_TLS=true`, plus that broker's `BROKER_HOST`, ports (copy them from the broker's connection
details, e.g. the Solace Cloud console), `BROKER_VPN` and management login (`BROKER_ADMIN_USER`, `BROKER_ADMIN_PASSWORD`). The server
then uses `mqtts`, `wss` and `https`, checked against the system's trusted certificates. At start-up the
server switches the VPN to require logins and creates its permission profiles and logins, so the
management login needs the rights to do that. Not tried against Solace Cloud yet.

## Changing settings

- The server reads `broker.env` when it starts: restart it after editing.
- The container keeps the ports, bind address, connection limit and password it was created with. To
  change those: `docker rm -f ff-solace`, then `./broker.sh`.
- `BROKER_MAX_CONNECTIONS`: 100, 1000, 10000, … 1000 needs about 6 GB of memory for Docker.
- Who may publish or subscribe to what is set in `web/facefinder_web/broker_admin.py`.
