from threading import Lock
from time import monotonic


WINDOW_SECONDS = 60
MAX_PER_CLIENT = 15
MAX_TOTAL = 120

_lock = Lock()
_counts: dict[str, int] = {}
_attempts = 0
_window_end = 0.0


def retry_after(client: str) -> int | None:
    """Reserve a login attempt in a per-process, fixed-minute window."""
    global _attempts, _window_end

    with _lock:
        now = monotonic()
        if now >= _window_end:
            _counts.clear()
            _attempts = 0
            _window_end = now + WINDOW_SECONDS

        count = _counts.get(client, 0)
        if _attempts >= MAX_TOTAL or count >= MAX_PER_CLIENT:
            return max(1, int(_window_end - now + 0.999))

        _counts[client] = count + 1
        _attempts += 1
        return None
