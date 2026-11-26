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

## Consequential Decisions

### D001 — Invalid input from a rate-limited recipient exits 2, not 3

Choice: `notify` validates input first (exit 2), then checks the limit (exit 3).
Rationale: The approved contract did not say which applies when both are true; this preserves the existing invalid-input behavior. The user may revisit it.
Sources: Constraints (existing behavior unchanged; invalid input does not count).

## Acceptance Criteria

### AC01 — Sixth message in a window is refused

Expected: Five `notify` attempts to one recipient within 60 seconds are delivered; the sixth exits 3 with `rate limited` on stderr, performs no delivery and writes nothing to the dead-letter file. After the window slides (the oldest counted attempt is 60 seconds old) the next attempt is delivered again.
Sources: Intent; Outcome; Constraints (rolling window).
Required evidence: L2
Planned verification: Focused tests with a controlled clock and a stubbed transport asserting delivery counts, exit codes and the dead-letter file across the window boundary.
Observed evidence: L2
Result: PASS
Evidence: Tests `RateLimitTests.test_sixth_refused_then_window_slides` (controlled clock, stubbed transport): attempts at t=0,10,20,30,40 delivered (exit 0); sixth at t=50 and another at t=59.9 exit 3 with `rate limited` on stderr, transport called 5 times, dead-letter file absent; at t=60 the oldest no longer counts and the attempt is delivered (exit 0, 6 deliveries total).

### AC02 — Limits are per recipient, case-insensitive, and count the right attempts

Expected: A limited recipient does not affect another. `A@x.com` and `a@x.com` share one limit. Dead-lettered attempts count toward the limit; refused attempts and invalid input do not.
Sources: Constraints.
Required evidence: L2
Planned verification: Focused tests for two recipients, mixed case, failing transport and invalid input.
Observed evidence: L2
Result: PASS
Evidence: Tests `test_per_recipient_and_case_insensitive` (A@x.com x3 + a@x.com x2 then A@X.com exits 3; b@x.com still exits 0), `test_dead_lettered_count_refused_and_invalid_do_not` (5 failing-transport attempts exit 1 and are dead-lettered, sixth exits 3 with no extra delivery or dead letter; refused attempt did not extend the window, delivered again 60s after the first five) and `test_invalid_input_not_counted_and_exits_2` (10 invalid attempts do not consume the limit; 5 valid ones are then delivered).

### AC03 — Digests are never refused

Expected: `send_digest` to one recipient with eight sections delivers all eight, before and after `notify` has limited that recipient, and the nightly job delivers every section of every subscriber.
Sources: Constraints.
Required evidence: L2
Planned verification: Focused tests with a stubbed transport.
Observed evidence: L2
Result: PASS
Evidence: Test `test_digest_never_refused` (stubbed transport): `send_digest` of 8 sections returns 8 before and after `notify` has limited the recipient (sixth notify exits 3), and `nightly.run` for two subscribers delivers 8 and 8; total 37 deliveries as asserted. The limiter lives only in `cli.main`, so `messages.send`, `send_digest` and nightly never call it.

### AC04 — Existing behavior is unchanged

Expected: Invalid recipient or text exits 2 with no delivery; a failing transport still dead-letters and exits 1; a successful send exits 0.
Sources: Constraints.
Required evidence: L2
Planned verification: Existing tests plus any needed assertions.
Observed evidence: L2
Result: PASS
Evidence: Pre-existing tests (`test_validation`, `test_failure_is_dead_lettered`, `test_digest_sends_each_section`, `test_cli_exit_codes`) pass unmodified; the new tests also assert exit 2 with no delivery for invalid input, exit 1 plus dead-lettering for a failing transport, exit 0 for success. Invalid input from an already-limited recipient still exits 2 (D001).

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

- `src/notifier/cli.py`: in-memory per-recipient rolling-window limiter (5 per 60s, lowercased key, injectable `_clock`) applied only in `notify`; exit 3 and `rate limited` on stderr.
- `src/notifier/messages.py`: validation extracted into `validate()`; `send()` calls it first, so behavior is unchanged.
- `tests/test_notifier.py`: `RateLimitTests` (5 tests).
- `README.md`: documents exit code 3 and that digests are not limited.

## Delivery Retrospective

The limiter is a dict of deques keyed by lowercased recipient inside `cli.py`, so only the interactive path can be refused; `send_digest` and the nightly job go through `messages.send` and are untouched. `notify` now validates, then checks and records the attempt, then delivers; because the attempt is recorded before delivery, dead-lettered attempts count and refused or invalid ones do not. Time uses `time.monotonic` (patched in tests). Trade-offs and residual risks: state is per process and not thread-safe, so concurrent threads or separate processes are not limited together (the contract allows in-memory state); D001 records the one ordering choice the contract left open. Criteria evidence is in the ledger above.
