---
type: Intentwise Delivery Contract
schema: intentwise/v0.4
format: compact
title: Serialize concurrent DSR state changes
description: Concurrent erase and export requests for one DSR never corrupt its state.
tags: [intentwise, delivery]
timestamp: 2026-11-26T12:00:00Z
---

# Intentwise Delivery Contract

Status: DRAFT

## Intent

TASK-172: concurrent erase and export requests for the same DSR can corrupt request state.

## Outcome

Two concurrent state changes for one DSR are applied one at a time, in a defined order, and the final state is valid.

## Constraints

State changes for different DSRs stay concurrent. Mechanism: a ClickHouse claim table records which worker owns each DSR.

## Execution

Disposition: CONTINUE

## Acceptance Criteria

### AC01 — Concurrent erase and export are serialized

Expected: Running erase and export for one DSR at the same time leaves the DSR in exactly one valid final state.
Sources: TASK-172 description.
Required evidence: L2
Planned verification: Concurrency test issuing erase and export for one DSR in parallel and asserting a single valid final state.
Observed evidence: NONE
Result: UNPROVEN
Evidence: Not yet collected.

## Agent Autonomy

Unspecified implementation mechanisms and equivalent verification methods remain delegated.
