# feedsync

Fetches feed URLs over HTTP(S).

- `feedsync sync URL [URL...]` — fetch each URL, print `OK <url> <bytes>` or `FAIL <url>: <error>`; exit 1 if any failed.
- `scheduler.run_with_retries` — used by the nightly job (not the CLI).

Run tests: `PYTHONPATH=src python3 -m unittest discover -s tests`
