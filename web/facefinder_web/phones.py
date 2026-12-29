from .messages import Location, location_json


def phone_status(now_ms: int, last_hb_ms: int | None, hb_ms: int, offline: bool) -> str:
    if offline or last_hb_ms is None:
        return "offline"
    return "online" if now_ms - last_hb_ms <= 2 * hb_ms + 5000 else "lost"


class PhoneRegistry:
    """Latest state per phone user. Callers serialise access (engine lock)."""

    def __init__(self):
        self._p: dict[str, dict] = {}

    def _get(self, user: str) -> dict:
        return self._p.setdefault(user, {"device": None, "hb": None, "seq": None,
                                         "loc": None, "offline": False})

    def heartbeat(self, user: str, device: str, now_ms: int, loc: Location) -> None:
        self._get(user).update(device=device, hb=now_ms, loc=loc, offline=False)

    def frame(self, user: str, device: str, seq: int, loc: Location) -> None:
        self._get(user).update(device=device, seq=seq, loc=loc)

    def offline(self, user: str) -> None:
        self._get(user)["offline"] = True

    def snapshot(self, users: list[str], now_ms: int, hb_ms: int) -> list[dict]:
        out = []
        for u in sorted(users):
            p = self._p.get(u) or {"device": None, "hb": None, "seq": None, "loc": None, "offline": False}
            out.append({"user": u, "device": p["device"],
                        "status": phone_status(now_ms, p["hb"], hb_ms, p["offline"]),
                        "lastHb": p["hb"], "lastFrameSeq": p["seq"], "loc": location_json(p["loc"])})
        return out

    def online_users(self, now_ms: int, hb_ms: int) -> list[str]:
        return sorted(u for u, p in self._p.items()
                      if phone_status(now_ms, p["hb"], hb_ms, p["offline"]) == "online")
