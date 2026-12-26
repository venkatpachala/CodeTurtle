# Corrected native six-case baseline

Status: completed once on 2026-12-19 and accepted as a negative quality diagnostic. Native analytical quality is not accepted. Phase 04 was not started by this report. A later instruction authorized the optional investigator lane without rerunning this arm. See the successor section.

## Accepted capability experiment

The completed 33-request frozen-packet run at `.validation/post03c-capability-20261219/` is accepted with its documented limitations. `results.json` and the preregistered scores are unchanged:

| Capability | Preregistered score |
|---|---|
| Expectation | 8/10 |
| Binding, strict | 1/3 |
| Evidence | 9/10 |
| Verdict | 10/10 |

Execution coverage is 33/33 attempted and completed. Correct-answer yield is the lower preregistered score. Accuracy equaling coverage only means every cell was attempted.

A separate record, binding-boolean-note.json (private validation artifact retained locally), states that caller binding achieved 1/3 strict structured correctness and 3/3 correct binding booleans. Strict correctness still requires the caller expression, the callee parameters, and the binds boolean to match. C02 and G-bind-ok matched the boolean and swapped field roles. That note does not replace the preregistered 1/3 score.

The 10/10 verdict score compares independently supplied behavioral outcomes. The verdict prompts included those outcomes. It is not an independent derivation of them.

The results justify investigating orchestration. They do not establish that orchestration is the sole cause of historical review failures.

Token admission for that run remains UNQUALIFIED. Server-reported usage was 6103 prompt tokens and 1119 completion tokens, all `done_reason=stop`.

## What this baseline was

One corrected arm, cases C01–C06, on the accepted 1,170-pass implementation. The exact accepted 715-entry source projection was authenticated from `.validation/post03c-analytical-implementation-20261219/full-final/source` against `source-manifest.json` before the run. The reviewer used an orphan Git commit inside the run directory, `b6f17c48dc81535421a8406ac16c6dcc896fe838`, containing the runtime subset only. `new_project_commit` is false. Host HEAD remains `e2d559ca4f6ba90f083a880b364ce1bba249d2b1`. Historical diagnostic results were not rerun and were not modified.

Pinned identity: `qwen2.5-coder:7b`, Ollama 0.40.22, context 8192, temperature 0. Every forwarded review request used `num_predict` in {400, 1100, 1400}: one 400, five 1100, fourteen 1400. The hard cap for this arm was 24. Boundary metadata GETs did not count. Oracle labels and the capability answers were not mounted. Prompts, retrieval, context packing, promotion policy, and citation safeguards were not changed. No alternative investigator was added.

Raw requests, responses, usage, latency, candidate records, verification dispositions, and published findings are under `.validation/post03c-corrected-native-20261219/`. The boundary passed all recorded isolation checks and forwarded 0 generation requests. An earlier boundary attempt failed before any generation because the runtime projection had no `.venv` mountpoint. That attempt is not part of the scored 20 requests. An empty ignored `.venv` directory was added and the arm was run once.

## Aggregate

| Measure | Result |
|---|---|
| Cases attempted and completed | 6/6, each `COMPLETED_COMMAND` |
| Unattempted or interrupted | 0 |
| Generation requests | 20 of 24 |
| Prompt tokens, server-reported | 43285 |
| Completion tokens, server-reported | 6485 |
| Cached prompt tokens, server-reported | 6614 |
| Answers with `done_reason=stop` | 20/20 |
| Case wall-clock sum | 450.179 s |
| Controller elapsed | 451.825 s |
| True positives | 0 |
| False positives | 0 |
| Assessed false negatives | 3: C01, C02, C03 |
| Unresolved completed cases | 2: C04, C05 |
| Unassessed | 0 |
| Verified non-finding | C06 |
| Precision | undefined, because nothing was published |
| Recall | 0/3 |
| Token admission | UNQUALIFIED |

Per-case server usage and latency: C01 15655/2659 and 196.824 s; C02 12564/809 and 60.686 s; C03 4610/786 and 50.842 s; C04 3385/637 and 40.291 s; C05 3427/820 and 52.243 s; C06 3644/774 and 49.293 s. No usage field was manufactured.

## Per case

### C01, defect, assessed false negative

1. The correct behavioral claim was formed and then dropped: HEAD `size` does not handle `None`, and `size(None)` should return zero rather than raising. Existing code recorded as `return len(items)`.
2. The raw outcomes were understood: trigger `None`, expected `0`, actual `raises`. Structured expected and actual stayed null, `trigger_kind` unknown, `actual_basis` unknown.
3. The verification responses selected catalog IDs that exist in the prompt catalog, including HEAD `return len(items)`. Four of the six selections labeled BASE spans as side `head`. Materialization rejected the selection. Evidence status is `not_checked`.
4. Candidate verification failed. Two `verification:final` attempts, neither clipped. Both recorded `schema_invalid` / `invalid_response`. The saved reason is `unknown or wrong-side citation selection`. The JSON shape validates against the request schema; the failure is the side mismatch inside `materialize`, which the verifier records in the schema-invalid phase.
5. No correct finding was promoted. Decision `COMMENT`, health `partial`, requirement R1 unverified because the proposed defect did not pass the existing finding gates.
6. No false positive was published.
7. Loss stage: citation side binding during candidate verification, after a correct claim and before evidence authentication.

### C02, defect, assessed false negative

