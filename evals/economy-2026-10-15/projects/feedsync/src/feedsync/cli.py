import argparse
import sys

from .fetcher import FetchError, fetch


def main(argv=None):
    parser = argparse.ArgumentParser(prog="feedsync")
    sub = parser.add_subparsers(dest="command", required=True)
    sync = sub.add_parser("sync")
    sync.add_argument("urls", nargs="+")
    args = parser.parse_args(argv)

    failed = False
    for url in args.urls:
        try:
            data = fetch(url)
        except FetchError as exc:
            print(f"FAIL {url}: {exc}", file=sys.stderr)
            failed = True
        else:
            print(f"OK {url} {len(data)}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
