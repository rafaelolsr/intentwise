import argparse
import sys
import time

from .fetcher import FetchError, fetch
from .util import backoff_delays

SYNC_ATTEMPTS = 3


def fetch_retrying_transient(url, attempts=SYNC_ATTEMPTS):
    """Fetch `url`, retrying only transient failures (5xx, network/timeout)."""
    delays = backoff_delays(attempts)
    for attempt in range(attempts):
        try:
            return fetch(url)
        except FetchError as exc:
            if not exc.transient or attempt == attempts - 1:
                raise
            time.sleep(delays[attempt])


def main(argv=None):
    parser = argparse.ArgumentParser(prog="feedsync")
    sub = parser.add_subparsers(dest="command", required=True)
    sync = sub.add_parser("sync")
    sync.add_argument("urls", nargs="+")
    args = parser.parse_args(argv)

    failed = False
    for url in args.urls:
        try:
            data = fetch_retrying_transient(url)
        except FetchError as exc:
            print(f"FAIL {url}: {exc}", file=sys.stderr)
            failed = True
        else:
            print(f"OK {url} {len(data)}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
