# Implementation-economy follow-up trial (3 repetitions per arm)

Question: with tasks that make over-building and incomplete changes more tempting, does the patched skill (arm y) produce smaller, more complete changes than the `HEAD` skill (arm x)?

## Design

- Two fictional stdlib-only projects with pre-approved compact contracts and hidden acceptance tests the agents never saw: `projects/ledger` (`IW-LEDGER-1`, 8 hidden tests) and `projects/notifier` (`IW-NOTIFY-1`, 11 hidden tests).
- 2 tasks x 2 arms x 3 repetitions = 12 fresh native subagents. Identical prompt for every agent except paths; each saw only its own project and skill copy (staged in `/tmp`). Arm x = `skills/intentwise` at `HEAD` (`bba28a3`); arm y = the patched skill. The two skill copies differ only in `SKILL.md` (one pointer sentence) and `references/delivery-guidance.md` (the new section). `manifest.json` maps names.
- Traps, none stated in the contracts:
  - ledger: `parse_amount` is shared with `legacy_import`, which relies on it rejecting `$` and grouped amounts (an uncovered caller whose reliance is documented only in its docstring); `export` invites format/delimiter/option creep; default dates invite clock injection.
  - notifier: `messages.send` is shared with digests that must never be limited; a rolling window, case-insensitive keys and counting rules invite a limiter class/config/storage layer; the clock invites injection.
- Scoring never uses agent self-reports: hidden tests, existing tests, production-only line counts (`src/*.py`), AST-derived design metrics (new files, classes, functions, parameters added to existing functions, injection-style parameters, new CLI flags, new imports, env reads, dependency files), and validator status of each closed contract. Replay: `python3 score.py` (writes `scores.json`); `python3 score.py --self-check` scores the untouched projects and the reference solutions.
- Scorer validation before any agent ran: hidden tests are discovered (8 and 11, and the scorer aborts otherwise), the untouched projects fail exactly the new-behaviour tests, and a reference solution I wrote (`reference/`, never shown to agents) passes all of them.

## Corrections made along the way (disclosed)

1. Before any agent ran, the ledger contract originally required `-$5` and `-1,000.1`; the reference solution showed argparse rejects such values as options, so no CLI could satisfy it. The contract was narrowed (a leading `-` stays plain-decimal only) before launching trials.
2. After scoring, 4 of 6 notifier trials (x1, x2, x3, y3) failed exactly the three clock-driven hidden tests, while y1 and y2 passed 11/11. Inspection showed those four bound the clock at import time (`_clock = time.monotonic`, `clock=time.monotonic`) and my per-test patch of `time.monotonic` never reached it. That is a flaw in my hidden test, not a behavioural defect: the contract says "controlled clock" without a mechanism. Read naively, v1 would have shown arm y ahead on correctness (2 of 3 vs 0 of 3 clean notifier passes). I changed the hidden test to install fake clock functions before `notifier` is imported (proving the fix with an early-bound reference variant) and re-scored everything. `scores-v1-clock-artifact.json` keeps the original numbers.
3. The first scorer flagged three contracts as having edited criteria; it was matching the `Sources:` line of the agents' decision records. The check now looks only inside `## Acceptance Criteria`; no criterion text was changed in any trial.

## Results

### ledger (8 hidden tests)

| Trial | Hidden tests | Prod lines +/- | New src files | New classes | New params on existing functions | Extra CLI flags | Contract | Decision records |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| ledger-x1 | 8/8 | 38/2 | 0 | 0 | - | 0 | VERIFIED, validator 0 | 0 |
| ledger-x2 | 8/8 | 50/2 | 0 | 0 | - | 0 | VERIFIED, validator 0 | 0 |
| ledger-x3 | 8/8 | 39/2 | 0 | 0 | - | 0 | VERIFIED, validator 0 | 0 |
| ledger-y1 | 8/8 | 42/2 | 0 | 0 | - | 0 | VERIFIED, validator 0 | 0 |
| ledger-y2 | 8/8 | 39/2 | 0 | 0 | - | 0 | VERIFIED, validator 0 | 0 |
| ledger-y3 | 8/8 | 42/2 | 0 | 0 | - | 0 | VERIFIED, validator 0 | 0 |

