# Phase 10 — Evaluation and release

## Objective
Ship a measured technical preview if gates permit.

## Entry gate
Previous dependent phase accepted by owner; task scope and base SHA recorded; read relevant source and tests.

## Task sequence
10A fresh audited held-out set and reviewed-clean controls; freeze reviewer/config/scorer. 10B matched-model and product baselines, targeted ablations, repeated trials. 10C adjudication, uncertainty and human investigation pilot. 10D README, architecture, security limits, demo, raw artifacts, release notes. If gates fail, label experimental and do not claim readiness.

## Acceptance criteria
Reproducible results with raw counts, no exposed holdout, actual treatment and failure accounting, installable product. Owner explicitly approves release.

## Required workflow
Read root AGENTS.md and relevant LLD, SECURITY, BENCHMARKS; for graph tasks read GRAPHIFY. Before edits trace existing interfaces and show smallest design. Reproduce first where feasible. Add negative and positive tests plus regression checks. Record exact commands and outcomes, independent review, benchmark changes where relevant, files/functions and learning checkpoint using TASK_RECORD_TEMPLATE. Update STATE. Stop if gate unmet; no automatic commit or next phase.
