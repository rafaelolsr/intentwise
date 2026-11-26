import json
import re
import time
from collections import defaultdict, deque

from . import transport

DEADLETTER_PATH = "deadletter.jsonl"
MAX_LENGTH = 500
RATE_LIMIT = 5
RATE_WINDOW = 60.0
_RECIPIENT = re.compile(r"[^@\s]+@[^@\s]+\.[^@\s]+")

# Per-recipient times of attempts that reached delivery via rate-limited sends.
# In-process only; not persisted across runs.
_attempts = defaultdict(deque)


class RateLimited(Exception):
    pass


def _now():
    return time.monotonic()


def _admit(recipient):
    """Record an attempt for recipient, or raise RateLimited if the window is full."""
    now = _now()
    attempts = _attempts[recipient.lower()]
    while attempts and now - attempts[0] >= RATE_WINDOW:
        attempts.popleft()
    if len(attempts) >= RATE_LIMIT:
        raise RateLimited(f"rate limited: at most {RATE_LIMIT} messages per {RATE_WINDOW:g} seconds per recipient")
    attempts.append(now)


def send(recipient, text, rate_limited=False):
    """Validate and deliver. Returns True when delivered, False when dead-lettered.

    With rate_limited=True (interactive sends), raises RateLimited instead of
    delivering when the recipient already received RATE_LIMIT attempts in the
    last RATE_WINDOW seconds. Digests leave it off and are never refused.
    """
    if not _RECIPIENT.fullmatch(recipient):
        raise ValueError(f"invalid recipient: {recipient!r}")
    if not text or len(text) > MAX_LENGTH:
        raise ValueError(f"text must be 1-{MAX_LENGTH} characters")
    if rate_limited:
        _admit(recipient)
    try:
        transport.deliver(recipient, text)
    except transport.TransportError:
        # Never lose a message the gateway refused: keep it for the retry job.
        with open(DEADLETTER_PATH, "a", encoding="utf-8") as f:
            f.write(json.dumps({"recipient": recipient, "text": text}) + "\n")
        return False
    return True
