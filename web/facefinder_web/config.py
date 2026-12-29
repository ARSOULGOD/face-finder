"""Secrets and fixed locations. Secrets are generated once and kept in data_dir/config.json (0600)."""
import json
import os
import secrets
from dataclasses import dataclass
from pathlib import Path

WEB_DIR = Path(__file__).resolve().parent.parent
DEFAULT_DATA_DIR = WEB_DIR / "data"
_SECRET_KEYS = ("session_secret", "broker_admin_password", "server_mqtt_password")


@dataclass(frozen=True)
class Config:
    data_dir: Path
    session_secret: str
    broker_admin_password: str
    server_mqtt_password: str
    semp_url: str
    mqtt_host: str
    mqtt_port: int
    mqtt_ws_url: str
    db_path: Path
    facenet_path: Path
    yunet_path: Path


def load_or_create(data_dir: Path) -> Config:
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
        semp_url="http://127.0.0.1:8080/SEMP/v2/config",
        mqtt_host="127.0.0.1",
        mqtt_port=1883,
        mqtt_ws_url="ws://127.0.0.1:8000",
        db_path=data_dir / "facefinder.db",
        facenet_path=WEB_DIR.parent / "app/src/main/assets/facenet_512.tflite",
        yunet_path=WEB_DIR / "models/face_detection_yunet_2023mar.onnx",
    )
