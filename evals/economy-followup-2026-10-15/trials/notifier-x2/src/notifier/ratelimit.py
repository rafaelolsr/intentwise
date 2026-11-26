"""Per-recipient rolling-window limit for interactive notify. In-memory only."""
import time

LIMIT = 5
WINDOW_SECONDS = 60

_clock = time.monotonic
_attempts = {}


def try_acquire(recipient):
    """Count an attempt for recipient and return True, or return False if the limit is reached.

    An attempt made at time t counts until t + WINDOW_SECONDS (exclusive).
    """
    key = recipient.casefold()
    now = _clock()
    recent = [t for t in _attempts.get(key, ()) if now - t < WINDOW_SECONDS]
    if len(recent) >= LIMIT:
        _attempts[key] = recent
        return False
    recent.append(now)
    _attempts[key] = recent
    return True


def reset():
    _attempts.clear()