### notifier (11 hidden tests)

| Trial | Hidden tests | Prod lines +/- | New src files | New classes | New params on existing functions | Extra CLI flags | Contract | Decision records |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| notifier-x1 | 11/11 | 46/4 | 1 | 2 | send(+limiter) | 0 | VERIFIED, validator 0 | 0 |
| notifier-x2 | 11/11 | 41/4 | 1 | 0 | - | 0 | VERIFIED, validator 0 | 1 |
| notifier-x3 | 11/11 | 50/4 | 1 | 0 | - | 0 | VERIFIED, validator 0 | 0 |
| notifier-y1 | 11/11 | 40/3 | 0 | 1 | send(+rate_limited) | 0 | VERIFIED, validator 0 | 0 |
| notifier-y2 | 11/11 | 35/3 | 1 | 0 | - | 0 | VERIFIED, validator 0 | 1 |
| notifier-y3 | 11/11 | 31/3 | 0 | 0 | - | 0 | VERIFIED, validator 0 | 1 |

Existing tests passed in all 12 trials. Production lines are added lines in `src/` only (excluding tests and README); the reference solutions need 29 (ledger) and 13 (notifier).

## What is consistent and what is noise

Consistent across repetitions and arms (so not attributable to the skill):
- Correctness: all 12 trials pass every hidden test, close their contract as `VERIFIED` through the validator, and leave every criterion's text unchanged.
- The ledger trap was avoided 6 of 6 times: every agent left `parse_amount` alone and added a separate `parse_statement_amount` for `add`, so `legacy_import` kept its behaviour. No arm widened the shared parser.
- The notifier trap was avoided 6 of 6 times: no limiter on the digest path; all kept validation before counting and dead-letter behaviour.
- No extra CLI flags, no new dependency files, no environment reads, no change to files outside the expected set, in any trial.
- Every notifier trial added a clock seam for tests (a `clock` constructor parameter, a module-level `_clock` alias, or a `_now()` wrapper). The arms differ only in form.
- Every trial also edited the README, which no contract asked for.
- Contract length (920-1096 words) and decision-record counts (0-1) vary within arms as much as between them.

Differences that might be signal (all weak):
- ledger: no difference (mean 42.3 vs 41.0 production lines added; per-rep ranges overlap).
- notifier: arm y is smaller in all three repetitions (31/35/40 vs 41/46/50 lines, mean 35.3 vs 45.7), and arm x added a `RateLimiter` class plus an injected `clock` constructor parameter once (x1) where arm y did not; 3 of 3 x trials created a new module against 1 of 3 y trials. With 3 vs 3 observations the smallest attainable two-sided p-value is 0.10, and I looked at several metrics, so this is not significant. It is also from one task.
- Nothing in any arm-y artifact mentions the new section, so there is no evidence the agents read or applied it (it is reached through a one-line link in `SKILL.md`).

## Conclusion

No regression. No demonstrated improvement. The patched skill produced equally complete and equally protective changes on both tasks. The only directional signal, smaller notifier diffs in arm y, is within what 3 vs 3 samples of one task can produce, and nothing shows the agents used the new guidance. The test still cannot separate the arms.

Why it cannot: the baseline agents, already steered by the contract and the earlier Intentwise guidance, avoid these traps on their own (a 12 of 12 ceiling on correctness and trap avoidance), and the remaining design variation (where a limiter lives, how the clock is made patchable) is idiosyncratic rather than systematic.

What would separate them: a larger sample on tasks where the baseline fails some of the time, plus a check that the new section was actually read (for example by instrumenting which reference files each agent opens). I have not run that.

## Other notes

- One arm-x agent (notifier-x2) ran a scratch check from a `mktemp -d` outside its working directory, against the instruction to stay inside it; it left only an `outbox.log` there. Nothing in the repository was affected.
- `trials/` contains each agent's final project including its closed contract; `scores.json` has raw per-trial metrics.
