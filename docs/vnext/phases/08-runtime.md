# Phase 08 — Runtime hardening

## Objective
Consolidate existing worker and checkpoints; do not build new scheduler blindly.

## Entry gate
Previous dependent phase accepted by owner; task scope and base SHA recorded; read relevant source and tests.

## Task sequence
08A strict monotonic deadlines, per-provider timeouts, atomic reservation. 08B bounded resource pools/queue/backpressure/cancellation and process cleanup. 08C persistence/cache invalidation and events; optional SQLite based on need. 08D security/failure injection, privacy, cold/warm resource measurement.

## Acceptance criteria
Timeout/cancel/provider failure/duplicate work/invalid cache tests; partial evidence preserved; no secret leakage; measured resource profile.

## Required workflow
Read root AGENTS.md and relevant LLD, SECURITY, BENCHMARKS; for graph tasks read GRAPHIFY. Before edits trace existing interfaces and show smallest design. Reproduce first where feasible. Add negative and positive tests plus regression checks. Record exact commands and outcomes, independent review, benchmark changes where relevant, files/functions and learning checkpoint using TASK_RECORD_TEMPLATE. Update STATE. Stop if gate unmet; no automatic commit or next phase.
