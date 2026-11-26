# Intentwise Principles

Intentwise protects product intent without taking over execution. Its unit of control is a compact delivery contract, not a plan, graph, queue, or agent topology.

## Consequential decision frontier

The frontier separates choices a developer should see from choices a coding agent should make. A choice belongs on the human-visible side when alternatives materially change external behavior, risk, architectural commitment, compatibility, data semantics, or cost of reversal. Meaningful product choices remain user-owned even when easy to reverse; routine implementation stays delegated. Resolve facts from the codebase, then ask independent unresolved outcome choices in numbered rounds with recommendations. Wait for answers before advancing dependent choices. Task complexity follows the density of consequential decisions, not lines of code.

## Evidence-backed discovery

Consequential recommendations should not rely on model memory when available product authority, repository evidence, organizational context, or current primary evidence could materially change them. Intentwise starts with explicit requirements and approved or verified decisions, then uses repository implementation evidence, authorized connected context such as MCP-accessible documentation and other repositories, and current official documentation, standards, specifications, or primary research. Model knowledge is a disclosed fallback, never evidence of current market practice.

External guidance does not automatically override a system's existing architecture. Every recorded decision states its evidence basis, sources, and why that evidence applies to the repository and constraints. Research stops when further information is unlikely to change the consequential recommendation; ordinary delegated implementation choices do not receive a mandatory research ceremony.

Discovery preserves a proof core: the authoritative request, relevant current path, observable gap, confirmed participating scope, proof target, and material contradictions or unknowns. It stops at evidence saturation rather than an arbitrary source or time limit. Broader architecture, related-item history, migration, rollout, and adjacent components are inspected only when evidence reveals a material dependency, shared contract, cross-boundary behavior, security or data consequence, compatibility concern, conflicting authority, or important failure semantics. Possible scope never becomes required scope merely because it was discovered.

Work already in flight is the exception to proportional expansion: for non-trivial work, open pull requests, unmerged branches, and linked or duplicate work items on the same behavior are checked before any design is proposed, because a defect already being fixed elsewhere cannot be inferred from the code. They are descriptive evidence, not authority. Overlap with a different mechanism is a user-owned choice (extend, supersede, or coordinate), never something the agent resolves by drafting a competing design. An unreachable host or tracker is disclosed as an evidence limitation, not skipped silently.

## Source authority and progress

Intentwise separates product authority from implementation evidence. Explicit current requirements, current issue or task acceptance text, approved or verified contracts, and explicit organizational decisions constrain what the product should do. Code, tests, logs, and runtime behavior establish what currently exists and where regressions may be, but do not authorize a different outcome by themselves. An explicit current authoritative statement may supersede an older decision only when it intentionally addresses the same behavior; recency or changed code alone is insufficient.

Before drafting or reviewing, the agent searches overlapping `.intentwise/ready/`, `.intentwise/active/`, and `.intentwise/completed/` records by task ID and affected behavior. A defect with a source-established correction is repaired during authoring or returned as `NEEDS REVISION` during review. Implementation uncertainty remains delegated or explicitly unknown. `BLOCKED` means a material user-owned outcome choice remains unresolved or context required to determine what should be built is missing. Missing verification evidence later produces `UNPROVEN`, not a drafting blocker.

## Observable target experience

An outcome explains what must become true; the target experience makes that state inspectable before approval. A contract uses the smallest useful diagram, state table, or before/after mapping to show the default flow, material interactions, externally visible invariants, and one representative success scenario. Interactive product work may show user actions, while services and infrastructure may show events, conditions, data flow, or control flow. Missing and uncertain paths remain explicit. These views constrain observable meaning, not implementation sequence, task decomposition, or internal topology.

## Approval-ready drafts

Structural validity is necessary but cannot establish that a draft is safe to approve. Before acceptance criteria are written, the authoring agent derives a temporary semantic view from authoritative sources: applicable operational definitions, input and failure states, classification and reconciliation invariants, missing and unknown behavior, observed baselines, exact compatibility properties, provenance, scope ownership, volatile context, and proof targets. This keeps draft wording from anchoring the review.

After drafting, the agent re-reads the raw sources, tries to construct materially incorrect results that could still pass each criterion and correct results that unnecessary restrictions would reject, checks the contract against applicable lifecycle contracts, and confirms that planned checks can reach the required evidence. Structural errors remain findings but do not end the semantic audit. In authoring mode, source-resolved defects are repaired before presentation. In review-only mode, the draft remains untouched and the result is exactly `READY`, `NEEDS REVISION`, or `BLOCKED`. Unresolved material outcome choices return to a question round.

Every criterion traces to the request, an applicable approved decision, or a protected constraint. A criterion the agent proposes to guard against a concrete failure the sources imply is allowed only when labelled `Agent-proposed:` and surfaced at approval for the user to keep or drop; preferences and generic best practice are not obligations. A clear low-consequence task needs no contract or preflight, and a small change needs only the minimal preflight. The structural validator rejects plans that make required evidence itself optional but only warns about generic hedges such as “where possible”; the semantic preflight decides whether required evidence has become optional.

Audit additions and exclusions symmetrically. Current bugs and descriptive limitations do not authorize carving requested behavior out of scope. An ordinary read/decode/parse failure belongs in a requested failure-continuation policy; rejecting it does not mean supporting a new format. Source-established corrections do not need another product question. Present a genuine material scope change prominently before approval.

