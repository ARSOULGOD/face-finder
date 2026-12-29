"""Secrets and where the settings files are. Secrets are generated once and kept in data_dir/config.json (0600).
The broker's address and login come from broker/broker.env, the face model from web/model.env
(override either with FF_BROKER_FILE / FF_MODEL_FILE)."""
import json
import os
import secrets
from dataclasses import dataclass
from functools import cached_property
from pathlib import Path

from .broker_settings import BrokerSettings, read_broker
from .model_settings import ModelSettings, read_model

WEB_DIR = Path(__file__).resolve().parent.parent
REPO_DIR = WEB_DIR.parent
DEFAULT_DATA_DIR = WEB_DIR / "data"
DEFAULT_BROKER_FILE = REPO_DIR / "broker" / "broker.env"
DEFAULT_MODEL_FILE = WEB_DIR / "model.env"
_SECRET_KEYS = ("session_secret", "server_mqtt_password")


@dataclass(frozen=True)
class Config:
    data_dir: Path
    session_secret: str
    server_mqtt_password: str
    db_path: Path
    broker_file: Path
    model_file: Path

    @cached_property
    def broker(self) -> BrokerSettings:  # read on first use, so `manage` works before the broker file exists
        return read_broker(self.broker_file)

    @cached_property
    def model(self) -> ModelSettings:
        return read_model(self.model_file)


def load_or_create(data_dir: Path, broker_file: Path | None = None, model_file: Path | None = None) -> Config:
    data_dir = Path(data_dir)
    data_dir.mkdir(mode=0o700, parents=True, exist_ok=True)
    path = data_dir / "config.json"
    if path.exists():
        saved = json.loads(path.read_text())
    else:
        saved = {k: secrets.token_urlsafe(32) for k in _SECRET_KEYS}
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(fd, "w") as f:
            json.dump(saved, f)
    return Config(
        data_dir=data_dir,
        **{k: saved[k] for k in _SECRET_KEYS},
        db_path=data_dir / "facefinder.db",
        broker_file=Path(broker_file or os.environ.get("FF_BROKER_FILE") or DEFAULT_BROKER_FILE),
        model_file=Path(model_file or os.environ.get("FF_MODEL_FILE") or DEFAULT_MODEL_FILE),
    )
