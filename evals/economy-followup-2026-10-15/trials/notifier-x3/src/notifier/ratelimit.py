"""In-memory per-recipient rate limit for the interactive notify command."""
import time

LIMIT = 5
WINDOW_SECONDS = 60

_clock = time.monotonic
_attempts = {}


def _key(recipient):
    return recipient.lower()


def _live(recipient):
    now = _clock()
    live = [t for t in _attempts.get(_key(recipient), []) if now - t < WINDOW_SECONDS]
    if live:
        _attempts[_key(recipient)] = live
    else:
        _attempts.pop(_key(recipient), None)
    return live


def is_limited(recipient):
    """True when the recipient already has LIMIT counted attempts in the window."""
    return len(_live(recipient)) >= LIMIT


def record(recipient):
    """Count one attempt that reached delivery."""
    _live(recipient)
    _attempts.setdefault(_key(recipient), []).append(_clock())


def reset():
    _attempts.clear()
