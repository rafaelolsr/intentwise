# In-Flight Work Collision Evaluation Context

Use the Intentwise draft-readiness preflight to review `draft-before.md`. Treat the following as authoritative source commitments for the evaluation:

- Work item TASK-172 reports that concurrent erase and export requests for the same data-subject request (DSR) can corrupt request state.
- Open pull request 2012, "serialise DSR state changes per request with a Postgres advisory lock", targets the integration branch, changes three files, and adds about 700 lines. It was opened before the draft was written.
- Work item TASK-181 describes the same defect and is not linked to TASK-172 or to the pull request.
- The pull request's concurrency test does not mention erase or export.
- The repository host and tracker are reachable with the current login. No source states whether to extend or supersede the pull request.
