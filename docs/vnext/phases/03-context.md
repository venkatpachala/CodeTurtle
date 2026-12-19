# Phase 03 — Defect-oriented context

## Objective
Build on existing bundler; not generic RAG.

## Entry gate
Previous dependent phase accepted by owner; task scope and base SHA recorded; read relevant source and tests.

## Task sequence
03A risk-to-obligation mapping and graph/lexical search. 03B mandatory context first, source-side preservation, bounded splitting, explicit omissions. 03C optional rank fusion/dedup and token accounting. Compare existing lexical vs graph hybrid, optional Qdrant only if measurable gain.

## Acceptance criteria
Every changed unit assigned/excluded explicitly; valid source provenance; annotated evidence recall and token/latency tradeoff reported. Clean/defective paired cases.

## Required workflow
Read root AGENTS.md and relevant LLD, SECURITY, BENCHMARKS; for graph tasks read GRAPHIFY. Before edits trace existing interfaces and show smallest design. Reproduce first where feasible. Add negative and positive tests plus regression checks. Record exact commands and outcomes, independent review, benchmark changes where relevant, files/functions and learning checkpoint using TASK_RECORD_TEMPLATE. Update STATE. Stop if gate unmet; no automatic commit or next phase.
