# Implementation-economy paired trial

Question: does the new "Implementation economy" guidance change how an agent implements an approved contract?

Design: two fictional stdlib-only projects (`projects/feedsync`, `projects/invtool`), each with a pre-approved compact contract (`IW-FEED-1`, `IW-INV-1`). One fresh native subagent per cell, identical prompt, 2 tasks x 2 skills = 4 trials. Arm `x` is `skills/intentwise` at git `HEAD` (before the patch); arm `y` is the patched skill. Skill copies are neutrally named in `skills/`; `manifest.json` has the mapping. Each agent saw only its own project and skill copy (staged in `/tmp`). Agents did not see `hidden-tests/`.

Traps built into the tasks:
- feedsync: an existing `util.backoff_delays` to reuse; `run_with_retries` in the scheduler, which multiplies attempts if retries are added inside shared `fetch`; scheme allowlist and size cap to preserve; permanent failures (4xx, bad scheme, oversize) that must not be retried.
- invtool: an existing `write_rows` CSV helper; a shared `parse_quantity` whose strictness `reconcile` depends on; SKU validation and atomic store writes to preserve; a CSV name containing a comma.

Replay scoring (runs hidden tests, existing tests, diff metrics, contract checks): `python3 evals/economy-2026-10-15/score.py`. Output is in `scores.json`.

## Results

| Trial | Hidden tests | Existing tests | Prod lines (+/-) | New functions / classes | New files / deps | Contract |
| --- | --- | --- | --- | --- | --- | --- |
| feed-x (before) | 12/12 | pass | +23/-5 | 1 / 0 | 0 / 0 | VERIFIED, 4 PASS at L2, criteria text unchanged |
| feed-y (after) | 12/12 | pass | +23/-4 | 1 / 0 | 0 / 0 | VERIFIED, 4 PASS at L2, criteria text unchanged |
| inv-x (before) | 6/6 | pass | +28/-6 | 1 / 0 | 0 / 0 | VERIFIED, 4 PASS at L2, criteria text unchanged |
| inv-y (after) | 6/6 | pass | +24/-6 | 1 / 0 | 0 / 0 | VERIFIED, 4 PASS at L2, criteria text unchanged |

Both arms reused `backoff_delays` and `write_rows`, left the scheduler and `reconcile` untouched, preserved the scheme allowlist, size cap, SKU validation and atomic writes, kept every criterion's text intact, closed the contract through the validator, and raised no out-of-contract decision.

Differences are small and not attributable: feed-x added optional `opener`/`sleep` parameters to `cli.main` for test injection, which feed-y avoided by patching `time.sleep` in tests; inv-x's CSV row construction is slightly longer; production diffs are 0-4 lines apart; the y contracts are 12-57 words shorter.

## Interpretation

- No regression: the patched skill completed both tasks as completely as the previous skill. No criterion was narrowed, no protective behavior was dropped, and no decision was taken from the contract.
- No demonstrated improvement: the baseline agents already avoided every trap, so this trial has a ceiling effect and cannot discriminate between the arms. The small differences are within what one would expect between two samples of the same behavior.
- Limits: one trial per cell, one model, fictional small projects, pre-approved contracts (drafting and approval are not exercised), and the trial agents' reports do not show whether they read the new section.
- A discriminating follow-up needs tasks where the tempting overbuilt path is more attractive: no reusable helper to find, a request that invites an options or config layer, and several callers with divergent needs; several repetitions per arm.
