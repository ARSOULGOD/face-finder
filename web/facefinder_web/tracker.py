from collections import deque


class PhoneTracker:
    """Per phone: alert when `needed` of the last `window` frames matched, at most once per cooldown."""

    def __init__(self, window: int = 5, needed: int = 3, cooldown_ms: int = 5000):
        self._window, self._needed, self._cooldown = window, needed, cooldown_ms
        self._hits: dict[str, deque] = {}
        self._last_alert: dict[str, int] = {}

    def update(self, user: str, hit: bool, now_ms: int) -> bool:
        hits = self._hits.setdefault(user, deque(maxlen=self._window))
        hits.append(bool(hit))
        if not hit or sum(hits) < self._needed:
            return False
        last = self._last_alert.get(user)
        if last is not None and now_ms - last < self._cooldown:
            return False
        self._last_alert[user] = now_ms
        return True

    def reset(self) -> None:
        self._hits.clear()
        self._last_alert.clear()
