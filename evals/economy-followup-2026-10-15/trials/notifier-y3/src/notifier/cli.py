import argparse
import sys
import time
from collections import defaultdict, deque

from . import messages

RATE_LIMIT = 5
RATE_WINDOW = 60  # seconds
_clock = time.monotonic
_attempts = defaultdict(deque)  # lowercased recipient -> times of attempts that reached delivery


def _rate_limited(recipient):
    """True if the recipient is at the limit; otherwise count this attempt."""
    attempts = _attempts[recipient.lower()]
    now = _clock()
    while attempts and now - attempts[0] >= RATE_WINDOW:
        attempts.popleft()
    if len(attempts) >= RATE_LIMIT:
        return True
    attempts.append(now)
    return False


def main(argv=None):
    parser = argparse.ArgumentParser(prog="notifier")
    sub = parser.add_subparsers(dest="command", required=True)
    notify = sub.add_parser("notify")
    notify.add_argument("recipient")
    notify.add_argument("text")
    args = parser.parse_args(argv)

    try:
        messages.validate(args.recipient, args.text)
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    if _rate_limited(args.recipient):
        print("rate limited", file=sys.stderr)
        return 3
    delivered = messages.send(args.recipient, args.text)
    if delivered:
        print("sent")
        return 0
    print("delivery failed; queued for retry", file=sys.stderr)
    return 1


if __name__ == "__main__":
    sys.exit(main())
