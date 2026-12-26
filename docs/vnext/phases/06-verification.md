# Phase 06 — Executable evidence

## Objective
Reuse isolated runner; support narrow cases before general synthesis.

## Entry gate
Previous dependent phase accepted by owner; task scope and base SHA recorded; read relevant source and tests.

## Task sequence
06A CheckSpec and trusted expectation authority. 06B bounded pure boundary input selection from changed predicates; static signatures. 06C integrate sandbox-check results with finding verification; run identical check base/head, clean state, no host execution. 06D validate target reach, assertions, setup failures, repetitions; store reproduction artifacts. Expand only after pure/service cases work.

## Acceptance criteria
Validated regression pass/fail, clean pass/pass, pre-existing fail/fail, invalid setup and flaky cases; no confirmation for arbitrary behavior change. Security tests and eligibility/reproduction rates.

## Required workflow
Read root AGENTS.md and relevant LLD, SECURITY, BENCHMARKS; for graph tasks read GRAPHIFY. Before edits trace existing interfaces and show smallest design. Reproduce first where feasible. Add negative and positive tests plus regression checks. Record exact commands and outcomes, independent review, benchmark changes where relevant, files/functions and learning checkpoint using TASK_RECORD_TEMPLATE. Update STATE. Stop if gate unmet; no automatic commit or next phase.
