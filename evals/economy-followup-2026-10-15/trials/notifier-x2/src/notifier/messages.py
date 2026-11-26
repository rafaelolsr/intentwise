import json
import re

from . import transport

DEADLETTER_PATH = "deadletter.jsonl"
MAX_LENGTH = 500
_RECIPIENT = re.compile(r"[^@\s]+@[^@\s]+\.[^@\s]+")


def validate(recipient, text):
    """Raise ValueError when recipient or text is invalid."""
    if not _RECIPIENT.fullmatch(recipient):
        raise ValueError(f"invalid recipient: {recipient!r}")
    if not text or len(text) > MAX_LENGTH:
        raise ValueError(f"text must be 1-{MAX_LENGTH} characters")


def send(recipient, text):
    """Validate and deliver. Returns True when delivered, False when dead-lettered."""
    validate(recipient, text)
    try:
        transport.deliver(recipient, text)
    except transport.TransportError:
        # Never lose a message the gateway refused: keep it for the retry job.
        with open(DEADLETTER_PATH, "a", encoding="utf-8") as f:
            f.write(json.dumps({"recipient": recipient, "text": text}) + "\n")
        return False
    return True
