"""In-memory per-recipient rate limit for interactive sends (not persisted)."""
import time
from collections import defaultdict, deque

LIMIT = 5
WINDOW_SECONDS = 60

_attempts = defaultdict(deque)


def _now():
    return time.monotonic()


def try_acquire(recipient):
    """Count an attempt for recipient; return False (counting nothing) if the limit is reached."""
    attempts = _attempts[recipient.lower()]
    now = _now()
    while attempts and now - attempts[0] >= WINDOW_SECONDS:
        attempts.popleft()
    if len(attempts) >= LIMIT:
        return False
    attempts.append(now)
    return True
