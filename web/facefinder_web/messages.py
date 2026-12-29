import base64
import binascii
import json
import math
from dataclasses import dataclass

from .settings import Settings

KINDS = ("frames", "hb", "ack", "search", "alert", "status")
ADMIN_ALERTS = "ff/admin/alerts"
ADMIN_PHONES = "ff/admin/phones"
MAX_JPEG = 1_000_000


@dataclass(frozen=True)
class Location:
    lat: float
    lon: float
    acc: float | None


@dataclass(frozen=True)
class Frame:
    device: str
    search: int
    seq: int
    t: int
    jpeg: bytes
    loc: Location


@dataclass(frozen=True)
class Heartbeat:
    device: str
    seq: int
    t: int
    loc: Location


@dataclass(frozen=True)
class Search:
    id: int
    name: str


def topic(kind: str, user: str) -> str:
    return f"ff/{kind}/{user}"


def user_of(t: str) -> tuple[str, str] | None:
    parts = t.split("/")
    if len(parts) == 3 and parts[0] == "ff" and parts[1] in KINDS and parts[2]:
        return parts[1], parts[2]
    return None


def _int(v, minimum=0):
    return isinstance(v, int) and not isinstance(v, bool) and v >= minimum


def _float(v, lo, hi):
    if not isinstance(v, (int, float)) or isinstance(v, bool):
        return False
    try:
        return math.isfinite(float(v)) and lo <= v <= hi  # float() overflows on huge ints
    except OverflowError:
        return False


def _load(payload: bytes) -> dict | None:
    try:
        d = json.loads(payload)
    except (ValueError, RecursionError):
        return None
    return d if isinstance(d, dict) else None


def _location(d) -> Location | None:
    if not isinstance(d, dict) or not _float(d.get("lat"), -90, 90) or not _float(d.get("lon"), -180, 180):
        return None
    acc = d.get("acc")
    if acc is not None and not _float(acc, 0, math.inf):
        return None
    return Location(float(d["lat"]), float(d["lon"]), None if acc is None else float(acc))


def _device(v) -> bool:
    return isinstance(v, str) and 1 <= len(v) <= 64


def parse_frame(payload: bytes) -> Frame | None:
    d = _load(payload)
    if d is None or not _device(d.get("device")):
        return None
    if not (_int(d.get("search")) and _int(d.get("seq")) and _int(d.get("t"))):
        return None
    jpeg = d.get("jpeg")
    # base64 inflates by 4/3; reject oversize before decoding
    if not isinstance(jpeg, str) or len(jpeg) > MAX_JPEG * 4 // 3 + 4:
        return None
    try:
        raw = base64.b64decode(jpeg, validate=True)
    except (binascii.Error, ValueError):
        return None
    loc = _location(d.get("loc"))
    if len(raw) > MAX_JPEG or loc is None:
        return None
    return Frame(d["device"], d["search"], d["seq"], d["t"], raw, loc)


def parse_heartbeat(payload: bytes) -> Heartbeat | None:
    d = _load(payload)
    if d is None or not _device(d.get("device")) or not (_int(d.get("seq")) and _int(d.get("t"))):
        return None
    loc = _location(d.get("loc"))
    return None if loc is None else Heartbeat(d["device"], d["seq"], d["t"], loc)


def parse_status(payload: bytes) -> bool | None:
    d = _load(payload)
    online = None if d is None else d.get("online")
    return online if isinstance(online, bool) else None


def _search_json(s: Search | None):
    return None if s is None else {"id": s.id, "name": s.name}


def make_ack(hb_seq: int | None, now_ms: int, settings: Settings, search: Search | None) -> bytes:
    return json.dumps({
        "seq": hb_seq, "t": now_ms,
        "settings": {"frameMs": settings.frame_ms, "hbMs": settings.hb_ms,
                     "jpegQuality": settings.jpeg_quality},
        "search": _search_json(search)}).encode()


def make_search(search: Search | None, now_ms: int) -> bytes:
    return json.dumps({"search": _search_json(search), "t": now_ms}).encode()


def location_json(loc: Location | None) -> dict | None:
    return None if loc is None else {"lat": loc.lat, "lon": loc.lon, "acc": loc.acc}
