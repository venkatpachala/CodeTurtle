# Phase 07 — Policy and reports

## Objective
Make findings trustworthy and decisions deterministic.

## Entry gate
Previous dependent phase accepted by owner; task scope and base SHA recorded; read relevant source and tests.

## Task sequence
07A disposition/attribution/verification method migration. 07B explicit policy truth table incl independently verified blocker with failed discovery; material uncertainty and missing coverage. 07C CLI JSON/Markdown report and explain/reproduce contract. 07D preserve SHA publication checks; no auto merge.

## Acceptance criteria
Policy replay and full decision table tests, partial no silent success, independently confirmed blockers retained as appropriate, valid anchor checks; documented exit semantics.

## Required workflow
Read root AGENTS.md and relevant LLD, SECURITY, BENCHMARKS; for graph tasks read GRAPHIFY. Before edits trace existing interfaces and show smallest design. Reproduce first where feasible. Add negative and positive tests plus regression checks. Record exact commands and outcomes, independent review, benchmark changes where relevant, files/functions and learning checkpoint using TASK_RECORD_TEMPLATE. Update STATE. Stop if gate unmet; no automatic commit or next phase.
