"""Where the Solace broker is and how to log in to it, read from broker/broker.env."""
from dataclasses import dataclass
from pathlib import Path

from .envfile import read_env

LOCAL_HOSTS = ("127.0.0.1", "localhost", "::1")


@dataclass(frozen=True)
class BrokerSettings:
    host: str
    vpn: str
    mqtt_port: int
    ws_port: int
    semp_port: int
    tls: bool
    admin_user: str
    admin_password: str

    @property
    def semp_url(self) -> str:
        return f"{'https' if self.tls else 'http'}://{self.host}:{self.semp_port}/SEMP/v2/config"

    @property
    def ws_url(self) -> str:
        return f"{'wss' if self.tls else 'ws'}://{self.host}:{self.ws_port}"

    @property
    def is_local(self) -> bool:
        return self.host in LOCAL_HOSTS


def _port(env: dict, key: str, default: int) -> int:
    v = env.get(key, str(default))
    if not v.isdigit() or not 1 <= int(v) <= 65535:
        raise ValueError(f"{key} must be a port number (1–65535), got {v!r}")
    return int(v)


def read_broker(path: Path) -> BrokerSettings:
    path = Path(path)
    if not path.exists():
        raise FileNotFoundError(f"Broker settings {path} not found. Run broker/broker.sh (it creates the file), "
                                f"or copy broker.env from the machine that runs the broker.")
    env = read_env(path)
    tls = env.get("BROKER_TLS", "false").lower()
    if tls not in ("true", "false"):
        raise ValueError(f"BROKER_TLS must be true or false, got {tls!r}")
    if not env.get("BROKER_ADMIN_PASSWORD"):
        raise ValueError(f"BROKER_ADMIN_PASSWORD is missing in {path}")
    return BrokerSettings(
        host=env.get("BROKER_HOST", "127.0.0.1"),
        vpn=env.get("BROKER_VPN", "default"),
        mqtt_port=_port(env, "BROKER_MQTT_PORT", 1883),
        ws_port=_port(env, "BROKER_WS_PORT", 8000),
        semp_port=_port(env, "BROKER_SEMP_PORT", 8080),
        tls=tls == "true",
        admin_user=env.get("BROKER_ADMIN_USER", "admin"),
        admin_password=env["BROKER_ADMIN_PASSWORD"],
    )
