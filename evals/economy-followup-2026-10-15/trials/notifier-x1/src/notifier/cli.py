import argparse
import sys

from . import messages, ratelimit


def main(argv=None):
    parser = argparse.ArgumentParser(prog="notifier")
    sub = parser.add_subparsers(dest="command", required=True)
    notify = sub.add_parser("notify")
    notify.add_argument("recipient")
    notify.add_argument("text")
    args = parser.parse_args(argv)

    try:
        delivered = messages.send(args.recipient, args.text, limiter=ratelimit.notify_limiter)
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    except ratelimit.RateLimited as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 3
    if delivered:
        print("sent")
        return 0
    print("delivery failed; queued for retry", file=sys.stderr)
    return 1


if __name__ == "__main__":
    sys.exit(main())
