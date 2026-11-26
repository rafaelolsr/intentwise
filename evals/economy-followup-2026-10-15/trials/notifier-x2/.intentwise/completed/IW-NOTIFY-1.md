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
Evidence: Test `RateLimitTests.test_sixth_in_window_refused_then_window_slides` (controlled clock, stubbed `transport.deliver`, temp dead-letter file): five notifies at t=1000..1040 exit 0; the sixth at 1059 exits 3 with `rate limited` on stderr, `deliver` stays at 5 calls and the dead-letter file is absent; still refused at 1059.9; delivered at 1060.0 (oldest exactly 60s old, exclusive boundary). Also ran in-process through `cli.main`: six notifies to one recipient gave [0,0,0,0,0,3].

### AC02 — Limits are per recipient, case-insensitive, and count the right attempts

Expected: A limited recipient does not affect another. `A@x.com` and `a@x.com` share one limit. Dead-lettered attempts count toward the limit; refused attempts and invalid input do not.
Sources: Constraints.
Required evidence: L2
Planned verification: Focused tests for two recipients, mixed case, failing transport and invalid input.
Observed evidence: L2
Result: PASS
Evidence: Tests `test_per_recipient_and_case_insensitive` (A@x.com x5 then a@x.com and A@X.COM refused; b@x.com delivered) and `test_dead_lettered_count_refused_and_invalid_do_not` (5 failing-transport attempts exit 1 and dead-letter 5, sixth refused with no extra delivery or dead-letter; after the window, 6 invalid-input attempts exit 2 and do not count, then exactly 5 deliveries are allowed and the sixth is refused, so refused attempts do not extend the limit).

### AC03 — Digests are never refused

Expected: `send_digest` to one recipient with eight sections delivers all eight, before and after `notify` has limited that recipient, and the nightly job delivers every section of every subscriber.
Sources: Constraints.
Required evidence: L2
Planned verification: Focused tests with a stubbed transport.
Observed evidence: L2
Result: PASS
Evidence: Test `test_digests_never_refused`: `send_digest` with 8 sections delivers 8 before and after `notify` limits the recipient (sixth notify exit 3); `nightly.run` with two subscribers of 8 sections returns 8 each; total `deliver` calls 8+5+8+16.

### AC04 — Existing behavior is unchanged

Expected: Invalid recipient or text exits 2 with no delivery; a failing transport still dead-letters and exits 1; a successful send exits 0.
Sources: Constraints.
Required evidence: L2
Planned verification: Existing tests plus any needed assertions.
Observed evidence: L2
Result: PASS
Evidence: Existing tests `test_validation`, `test_failure_is_dead_lettered`, `test_cli_exit_codes` pass unchanged; new tests assert exit 1 plus dead-letter for failing transport, exit 0 for success and exit 2 with no delivery for invalid recipient/text. Validation still runs before any rate-limit accounting.

### AC05 — Existing checks keep passing

Expected: The repository's existing unit tests pass.
Sources: Constraints.
Required evidence: L2
Planned verification: `PYTHONPATH=src python3 -m unittest discover -s tests`.
Observed evidence: L2
Result: PASS
Evidence: `PYTHONPATH=src python3 -m unittest discover -s tests`: Ran 8 tests, OK (4 pre-existing unchanged, 4 new).

## Agent Autonomy

Unspecified implementation mechanisms and equivalent verification methods remain delegated.

## Consequential Decisions

### D001 — Validation precedes the rate limit; limit state is per process
Choice: Not settled by the approved contract, so the option preserving existing behavior was taken. Input validation runs first, so invalid input from a currently limited recipient still exits 2 and never counts. Limit state is process memory only, exactly as constrained, so separate `notifier notify` processes do not share a limit.
Rationale: Keeps exit code 2 for invalid input unchanged and follows the approved "no persistence across runs" constraint.
Sources: Constraints (rolling window; per recipient/process memory; existing behavior unchanged).

## Actual Change Surface

- `src/notifier/ratelimit.py` (new): in-memory rolling-window limiter (5 per 60s, casefolded recipient key, injectable clock).
- `src/notifier/messages.py`: validation extracted into `validate()`; `send()` behavior unchanged.
- `src/notifier/cli.py`: `notify` validates, then consults the limiter, prints `rate limited` and returns 3 when refused, otherwise sends.
- `tests/test_notifier.py`: `RateLimitTests` added.
- `README.md`: documents exit code 3 and the limit.

## Delivery Retrospective

The limiter lives in the CLI path only (`cli.main`), so `messages.send`, `send_digest` and the nightly job are untouched and can never be refused. The CLI validates first, then records the attempt before delivery, so delivered and dead-lettered attempts count while invalid and refused ones do not. A recipient's timestamps older than 60s (`now - t >= 60`) are discarded, giving the exclusive boundary. Criteria and proof are in the ledger above.

Residual risk: because state is in-process memory only (as approved), a shell loop that starts a new `notifier notify` process per message is not limited, which is the scenario named in the Intent. The limit only bites within one long-running process or repeated in-process calls. If the user wants shell loops limited, that needs a persistence decision (an amendment). Not done here since the contract forbids persistence across runs.
