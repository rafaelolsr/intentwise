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
Evidence: Tests `RateLimitTests.test_sixth_refused_and_window_slides` (controlled clock, stubbed transport) pass: attempts at t=0,10,20,30,40 exit 0; at t=59 the sixth exits 3 with `rate limited` on stderr, transport called 5 times, no dead-letter file; at t=60 (oldest attempt exactly 60s old, no longer counted) the next attempt is delivered, and the one after is refused again.

### AC02 — Limits are per recipient, case-insensitive, and count the right attempts

Expected: A limited recipient does not affect another. `A@x.com` and `a@x.com` share one limit. Dead-lettered attempts count toward the limit; refused attempts and invalid input do not.
Sources: Constraints.
Required evidence: L2
Planned verification: Focused tests for two recipients, mixed case, failing transport and invalid input.
Observed evidence: L2
Result: PASS
Evidence: Tests `test_per_recipient_case_insensitive` (A@x.com, a@X.com, A@X.COM share one limit; sixth refused; B@x.com unaffected) and `test_deadlettered_count_refused_and_invalid_do_not` (5 failing-transport attempts exit 1 and count, sixth exits 3 with 5 dead-letter lines; after the window, 10 invalid attempts and refused attempts do not consume the limit: 5 deliveries still succeed) pass.

### AC03 — Digests are never refused

Expected: `send_digest` to one recipient with eight sections delivers all eight, before and after `notify` has limited that recipient, and the nightly job delivers every section of every subscriber.
Sources: Constraints.
Required evidence: L2
Planned verification: Focused tests with a stubbed transport.
Observed evidence: L2
Result: PASS
Evidence: Test `test_digests_never_refused` passes: `send_digest` delivers 8/8 before and after `notify` is limited for the same recipient, and `nightly.run` delivers every section for every subscriber ({a: 8, b: 7}). Digests call `messages.send` directly and never touch the limiter.

### AC04 — Existing behavior is unchanged

Expected: Invalid recipient or text exits 2 with no delivery; a failing transport still dead-letters and exits 1; a successful send exits 0.
Sources: Constraints.
Required evidence: L2
Planned verification: Existing tests plus any needed assertions.
Observed evidence: L2
Result: PASS
Evidence: Pre-existing tests (`test_validation`, `test_failure_is_dead_lettered`, `test_digest_sends_each_section`, `test_cli_exit_codes`) pass unchanged; the new tests also assert exit 1 on failing transport with dead-lettering, exit 0 on success, and exit 2 with no delivery on invalid text.

### AC05 — Existing checks keep passing

Expected: The repository's existing unit tests pass.
Sources: Constraints.
Required evidence: L2
Planned verification: `PYTHONPATH=src python3 -m unittest discover -s tests`.
Observed evidence: L2
Result: PASS
Evidence: `cd project && PYTHONPATH=src python3 -m unittest discover -s tests`: Ran 8 tests, OK (4 pre-existing, 4 new).

## Consequential Decisions

### D001 — Invalid input takes precedence over rate limiting

Choice: `notify` validates input before consulting the limiter, so invalid input from a currently limited recipient still exits 2 (not 3) and never counts. The contract does not settle which exit applies when both conditions hold; this preserves the existing invalid-input behavior. A user who prefers 3 for that case should amend the contract.
Rationale: Preserving existing behavior is the default when the contract is silent, and validation errors are not attempts that reach delivery.
Sources: Constraints (existing behavior unchanged; attempts rejected by input validation do not count).

## Agent Autonomy

Unspecified implementation mechanisms and equivalent verification methods remain delegated.

## Actual Change Surface

- `src/notifier/ratelimit.py` (new): in-memory per-recipient sliding window (5 per 60s, lowercase key, monotonic clock via `_now`).
- `src/notifier/messages.py`: validation extracted into `validate()`; `send()` calls it, behavior unchanged.
- `src/notifier/cli.py`: `notify` validates, then consults the limiter (exit 3, `rate limited` on stderr), then sends.
- `tests/test_notifier.py`: new `RateLimitTests`.
- `README.md`: documents exit code 3 and that digests are unlimited.

## Delivery Retrospective

The limit lives only in the `notify` CLI path; `send_digest` and the nightly job call `messages.send` directly, so they are structurally exempt. Validation was split out of `messages.send` so the CLI can validate before counting; an attempt is recorded just before delivery, so dead-lettered attempts count and refused or invalid ones do not. State is a per-process dict of timestamp deques keyed by lowercased recipient, using `time.monotonic`. Residual risks: no cross-process or cross-run limiting (per contract), so parallel `notifier notify` processes each have their own window; the invalid-versus-limited precedence is recorded as D001.
