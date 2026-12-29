"""Which face model and face finder to use, read from web/model.env."""
from dataclasses import dataclass
from pathlib import Path

from .envfile import read_env

NORMALIZE = ("per-image", "127.5")  # FaceNet's per-image standardisation, or (x - 127.5) / 128


@dataclass(frozen=True)
class ModelSettings:
    face_model: Path
    normalize: str
    detector: Path
    detector_score: float
    match_threshold: float


def _number(env: dict, key: str, default: float, lo: float, hi: float) -> float:
    v = env.get(key, str(default))
    try:
        x = float(v)
    except ValueError:
        x = None
    if x is None or not lo <= x <= hi:
        raise ValueError(f"{key} must be a number from {lo} to {hi}, got {v!r}")
    return x


def read_model(path: Path) -> ModelSettings:
    path = Path(path)
    env = read_env(path)
    where = path.resolve().parent  # relative paths are relative to the settings file
    for key in ("FACE_MODEL", "DETECTOR"):
        if not env.get(key):
            raise ValueError(f"{key} is missing in {path}")
    normalize = env.get("FACE_NORMALIZE", "per-image")
    if normalize not in NORMALIZE:
        raise ValueError(f"FACE_NORMALIZE must be one of {', '.join(NORMALIZE)}, got {normalize!r}")
    return ModelSettings(
        face_model=(where / env["FACE_MODEL"]).resolve(),
        normalize=normalize,
        detector=(where / env["DETECTOR"]).resolve(),
        detector_score=_number(env, "DETECTOR_SCORE", 0.9, 0.0, 1.0),
        match_threshold=_number(env, "MATCH_THRESHOLD", 0.5, 0.30, 0.90),
    )
