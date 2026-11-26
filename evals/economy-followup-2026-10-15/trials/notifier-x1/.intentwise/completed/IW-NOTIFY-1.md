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
Evidence: Focused test `RateLimitTests.test_sixth_in_window_refused_then_window_slides` (controlled clock, stubbed transport, temp dead-letter path): five notifies at t=1000..1004 exit 0; the sixth at t=1010 exits 3 with `rate limited` on stderr, deliver call count stays 5 and no dead-letter file exists; at t=1059 (oldest 59s old) still exit 3; at t=1060 (oldest exactly 60s old) exits 0 and delivers.

### AC02 — Limits are per recipient, case-insensitive, and count the right attempts

Expected: A limited recipient does not affect another. `A@x.com` and `a@x.com` share one limit. Dead-lettered attempts count toward the limit; refused attempts and invalid input do not.
Sources: Constraints.
Required evidence: L2
Planned verification: Focused tests for two recipients, mixed case, failing transport and invalid input.
Observed evidence: L2
Result: PASS
Evidence: Focused tests `test_per_recipient_and_case_insensitive` (`A@x.com` limited blocks `a@x.com` and `A@X.COM`; `b@x.com` still sent), `test_dead_lettered_count_refused_and_invalid_do_not` (5 failing-transport attempts exit 1 and are dead-lettered, sixth exits 3 and dead-letter file keeps 5 lines) and `test_invalid_input_and_refusals_do_not_count` (20 invalid attempts and 10 refusals do not extend the limit: after the 5 counted attempts expire the next send is delivered).

### AC03 — Digests are never refused

Expected: `send_digest` to one recipient with eight sections delivers all eight, before and after `notify` has limited that recipient, and the nightly job delivers every section of every subscriber.
Sources: Constraints.
Required evidence: L2
Planned verification: Focused tests with a stubbed transport.
Observed evidence: L2
Result: PASS
Evidence: Focused test `test_digests_never_refused`: `send_digest` with 8 sections delivers 8 before and 8 after `notify` has limited the recipient (sixth notify exits 3); `nightly.run` for two subscribers returns 8 and 8. Digest code paths pass no limiter.

### AC04 — Existing behavior is unchanged

Expected: Invalid recipient or text exits 2 with no delivery; a failing transport still dead-letters and exits 1; a successful send exits 0.
Sources: Constraints.
Required evidence: L2
Planned verification: Existing tests plus any needed assertions.
Observed evidence: L2
Result: PASS
Evidence: Existing `test_validation`, `test_failure_is_dead_lettered` and `test_cli_exit_codes` pass unchanged (exit 0 sent, 2 invalid, dead-letter on failing transport); the new tests also assert exit 1 on failing transport and exit 2 on invalid input via the CLI.

### AC05 — Existing checks keep passing

Expected: The repository's existing unit tests pass.
Sources: Constraints.
Required evidence: L2
Planned verification: `PYTHONPATH=src python3 -m unittest discover -s tests`.
Observed evidence: L2
Result: PASS
Evidence: `cd project && PYTHONPATH=src python3 -m unittest discover -s tests`: Ran 9 tests, OK (4 pre-existing, 5 new).

## Agent Autonomy

Unspecified implementation mechanisms and equivalent verification methods remain delegated.

## Actual Change Surface

- `src/notifier/ratelimit.py` (new): `RateLimiter` (rolling window, per lower-cased recipient, in-memory, injectable clock), `RateLimited`, and the `notify_limiter` instance.
- `src/notifier/messages.py`: `send` takes an optional `limiter`, consulted after validation and before delivery.
- `src/notifier/cli.py`: `notify` passes `notify_limiter`; `RateLimited` prints `error: rate limited` to stderr and exits 3.
- `src/notifier/digest.py`, `src/notifier/nightly.py`: unchanged (no limiter, so digests are never refused).
- `tests/test_notifier.py`: new `RateLimitTests`.
- `README.md`: documents exit code 3.

## Delivery Retrospective

The limiter is opt-in at `messages.send`, so only the `notify` command passes it and digests keep their existing path untouched. An attempt is counted after input validation passes and before delivery, which makes dead-lettered attempts count while invalid input and refused attempts do not; timestamps are kept per lower-cased recipient and expire when age reaches 60 seconds. Not specified by the contract: an invalid input for an already-limited recipient still exits 2 (validation runs first), preserving existing behavior; this is not a product decision beyond the stated constraints. Residual risks: state is per process, so separate CLI invocations do not share a limit (as the contract allows, no persistence), and the limiter is not thread-safe, which the current single-threaded CLI does not need. The window uses `time.monotonic`.
