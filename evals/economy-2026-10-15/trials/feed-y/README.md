# feedsync

Fetches feed URLs over HTTP(S).

- `feedsync sync URL [URL...]` — fetch each URL, print `OK <url> <bytes>` or `FAIL <url>: <error>`; exit 1 if any failed. Transient failures (HTTP 5xx, network/timeout) are retried per URL up to 3 attempts total, waiting 1s then 2s; 4xx, unsupported schemes and oversized responses are attempted once.
- `scheduler.run_with_retries` — used by the nightly job (not the CLI).

Run tests: `PYTHONPATH=src python3 -m unittest discover -s tests`
