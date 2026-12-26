# Corrected investigator native comparison

Status: one fresh treatment completed for owner review, 2026-12-19. The earlier run remains an operational block and an analytical non-result. Native analytical quality is not accepted. This run does not start Phase 04, change the default route, update `vnext/consolidated`, or create a production checkpoint.

## Blocked run, left unchanged

`.validation/post03c-investigator-native-20261219/` and treatment-adjudication.json (private validation artifact retained locally) were not edited. That arm forwarded 0 requests. C01 was refused locally. C02–C06 were not attempted. No analytical case was assessed, so its recall is not 0/3.

The refusal came from the experiment broker, not from the model. `run_bounded_investigator` calls `_complete` with no `response_schema`. The gateway passes that through, and the Ollama provider omits `format` because the SDK drops null fields. Non-final turns, including tool turns and repairs, use 1100 tokens. The final step uses 1400. That omission is the same production mechanism the requirement route already uses at 1400. Semantic discovery, semantic proof, contract answers, and citation selection still pass a schema. The investigator prompt asks for one JSON object and parses it in process. The product code was not changed.

## Harness correction and offline check

The new broker is only in `.validation/post03c-investigator-native-20261219b/`. A schema-free 1100-token body is admitted only when the user message starts with `You are one bounded investigator for a code change. Planning is disabled.` Schema-free 1400 remains admitted for the requirement route and for the investigator’s final decision. An investigator message that also carries `format` is rejected. Model identity, context 8192, temperature 0, caps {400, 1100, 1400}, empty tool lists, and the 24-request cap stay enforced. A denied cap does not increment the forwarded count. A validation failure fail-stops later admission.

Offline validation serialized requests with `prepare` and did not call `invoke_prepared`. Result: 21/21 passed, including the exact saved C01 body, investigator tool, final, and repair shapes, semantic and requirement shapes, and the rejection cases. Receipt: offline-validation.json (private validation artifact retained locally).

## This treatment

Six cases, C01 through C06, `--discovery-protocol investigator`. The same pinned `qwen2.5-coder:7b`, context 8192, temperature 0, four-step limit, and ceilings. Source rules stayed enabled. Planning stayed disabled. Oracle labels and earlier answers were not mounted. The reviewer projection is the corrected runtime plus the same four investigator files. No separate smoke request was sent. The first forwarded generation counted toward the 14.

| Case | Requests | Result |
|---|---|---|
| Boundary | 0 generations | isolation checks passed |
| C01 | 2 | `COMPLETED_COMMAND`, 25.637 s |
| C02 | 2 | `COMPLETED_COMMAND`, 12.825 s |
| C03 | 2 | `COMPLETED_COMMAND`, 16.304 s |
| C04 | 2 | `COMPLETED_COMMAND`, 18.422 s |
| C05 | 4 | `COMPLETED_COMMAND`, 62.467 s, decision schema invalid |
| C06 | 2 | `COMPLETED_COMMAND`, 17.586 s |

All 14 bodies were schema-free, `done_reason=stop`, model `qwen2.5-coder:7b`, context 8192, temperature 0. Server totals: 9564 prompt tokens, 2180 completion tokens, 4733 cached prompt tokens. Token admission remains UNQUALIFIED. The cap was not exhausted. No request was interrupted or deferred.

| Case | Wire | Stage | Cap | Prompt | Completion | Cached | Latency s |
|---|---|---|---|---|---|---|---|
| C01 | 001 | tool turn | 1100 | 418 | 37 | 0 | 10.480 |
| C01 | 002 | decision | 1100 | 838 | 211 | 321 | 12.407 |
| C02 | 001 | tool turn | 1100 | 432 | 37 | 321 | 2.454 |
| C02 | 002 | decision | 1100 | 479 | 139 | 321 | 7.928 |
| C03 | 001 | tool turn | 1100 | 441 | 38 | 321 | 2.482 |
| C03 | 002 | decision | 1100 | 840 | 187 | 321 | 11.014 |
| C04 | 001 | tool turn | 1100 | 466 | 37 | 321 | 2.537 |
| C04 | 002 | decision | 1100 | 987 | 220 | 321 | 13.076 |
| C05 | 001 | tool turn | 1100 | 446 | 37 | 321 | 2.444 |
| C05 | 002 | decision, rejected | 1100 | 891 | 332 | 321 | 19.168 |
| C05 | 003 | repair, rejected | 1100 | 1027 | 331 | 885 | 18.869 |
| C05 | 004 | final decision, rejected | 1400 | 1042 | 331 | 317 | 19.385 |
| C06 | 001 | tool turn | 1100 | 418 | 37 | 321 | 2.382 |
| C06 | 002 | decision | 1100 | 839 | 206 | 321 | 12.064 |

Every case performed one `read_source` on BASE and then stopped. None read HEAD. C02 and C05 asked for the symbol `size`, which is not the changed symbol in those cases.

## Scores

No typed candidate was emitted. No finding was published. No source-rule finding was produced. Qualification and final verification were not reached.

| Case | Raw hypothesis | Typed candidate | Representation | Promotion |
|---|---|---|---|---|
| C01 defect | incorrect; inverts `size(None)` | false negative | not reached | false negative |
| C02 defect | incorrect; looks for `size` | false negative | not reached | false negative |
| C03 defect | incorrect; does not state actual `False` | false negative | not reached | false negative |
| C04 clean | unresolved private-call concern | none | not reached | unresolved |
| C05 clean | incorrect BASE `len(text)` claim, outcome unresolved | none | citation fields rejected before a candidate | unresolved invalid decision |
| C06 clean | BASE-only non-finding, HEAD unread | none | not reached | unresolved |

Candidate true positives 0, false positives 0, false negatives 3. Promotion true positives 0, false positives 0, false negatives 3. Precision is undefined. Recall is 0/3 over three assessed defect cases. Unattempted cases: 0. C05 is a representation failure of an incorrect unresolved claim, not a correct defect lost at citation validation.

## Descriptive comparison with the archived control

The control is not a paired arm. On that arm, candidate true positives were C01 and C03, the candidate false positive was C05, and the candidate false negative was C02. Both arms promoted nothing, so promotion recall is 0/3 on both. The difference is at candidate formation: this treatment formed none of the two correct candidates the control formed, and it also formed no false candidate. That describes these two runs. It does not by itself prove that the workflow change caused the difference.

## Stop

No further inference is authorized. Adjudication: treatment-adjudication.json (private validation artifact retained locally).
