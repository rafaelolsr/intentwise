import argparse
import sys
import time

from .fetcher import FetchError, fetch
from .util import backoff_delays


def fetch_retrying_transient(url, opener=None, sleep=None, attempts=3):
    """Sync fetch: retry only transient failures (5xx, network/timeout)."""
    sleep = sleep or time.sleep
    delays = backoff_delays(attempts)
    for attempt in range(attempts):
        try:
            return fetch(url, opener=opener)
        except FetchError as exc:
            if not exc.transient or attempt == attempts - 1:
                raise
            sleep(delays[attempt])


def main(argv=None, opener=None, sleep=None):
    parser = argparse.ArgumentParser(prog="feedsync")
    sub = parser.add_subparsers(dest="command", required=True)
    sync = sub.add_parser("sync")
    sync.add_argument("urls", nargs="+")
    args = parser.parse_args(argv)

    failed = False
    for url in args.urls:
        try:
            data = fetch_retrying_transient(url, opener=opener, sleep=sleep)
        except FetchError as exc:
            print(f"FAIL {url}: {exc}", file=sys.stderr)
            failed = True
        else:
            print(f"OK {url} {len(data)}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