This preflight uses the same agent by default and remains portable. It is a bounded authoring/review check, not approval or independent assurance. A brief verdict is enough; coverage counts are optional and do not prove completeness. Independent review remains optional when requested.

## Autonomy boundary

The approved contract is the boundary. The human controls intent, consequential decisions, constraints, acceptance criteria, and evidence requirements. The skill must present a draft and stop; only explicit user acceptance can approve it. Everything else belongs to the coding harness. Advisory strategy expectations may favor early end-to-end evidence, but execution order remains delegated. During implementation, discovery warrants escalation only when it introduces a consequential choice outside that boundary—not merely when the work becomes difficult, the implementation strategy changes, or an anticipated file tree evolves.

Approval and execution are distinct. A deferred approved contract is build-ready under `.intentwise/ready/` but grants no current implementation action. Only an explicit start moves it to `active/`. This lifecycle distinction records readiness without scheduling, prioritizing, or managing a backlog.

## Maintainability without ceremony

Repository conventions guide implementation; only explicit requirements or material risks to the requested outcome turn maintainability properties into blocking criteria. Binding properties need suitable evidence. Recommendations remain advisory, and unverifiable future concerns remain residual risks rather than vague claims of quality.

Among delegated implementation choices, the agent prefers existing code and conventions, then platform features, then installed dependencies, then minimal new code, and avoids unneeded abstraction. It traces what a change reaches and preserves existing protective behavior while simplifying. This economy ranks only delegated choices: it never narrows an intended outcome, removes an approved requirement, or replaces a user-owned decision with a smaller design.

## Contract-first verification

Verification begins with each acceptance criterion, not with a tour of the implementation. For each criterion, identify what must be observable, obtain evidence at or above the required level, and record one result. Implementation claims may point toward evidence but cannot replace it.

Use existing adequate checks first. Add a test, baseline replay, snapshot or supplementary assertion for a specific uncovered property, rather than stack methods that prove the same thing. A check may serve several criteria; stop once suitable evidence covers them.

Criteria protect material authorized outcomes with agreed tolerances, not forecast implementation details or illustrative snapshots. Planned tools, fixtures, and sequence may evolve when the replacement proves the same property and boundary with equivalent or stronger evidence. A material change to the outcome, constraint, tolerance, or minimum evidence requires a focused user-approved amendment retaining the prior commitment. An amendment changes the agreement; it does not prove the implementation.

## PASS, FAIL, and UNPROVEN

- `PASS`: sufficient evidence at the required level demonstrates the criterion.
- `FAIL`: evidence demonstrates the criterion is not satisfied.
- `UNPROVEN`: the criterion may be satisfied, but adequate evidence was not obtained.

`UNPROVEN` is deliberately different from failure. It prevents confidence from being manufactured when an environment cannot run a required scenario.

A demonstrated `FAIL` returns to implementation and verification within the approved boundary. It does not permit the harness to weaken the criterion. An unavailable required check is `UNPROVEN`, not a reason to rewrite working code indefinitely.

## Learn from delivery

A verified contract is also a compact teaching record for developers who did not watch the work. It explains what changed, how the delivered behavior fits the existing system, meaningful autonomous implementation decisions and their drawbacks, residual risks, the actual file surface, and verification evidence. It is not an activity log, exhaustive diff, implementation plan, or disclosure of hidden reasoning.

New contracts default to the compact format. Ordinary work needs a short retrospective, with evidence retained in its criterion ledger. Routine formatting, helper placement and test-file organization need no decision essays. Promote knowledge only when it adds durable value beyond the contract; do not duplicate the same explanation. Existing full records retain their format and validation rules.

Learning mode controls timing, not authority. `COMPLETION` teaches at delivery, `CHECKPOINTS` adds non-blocking explanations at consequential conceptual boundaries, and `OFF` suppresses educational commentary while retaining the factual retrospective. A checkpoint never approves or redirects delegated implementation by itself.

## Durable knowledge, contained

Everything Intentwise creates stays under `.intentwise/`. Completed contracts are immutable provenance; `.intentwise/knowledge/` holds mutable current architecture, decisions, external integrations, and operational behavior. Persistent Markdown uses an OKF-compatible typed frontmatter envelope, while Intentwise retains its stricter body schema. Rich SVG, image, and HTML teaching assets live under `.intentwise/assets/` and must be referenced from knowledge or delivery records.

## Evidence levels

- `L0 — Claim`: someone or an agent says the behavior works. Never sufficient for PASS.
- `L1 — Static`: code, configuration, or documentation inspection supports the criterion.
- `L2 — Deterministic`: a reproducible test, type check, schema check, linter, or assertion supports it.
- `L3 — Behavioral`: the actual scenario is executed and its observable outcome is verified.

The contract specifies a minimum level. Higher evidence can satisfy a lower requirement when it addresses the same criterion; lower evidence cannot satisfy a higher requirement. Structural contract validation proves only contract structure, never product behavior.

Each criterion records both its required level and the strongest observed level. `PASS` is structurally invalid when observed evidence is absent or below the requirement; this check guards the record's internal consistency without claiming that the evidence itself is truthful or sufficient.
