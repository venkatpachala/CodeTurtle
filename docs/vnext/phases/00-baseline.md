# Phase 00 — Baseline qualification

## Objective
Preserve exact audited implementation; no production changes.

## Entry gate
Supplied audits available; verify actual HEAD. No implementation changes.

## Task sequence
00B record HEAD/status and clean worktree, environment/model identity, lock hash; run CLI help/full applicable tests/CI selection and optional Docker qualification. 00C select frozen development diagnostics, native route; record every outcome. 00D trace defect loss with UNKNOWN where missing; plan minimal later instrumentation. Audit cross-registry exposure and preserve artifacts. Graphify feasibility is read-only.

## Acceptance criteria
Fresh logs/JUnit, raw diagnostic outputs, revision-bound manifest, failure ledger, unresolved blockers. No new holdout claim. No refactor.

## Required workflow
Read root AGENTS.md and relevant LLD, SECURITY, BENCHMARKS; for graph tasks read GRAPHIFY. Before edits trace existing interfaces and show smallest design. Reproduce first where feasible. Add negative and positive tests plus regression checks. Record exact commands and outcomes, independent review, benchmark changes where relevant, files/functions and learning checkpoint using TASK_RECORD_TEMPLATE. Update STATE. Stop if gate unmet; no automatic commit or next phase.