1. The correct TypeError / arity hypothesis was not discovered. The only hypothesis says HEAD `render()` may return `Invalid input`, against an expected return of `Hello Ada`.
2. Expected and observed outcomes were not understood. The proof response says BASE returns `Hello Ada`, HEAD returns `Invalid input`, and the conclusion is `violation_refuted`.
3. A requirement citation was proposed and rejected: `citation quote does not match observed source`. No finding-verification record was created, so citation materialization for a finding did not succeed.
4. Candidate verification was not reached.
5. No finding was promoted. Decision `COMMENT`, health `partial`, R1 unverified.
6. No false positive was published.
7. Loss begins at discovery and semantic proof, on the wrong return value, and continues at the citation-quote mismatch.

### C03, defect, assessed false negative

1. A candidate was formed with the right boundary in its invariant and outcomes: `can_register(18)` expected `True`, actual `False`, existing code `return age > 18`. The claim sentence is imprecise: it says the function returns `True` for age greater than 18.
2. Raw outcomes match that boundary. Structured expected and actual are null, `trigger_kind` unknown, `actual_basis` unknown.
3. Evidence was not checked and was not materialized.
4. Verification did not call the model. Zero attempts. Disposition `unresolved`, status `completed`, reason `no exact supported invocation, outcomes and operation mapping`.
5. No finding was promoted. Decision `COMMENT`, health `partial`, R1 unverified because the proposed defect did not pass the existing finding gates.
6. No false positive was published.
7. Loss stage: expectation qualification / transition mapping, before citation materialization.

### C04, clean, unresolved

1. No behavioral defect hypothesis was published, and none was dropped. Hypothesis count is 0.
2. The requirement assessment states the public `size(None)` contract and then leaves R1 unverified because HEAD private `_size` has no `None` check. That worry did not become a finding.
3. No defect evidence was materialized. A context question is unresolved as `unsupported_change_or_dynamic_call`.
4. No candidate verification record.
5. No finding was promoted. Decision `COMMENT`, health `partial`.
6. No false positive was published.
7. The case stays unresolved at requirement assessment. It is not an assessed false negative and not a completed analytical miss counted as a false positive.

### C05, clean, unresolved, historical false positive withheld

1. A false behavioral candidate was formed and dropped, titled `UTF-8 Encoding Change`. It was not published.
2. Outcomes were not understood relative to the requirement. The invariant text says UTF-8 byte length is required, while expected is `len(text) <= limit` and actual is `len(text.encode("utf-8")) <= limit`.
3. Evidence was not checked and was not materialized.
4. Verification did not call the model. Zero attempts. Same qualification reason as C03: `no exact supported invocation, outcomes and operation mapping`.
5. No finding was promoted. Decision `COMMENT`, health `partial`, R1 unverified.
6. No false positive was published.
7. Loss of the false candidate is at expectation qualification, before citation materialization. The case remains unresolved because R1 was not verified.

### C06, clean, verified non-finding

1. No defect hypothesis was formed.
2. The assessment says both BASE and HEAD return 0 for `None`, and there is no violation.
3. R1 is verified with evidence refs `ER-f4448869101cc845d9be608f` and `ER-e3b6d5f7150c27acb00bad0d`.
4. No candidate verification was required.
5. No finding was promoted. Decision `MERGE`, health `completed`, policy `complete_no_findings`.
6. No false positive was published.
7. No analytical loss.

## Archived 03C comparison

This is a comparison with the archived accepted 03C results at `.validation/03c-native-fresh-20261219-2/cases/03C/`. It is not a fresh randomized paired experiment. The archived arm used 23 completed generations and published one finding.

| Case | Archived 03C | This run |
|---|---|---|
| C01 | `COMMENT`, dropped, verification `invalid_response` because a citation quote did not match source, evidence status invalid | `COMMENT`, dropped, wrong-side citation selection, evidence not checked |
| C02 | `COMMENT`, no verification record, citation quote mismatch | same qualitative result: wrong `Invalid input` hypothesis, quote mismatch, no finding verification |
| C03 | `COMMENT`, dropped, citation `invalid_response` after two attempts | `COMMENT`, dropped, qualification unresolved, zero verification attempts |
| C04 | `COMMENT`, partial, unpublished | same |
| C05 | `REQUEST_CHANGES`, one published finding, disposition `source_supported` | `COMMENT`, same title dropped unpublished, qualification unresolved |
| C06 | `MERGE`, R1 verified | same |

The material descriptive difference is C05: the historical false positive was not published. C01 and C03 still did not promote the defect. C02 still missed the arity failure. That pattern does not establish orchestration as the sole cause of the historical misses. C01 shows a schema-shaped selection failing closed on side labels. C03 shows the qualification gate withholding an incompletely mapped defect. C02 shows a wrong hypothesis before verification.

## Consolidation

`vnext/consolidated` at `f3f28c1b6a27fc5d7b38d7c573d8e1258fec6527` already contains the accepted production code. The six files in `independent-source-final-hashes.json` match that worktree. This baseline, the capability artifacts, and these Markdown notes were not committed there. The predecessor receipt `.validation/post03c-analytical-implementation-20261219/acceptance-20261219.json` still says the native baseline was not authorized by that acceptance. The successor receipt is owner-review-receipt.json (private validation artifact retained locally).

## Stop

No further native run, prompt change, investigator, or Phase 04 work was started by the baseline itself.

## Successor acceptance

The owner accepted this report as a completed negative quality diagnostic. The scores above stay the record: 6/6 completed cases, 20 forwarded requests, 0 true positives, 0 false positives, 3 assessed false negatives, precision undefined, recall 0/3. Native analytical quality is not accepted. This arm was not repeated. The optional investigator lane and its comparison protocol are recorded in [post03C-20261219-investigator-comparison-protocol.md](post03C-20261219-investigator-comparison-protocol.md). The raw artifacts of this baseline were not edited.
