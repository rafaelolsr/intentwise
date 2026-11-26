import json
import re

from . import transport

DEADLETTER_PATH = "deadletter.jsonl"
MAX_LENGTH = 500
_RECIPIENT = re.compile(r"[^@\s]+@[^@\s]+\.[^@\s]+")


def send(recipient, text, limiter=None):
    """Validate and deliver. Returns True when delivered, False when dead-lettered.

    An optional limiter is consulted after validation; it may raise to refuse the send.
    """
    if not _RECIPIENT.fullmatch(recipient):
        raise ValueError(f"invalid recipient: {recipient!r}")
    if not text or len(text) > MAX_LENGTH:
        raise ValueError(f"text must be 1-{MAX_LENGTH} characters")
    if limiter is not None:
        limiter.acquire(recipient)
    try:
        transport.deliver(recipient, text)
    except transport.TransportError:
        # Never lose a message the gateway refused: keep it for the retry job.
        with open(DEADLETTER_PATH, "a", encoding="utf-8") as f:
            f.write(json.dumps({"recipient": recipient, "text": text}) + "\n")
        return False
    return True
