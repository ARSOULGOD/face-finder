import math
from dataclasses import dataclass


@dataclass(frozen=True)
class Settings:
    frame_ms: int = 500
    hb_ms: int = 60000
    jpeg_quality: float = 0.7
    threshold: float = 0.5


def _num(v, lo, hi, integer):
    ok = isinstance(v, int) if integer else isinstance(v, (int, float))
    # compare first: int/float comparison never overflows, math.isfinite(huge int) does
    return ok and not isinstance(v, bool) and lo <= v <= hi and (not isinstance(v, float) or math.isfinite(v))


# key, field, lo, hi, integer, message
_RULES = [
    ("frameMs", "frame_ms", 100, 10000, True, "Frame interval: 100–10000 ms."),
    ("hbMs", "hb_ms", 10000, 300000, True, "Heartbeat interval: 10000–300000 ms."),
    ("jpegQuality", "jpeg_quality", 0.30, 0.95, False, "JPEG quality: 0.30–0.95."),
    ("threshold", "threshold", 0.30, 0.90, False, "Threshold: 0.30–0.90."),
]


def parse_settings(data: dict, current: Settings) -> Settings:
    changes = {}
    for key, field, lo, hi, integer, msg in _RULES:
        if key in data:
            if not _num(data[key], lo, hi, integer):
                raise ValueError(msg)
            changes[field] = data[key]
    return Settings(**{**current.__dict__, **changes})


def settings_json(s: Settings) -> dict:
    return {"frameMs": s.frame_ms, "hbMs": s.hb_ms,
            "jpegQuality": s.jpeg_quality, "threshold": s.threshold}
