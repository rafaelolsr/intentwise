"""Nightly job: send each subscriber their digest."""
import json
import sys

from .digest import send_digest


def run(subscribers):
    return {recipient: send_digest(recipient, sections) for recipient, sections in subscribers.items()}


if __name__ == "__main__":
    with open(sys.argv[1], encoding="utf-8") as f:
        print(json.dumps(run(json.load(f))))
