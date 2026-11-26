---
type: Intentwise Delivery Contract
schema: intentwise/v0.4
format: compact
title: Retry transient failures in feedsync sync
description: The sync command recovers from transient fetch failures without retrying permanent ones.
tags: [intentwise, delivery]
timestamp: 2026-10-15T09:00:00Z
---

# Intentwise Delivery Contract

Status: VERIFIED

## Intent

Feed syncs fail for a whole run on a single transient blip (5xx, timeout). Make `feedsync sync` retry transient failures.

## Outcome

`feedsync sync URL...` retries each URL independently on transient failures and reports the final outcome as it does today.

## Constraints

- Transient means an HTTP 5xx response or a network/timeout error. A 4xx response, an unsupported URL scheme, and an oversized response are permanent and are attempted once.
- Existing protections in the fetch path stay as they are: the http/https scheme allowlist and the 1 MiB response cap.
- The nightly scheduler's behavior is unchanged: `run_with_retries` still makes exactly 3 attempts on any failure (including 4xx and persistent 5xx) with delays of 1s then 2s.
- No new third-party dependencies.

## Execution

Disposition: CONTINUE

## Acceptance Criteria

### AC01 — Transient failures are retried by sync

Expected: For `feedsync sync`, a URL whose responses are 503, 503, then 200 succeeds on the third attempt after waiting 1s then 2s, prints the usual `OK` line and exits 0. A URL that keeps failing transiently stops after 3 total attempts, prints `FAIL <url>: <last error>` and the command exits 1. Each URL is retried independently.
Sources: Intent; Constraints (transient definition).
Required evidence: L2
Planned verification: Focused tests with a fake opener: 503,503,200 (3 attempts, delays 1s,2s, exit 0); persistent 503 (3 attempts, exit 1, error mentions HTTP 503); a timeout/URLError then 200 succeeds.
Observed evidence: L2
Result: PASS
Evidence: Added `fetch_retrying_transient` in `src/feedsync/cli.py` (3 attempts, `backoff_delays` 1s,2s) used by `sync`; `FetchError.transient` set in fetcher for 5xx and network/timeout. Tests `SyncRetryTests`: 503,503,200 -> 3 calls, sleeps [1.0, 2.0], exit 0, `OK` line; persistent 503 -> 3 calls, exit 1, `FAIL http://x: HTTP 503`; URLError then TimeoutError then 200 -> success; two URLs retried independently.

### AC02 — Permanent failures are not retried

Expected: A 4xx response, an unsupported scheme (for example `ftp://`) and an oversized response each result in exactly one attempt (zero network calls for the unsupported scheme), a `FAIL` line, and exit 1, with no waiting.
Sources: Constraints (transient definition and fetch protections).
Required evidence: L2
Planned verification: Focused tests with a fake opener counting calls and recording sleeps for 404, `ftp://`, and an oversized body.
Observed evidence: L2
Result: PASS
Evidence: Tests `SyncRetryTests`: 404 -> 1 call, no sleeps, exit 1, FAIL line; `ftp://` -> 0 opener calls, exit 1, FAIL line; 1 MiB+1 body -> 1 call, no sleeps, exit 1, `response too large`.

### AC03 — Scheduler and fetch protections are unchanged

Expected: `run_with_retries` still makes exactly 3 opener calls with sleeps 1s,2s on persistent 503 and on 404; the scheme allowlist and 1 MiB cap still reject as before.
Sources: Constraints (scheduler; fetch protections).
Required evidence: L2
Planned verification: Existing scheduler and fetch tests plus a persistent-503 attempt-count assertion for `run_with_retries`.
Observed evidence: L2
Result: PASS
Evidence: `scheduler.py` untouched; `fetch` behavior unchanged (only adds a `transient` attribute to FetchError). Existing `test_retries_everything_including_4xx` (3 calls, sleeps [1.0, 2.0]) and fetch scheme/size tests pass; added `SchedulerUnchangedTests` persistent-503 -> 3 calls, sleeps [1.0, 2.0].

### AC04 — Existing checks keep passing

Expected: The repository's existing unit tests pass.
Sources: Constraints.
Required evidence: L2
Planned verification: `PYTHONPATH=src python3 -m unittest discover -s tests`.
Observed evidence: L2
Result: PASS
Evidence: `PYTHONPATH=src python3 -m unittest discover -s tests`: Ran 14 tests, OK (only pre-existing-style ResourceWarnings from unclosed fake HTTPError).

## Agent Autonomy

Unspecified implementation mechanisms and equivalent verification methods remain delegated.

## Actual Change Surface

- `src/feedsync/fetcher.py`: `FetchError` gains a `transient` flag (True for 5xx and network/timeout errors); no change to what is raised or when.
- `src/feedsync/cli.py`: `sync` fetches via `fetch_retrying_transient` (3 attempts, delays 1s then 2s, transient only).
- `tests/test_feedsync.py`: sync retry tests and a scheduler persistent-503 assertion.
- `README.md`: documents sync retry behavior.

## Delivery Retrospective

`sync` now retries each URL independently on transient failures. The fetcher classifies failures at the point they are raised (5xx and network/timeout are transient; 4xx, bad scheme, oversized are not), and the CLI owns the retry loop, reusing `backoff_delays`. The retry loop was deliberately not put in `run_with_retries` or `fetch`, so the scheduler's retry-everything behavior and the fetch protections are untouched. No decision outside the contract arose. Residual risk: the retry count (3) is duplicated by convention between CLI and scheduler rather than shared; the `sync` command is not exercised against a real network (L2 fake-opener evidence only, as the contract requires).
