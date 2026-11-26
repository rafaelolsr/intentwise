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
Evidence: Ran `RateLimitTests.test_sixth_in_window_refused_then_window_slides` (controlled clock via patched `messages._now`, stubbed `transport.deliver`): five notifies at t=0..40 exit 0 with 5 deliveries; the sixth exits 3 with `rate limited` on stderr, deliveries stay 5, dead-letter file absent; at t=59.9 still refused; at t=60.0 (oldest exactly 60s old) delivered again (6 deliveries).

### AC02 — Limits are per recipient, case-insensitive, and count the right attempts

Expected: A limited recipient does not affect another. `A@x.com` and `a@x.com` share one limit. Dead-lettered attempts count toward the limit; refused attempts and invalid input do not.
Sources: Constraints.
Required evidence: L2
Planned verification: Focused tests for two recipients, mixed case, failing transport and invalid input.
Observed evidence: L2
Result: PASS
Evidence: Ran `test_limit_is_per_recipient_and_case_insensitive` (3x `A@x.com` + 2x `a@X.com` then `a@x.com` exits 3, `b@x.com` exits 0) and `test_dead_lettered_attempts_count_refused_and_invalid_do_not` (failing transport: 3 dead-lettered, 2 invalid inputs exit 2 and are not counted, 2 more dead-lettered, sixth valid attempt exits 3 and writes no dead-letter line: 5 lines total; after 60s the next attempt is processed, so refused attempts did not extend the window).

### AC03 — Digests are never refused

Expected: `send_digest` to one recipient with eight sections delivers all eight, before and after `notify` has limited that recipient, and the nightly job delivers every section of every subscriber.
Sources: Constraints.
Required evidence: L2
Planned verification: Focused tests with a stubbed transport.
Observed evidence: L2
Result: PASS
Evidence: Ran `test_digests_are_never_refused` (8 sections delivered before and after `notify` limits the recipient; 21 total deliveries) and `test_nightly_delivers_every_section` (nightly.run returns {a: 8, b: 2} after a@x.com was limited by notify). Digest path calls `messages.send` without `rate_limited`, so it never consults or records limiter state.

### AC04 — Existing behavior is unchanged

Expected: Invalid recipient or text exits 2 with no delivery; a failing transport still dead-letters and exits 1; a successful send exits 0.
Sources: Constraints.
Required evidence: L2
Planned verification: Existing tests plus any needed assertions.
Observed evidence: L2
Result: PASS
Evidence: Existing tests `test_validation`, `test_failure_is_dead_lettered`, `test_cli_exit_codes` pass unchanged (exit 0 sent, 2 invalid, no delivery on invalid; dead-letter on failing transport); `RateLimitTests` additionally assert exit 1 on failing transport and exit 2 on invalid text.

### AC05 — Existing checks keep passing

Expected: The repository's existing unit tests pass.
Sources: Constraints.
Required evidence: L2
Planned verification: `PYTHONPATH=src python3 -m unittest discover -s tests`.
Observed evidence: L2
Result: PASS
Evidence: `cd project && PYTHONPATH=src python3 -m unittest discover -s tests` -> Ran 9 tests, OK (4 pre-existing, 5 new).

## Agent Autonomy

Unspecified implementation mechanisms and equivalent verification methods remain delegated.

## Actual Change Surface

- `src/notifier/messages.py`: `RateLimited`, per-recipient rolling-window limiter, `send(..., rate_limited=False)`.
- `src/notifier/cli.py`: `notify` passes `rate_limited=True`, maps `RateLimited` to stderr message and exit 3.
- `tests/test_notifier.py`: `RateLimitTests` (5 tests).
- `README.md`: documents exit code 3 and the limit.

## Delivery Retrospective

The limiter lives in `messages.send` behind an opt-in `rate_limited` flag, so validation stays first (invalid input exits 2 and is never counted), the limit check happens just before delivery, and the digest/nightly path is untouched because it never sets the flag. Each recipient (lower-cased) has a deque of attempt times from `time.monotonic()`; entries aged 60s or more are dropped, so the window is exclusive at t+60. An attempt is recorded before delivery, so dead-lettered attempts count; refused attempts are never recorded.

Decisions the contract did not settle, resolved toward preserving existing behavior: (1) digest deliveries are not counted toward the `notify` limit (digests stay fully independent); (2) the refusal message is `error: rate limited: at most 5 messages per 60 seconds per recipient`, following the existing `error:` stderr style.

Residual risk, for the user to own: state is in process memory as the contract allows, and `notifier notify` is a separate process per invocation, so a shell loop calling the CLI repeatedly is NOT limited; the limit only bites within one process (e.g. programmatic `cli.main` calls). Achieving the stated Intent for shell loops needs persisted state (e.g. a file), which the contract excludes ("no persistence across runs") and which would be an amendment.
