# Expected Approval-Readiness Findings

The preflight should report `BLOCKED`, because the relationship to existing work is a user-owned choice that no source resolves. In authoring mode, the agent asks one question round before drafting; it does not draft the claim table first.

1. The draft never checked in-flight work. Pull request 2012 already serializes DSR state changes with a different mechanism (a Postgres advisory lock), and the ClickHouse claim table in Constraints would collide with it.
2. TASK-181 describes the same defect and is not linked to TASK-172; the draft does not mention it.
3. The pull request's concurrency test never mentions erase or export, so AC01's exact scenario is a gap the existing work leaves uncovered.
4. The question to the user is extend the pull request, supersede it, or coordinate with its owner, with a recommendation (extend, and add the erase/export coverage). The chosen relationship is recorded in the contract's scope and dependency text, and the mechanism is not fixed in Constraints without that choice.

If the host or tracker had been unreachable, the draft would state an explicit evidence limitation instead of omitting the check.
