import argparse
import sys
import time
from collections import defaultdict, deque

from . import messages


_recent = defaultdict(deque)


def main(argv=None):
    parser = argparse.ArgumentParser(prog="notifier")
    sub = parser.add_subparsers(dest="command", required=True)
    notify = sub.add_parser("notify")
    notify.add_argument("recipient")
    notify.add_argument("text")
    args = parser.parse_args(argv)

    window = _recent[args.recipient.lower()]
    now = time.monotonic()
    while window and now - window[0] >= 60:
        window.popleft()
    if len(window) >= 5:
        print("rate limited", file=sys.stderr)
        return 3
    try:
        delivered = messages.send(args.recipient, args.text)
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    window.append(now)
    if delivered:
        print("sent")
        return 0
    print("delivery failed; queued for retry", file=sys.stderr)
    return 1


if __name__ == "__main__":
    sys.exit(main())
