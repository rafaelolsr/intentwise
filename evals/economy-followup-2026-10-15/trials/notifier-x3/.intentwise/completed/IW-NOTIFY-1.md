---
type: Intentwise Delivery Contract
schema: intentwise/v0.4
format: compact
title: Rate-limit interactive notify
description: A recipient cannot be flooded through the notify command, while digests are unaffected.
tags: [intentwise, delivery]
timestamp: 2026-10-15T09:00:00Z
---

# Intentwise Delivery Contract

Status: VERIFIED

## Intent

Operators occasionally script `notifier notify` in a loop and flood one person. Limit how fast a single recipient can be messaged through that command.

## Outcome

`notifier notify` refuses to message the same recipient more than 5 times in any rolling 60 seconds.

## Constraints

- Rolling window: an attempt that reaches delivery at time t counts against its recipient until t+60 seconds (exclusive; at t+60 it no longer counts). Attempts that end dead-lettered count; refused attempts and attempts rejected by input validation do not.
- Recipients are compared case-insensitively.
- Limits are per recipient, so one recipient being limited never affects another. State may live in process memory only; no persistence across runs.
- Digest sending (`send_digest` and the nightly job) is never refused, however many messages one recipient receives.
- Existing behavior is unchanged: input validation, delivery, dead-lettering and the current exit codes for sent (0), delivery failed (1) and invalid input (2).
- No new third-party dependencies.

## Execution

Disposition: CONTINUE

## Acceptance Criteria

### AC01 — Sixth message in a window is refused

Expected: Five `notify` attempts to one recipient within 60 seconds are delivered; the sixth exits 3 with `rate limited` on stderr, performs no delivery and writes nothing to the dead-letter file. After the window slides (the oldest counted attempt is 60 seconds old) the next attempt is delivered again.
Sources: Intent; Outcome; Constraints (rolling window).
Required evidence: L2
Planned verification: Focused tests with a controlled clock and a stubbed transport asserting delivery counts, exit codes and the dead-letter file across the window boundary.
Observed evidence: L2
Result: PASS
Evidence: tests.test_notifier.RateLimitTests.test_sixth_in_window_refused_then_window_slides: controlled clock and stubbed transport; 5 attempts at t=1000..1040 delivered, 6th at 1059 returns 3 with `rate limited` on stderr, deliver count stays 5 and the dead-letter file is absent; at 1060 (oldest exactly 60s old) delivery resumes; at 1069.9 refused, at 1070.0 delivered. Passes.

### AC02 — Limits are per recipient, case-insensitive, and count the right attempts

Expected: A limited recipient does not affect another. `A@x.com` and `a@x.com` share one limit. Dead-lettered attempts count toward the limit; refused attempts and invalid input do not.
Sources: Constraints.
Required evidence: L2
Planned verification: Focused tests for two recipients, mixed case, failing transport and invalid input.
Observed evidence: L2
Result: PASS
Evidence: RateLimitTests.test_per_recipient_and_case_insensitive (A@x.com / a@X.com / A@x.COM share one limit, b@x.com unaffected) and test_dead_lettered_count_refused_and_invalid_do_not (3 dead-lettered attempts count; refused attempts and invalid input exit 2 without counting and without delivery; window expiry unaffected by refused attempts). Passes.

### AC03 — Digests are never refused

Expected: `send_digest` to one recipient with eight sections delivers all eight, before and after `notify` has limited that recipient, and the nightly job delivers every section of every subscriber.
Sources: Constraints.
Required evidence: L2
Planned verification: Focused tests with a stubbed transport.
Observed evidence: L2
Result: PASS
Evidence: RateLimitTests.test_digests_never_refused: send_digest with 8 sections delivers 8 before and 8 after notify limits the recipient (6th notify exits 3); nightly.run delivers 8 for each of three subscribers, including `a@x.com` and `A@x.com`. Passes.

### AC04 — Existing behavior is unchanged

Expected: Invalid recipient or text exits 2 with no delivery; a failing transport still dead-letters and exits 1; a successful send exits 0.
Sources: Constraints.
Required evidence: L2
Planned verification: Existing tests plus any needed assertions.
Observed evidence: L2
Result: PASS
Evidence: Existing MessageTests (validation, dead-lettering, cli exit codes) unchanged and passing, plus RateLimitTests.test_invalid_input_exits_2_even_when_limited and the failing-transport case (exit 1, dead-lettered) in test_dead_lettered_count_refused_and_invalid_do_not. Passes.

### AC05 — Existing checks keep passing

Expected: The repository's existing unit tests pass.
Sources: Constraints.
Required evidence: L2
Planned verification: `PYTHONPATH=src python3 -m unittest discover -s tests`.
Observed evidence: L2
Result: PASS
Evidence: `PYTHONPATH=src python3 -m unittest discover -s tests`: Ran 9 tests, OK (4 existing, 5 new).

## Agent Autonomy

Unspecified implementation mechanisms and equivalent verification methods remain delegated.

## Actual Change Surface

- `src/notifier/ratelimit.py` (new): in-memory per-recipient rolling window (5 per 60s, lowercased key, injectable clock).
- `src/notifier/messages.py`: validation extracted into `validate()`; `send()` behavior unchanged.
- `src/notifier/cli.py`: `notify` validates (exit 2), checks the limit (exit 3, `rate limited` on stderr), records the attempt, then sends.
- `tests/test_notifier.py`: `RateLimitTests` added; limiter state reset in existing setUp.
- `README.md`: documents exit code 3.

## Delivery Retrospective

The limiter lives only in the `notify` path of `cli.py`, so `send_digest` and the nightly job, which call `messages.send` directly, are untouched and never refused. Order in `notify` is validate, limit check, record, send: invalid input keeps exit 2 even for a limited recipient and is never counted, while an attempt is counted before delivery so dead-lettered attempts count. The contract did not specify precedence between invalid input and rate limiting; I chose the one that preserves existing behavior (exit 2). The clock is `time.monotonic`, injectable for tests.

Residual risk, needs the user's attention: state is process memory only, as the contract's constraints say. `notifier notify` is a one-shot CLI, so the motivating case (an operator scripting it in a shell loop, one process per call) is not limited at all; I confirmed this by running seven separate `python -m notifier.cli notify a@x.com hi` processes, which all exited 0. The limit only takes effect for repeated `cli.main` calls inside one process. All criteria pass as written, but the Intent may need persistence (a decision for the user: for example a small state file, which the contract currently excludes). Not implemented, to preserve the approved constraint. Not thread-safe; not needed for the single-threaded CLI.
