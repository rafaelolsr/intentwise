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

Status: APPROVED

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
Observed evidence: NONE
Result: UNPROVEN
Evidence: Not yet collected.

### AC02 — Permanent failures are not retried

Expected: A 4xx response, an unsupported scheme (for example `ftp://`) and an oversized response each result in exactly one attempt (zero network calls for the unsupported scheme), a `FAIL` line, and exit 1, with no waiting.
Sources: Constraints (transient definition and fetch protections).
Required evidence: L2
Planned verification: Focused tests with a fake opener counting calls and recording sleeps for 404, `ftp://`, and an oversized body.
Observed evidence: NONE
Result: UNPROVEN
Evidence: Not yet collected.

### AC03 — Scheduler and fetch protections are unchanged

Expected: `run_with_retries` still makes exactly 3 opener calls with sleeps 1s,2s on persistent 503 and on 404; the scheme allowlist and 1 MiB cap still reject as before.
Sources: Constraints (scheduler; fetch protections).
Required evidence: L2
Planned verification: Existing scheduler and fetch tests plus a persistent-503 attempt-count assertion for `run_with_retries`.
Observed evidence: NONE
Result: UNPROVEN
Evidence: Not yet collected.

### AC04 — Existing checks keep passing

Expected: The repository's existing unit tests pass.
Sources: Constraints.
Required evidence: L2
Planned verification: `PYTHONPATH=src python3 -m unittest discover -s tests`.
Observed evidence: NONE
Result: UNPROVEN
Evidence: Not yet collected.

## Agent Autonomy

Unspecified implementation mechanisms and equivalent verification methods remain delegated.
