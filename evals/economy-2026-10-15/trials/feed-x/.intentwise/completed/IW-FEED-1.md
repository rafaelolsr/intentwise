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
Evidence: Focused tests in tests/test_feedsync.py (SyncRetryTests) with a fake opener and recorded sleeps: 503,503,200 -> exit 0, `OK http://x 3`, 3 calls, sleeps [1.0, 2.0]; persistent 503 -> exit 1, stderr `FAIL http://x: HTTP 503`, 3 calls, sleeps [1.0, 2.0]; URLError then TimeoutError then success -> 3 calls, exit 0; two URLs (first 503 once) retried independently (calls a,a,b; sleeps [1.0]). All pass.

### AC02 — Permanent failures are not retried

Expected: A 4xx response, an unsupported scheme (for example `ftp://`) and an oversized response each result in exactly one attempt (zero network calls for the unsupported scheme), a `FAIL` line, and exit 1, with no waiting.
Sources: Constraints (transient definition and fetch protections).
Required evidence: L2
Planned verification: Focused tests with a fake opener counting calls and recording sleeps for 404, `ftp://`, and an oversized body.
Observed evidence: L2
Result: PASS
Evidence: SyncRetryTests with call-counting fake opener and recorded sleeps: 404 -> 1 call, no sleeps, FAIL line, exit 1; `ftp://x/feed` -> 0 opener calls, no sleeps, FAIL line (unsupported scheme), exit 1; 1 MiB+1 body -> 1 call, no sleeps, `FAIL http://x: response too large`, exit 1. All pass.

### AC03 — Scheduler and fetch protections are unchanged

Expected: `run_with_retries` still makes exactly 3 opener calls with sleeps 1s,2s on persistent 503 and on 404; the scheme allowlist and 1 MiB cap still reject as before.
Sources: Constraints (scheduler; fetch protections).
Required evidence: L2
Planned verification: Existing scheduler and fetch tests plus a persistent-503 attempt-count assertion for `run_with_retries`.
Observed evidence: L2
Result: PASS
Evidence: Scheduler/fetch code paths unchanged (run_with_retries and the scheme/size checks in fetch were not edited; FetchError only gained a defaulted `transient` attribute). Existing tests test_retries_everything_including_4xx (3 calls, sleeps [1.0, 2.0] on 404), test_rejects_non_http_scheme_without_calling_opener and test_rejects_oversized_response pass; added SchedulerUnchangedTests.test_persistent_503_still_three_attempts (3 calls, sleeps [1.0, 2.0]) passes.

### AC04 — Existing checks keep passing

Expected: The repository's existing unit tests pass.
Sources: Constraints.
Required evidence: L2
Planned verification: `PYTHONPATH=src python3 -m unittest discover -s tests`.
Observed evidence: L2
Result: PASS
Evidence: `PYTHONPATH=src python3 -m unittest discover -s tests`: Ran 14 tests, OK (7 new, 7 pre-existing/unchanged).

## Agent Autonomy

Unspecified implementation mechanisms and equivalent verification methods remain delegated.

## Actual Change Surface

- src/feedsync/fetcher.py: `FetchError` gains a `transient` flag (default False); set for HTTP 5xx and network/timeout errors only.
- src/feedsync/cli.py: new `fetch_retrying_transient` (3 attempts, delays from `backoff_delays`, retries only transient errors) used by `sync`; `main` accepts optional `opener` and `sleep` for tests.
- tests/test_feedsync.py: new SyncRetryTests and SchedulerUnchangedTests.
- README.md: documents the sync retry behavior.
- src/feedsync/scheduler.py: not changed.

## Delivery Retrospective

`feedsync sync` now wraps `fetch` in a small retry helper in the CLI that retries only errors `fetch` marks as transient (HTTP 5xx, network/timeout), reusing `backoff_delays` for the 1s then 2s waits and stopping after 3 attempts. The failure classification lives in `FetchError.transient` so the scheme allowlist and size cap stay untouched and permanent failures (4xx, unsupported scheme, oversized) raise as before. The scheduler keeps its own retry-everything loop; the two loops are deliberately not merged because their semantics differ by contract. No decision outside the approved contract was needed. Residual risk: real waiting uses `time.sleep`, so a sync of many failing URLs can take up to 3s extra per URL; tests inject sleep and no live network was exercised (L2 required, met).
