# Bounded investigator native comparison

Status: one authorized treatment executed and stopped for owner review, 2026-12-19. The 37-pass scripted validation was accepted as preliminary evidence to run this experiment. It is not production qualification and it is not a native analytical improvement. Native analytical quality is not accepted. No default-route change, production checkpoint, clean-branch update, Phase 04 work, or further inference follows from this run.

## What was run

One investigator arm, `--discovery-protocol investigator`, cases C01 through C06 in that order. The supervisor is `.validation/post03c-investigator-native-20261219/execute_investigator.py`. It copied the corrected-baseline broker, budgets, isolation, and caps: context 8192, temperature 0, `num_predict` in {400, 1100, 1400}, source rules left at their default enabled setting, 4 agent steps, hard cap 24, per-request 160s, case wall 600s, controller 3900s. Planning stays disabled in the lane. Oracle labels and capability answers were not mounted. The archived control directory was not written.

The first shell start looked for the supervisor in the project root, found no file, and forwarded nothing. The supervisor then ran once from its run directory. That is the scored attempt.

## Implementation authentication

Host HEAD remained `e2d559ca4f6ba90f083a880b364ce1bba249d2b1` with an empty index. The reviewer projection started from the corrected runtime commit `b6f17c48dc81535421a8406ac16c6dcc896fe838`. Against that runtime, 183 listed files were byte-identical. Three listed files changed, and one file was added:

| Path | Change |
|---|---|
| `cli/commands/local_review.py` | Optional `--discovery-protocol`, default `semantic`. |
| `core/agent/bundle_agent.py` | Investigator protocol, planning-off prompt version, existing investigation budget lane. |
| `core<isolated-runtime>/review_runtime.py` | Opt-in lane. The requirement-investigator model loop is skipped only when that lane is selected. |
| `core/agent/bounded_investigator.py` | New. Planning disabled. Tools are the existing source and call tools. |

Citation materialization, expectation qualification, source verification, reflection, promotion, and the none-len rule file were byte-identical to the corrected runtime. C01, C02, and C03 corrections were not implemented. Receipt: implementation-authentication.json (private validation artifact retained locally).

Boundary isolation checks all passed, with 0 generation posts. The projection hashes matched the experimental manifest.

## Archived control, scored before this run

The control reconciliation was written before the supervisor started: control-candidate-scores.json (private validation artifact retained locally). The control artifacts were not modified. This is the archived corrected arm, not a newly paired arm. Server usage still sums to 43285 prompt tokens, 6485 completion tokens, and 20/20 `done_reason=stop`.

| Case | Raw hypothesis | Typed candidate | Where it stopped | Published | Promotion |
|---|---|---|---|---|---|
| C01 defect | correct | true positive, source `agent` | evidence selection: wrong-side citation labels, two `verification:final` calls | none | false negative |
| C02 defect | incorrect `Invalid input` return | false negative | discovery, before a matching candidate | none | false negative |
| C03 defect | correct structured fields | true positive, source `agent` | qualification: no exact supported invocation, outcomes and operation mapping; no `FindingVerifier` call | none | false negative |
| C04 clean | incorrect private-helper concern, no candidate | none | requirement text only | none | unresolved |
| C05 clean | incorrect UTF-8 defect | false positive, source `agent` | qualification withheld it | none | not a false positive |
| C06 clean | correct non-finding | none | verified requirement | none | verified non-finding |

`python-none-len-v1` abstained on the agent candidates. No source-rule discovery is attributed to either arm. Candidate counts: 2 true positives, 1 false positive, 1 false negative. Promotion counts: 0 true positives, 0 false positives, 3 false negatives. Precision is undefined. Recall is 0/3 over 3 assessed defect cases and 0 unattempted cases. C01 and C03 are correct reasoning lost after candidate construction. C02 is wrong reasoning.

## Treatment result

Forwarded generation requests: 0. The 24-request cap was not reached and was not exhausted.

C01 is `FAILED_OPERATIONAL`. Exit code -9. No `result.json` and no diagnostics. The product sent one local `POST /api/chat` with model `qwen2.5-coder:7b`, `stream` true, `tools` empty, `num_ctx` 8192, `temperature` 0, and `num_predict` 1100. `format` was absent because `run_bounded_investigator` calls `_complete` without `response_schema`, and the Ollama provider omits `format` in that case. The preserved broker rejects a missing schema unless `num_predict` is 1400. It did so in 0.000354s, before `attempt()` and before the upstream worker. Prompt, completion, and cached tokens are 0. The prompt text began with the planning-disabled investigator instruction.

C02, C03, C04, C05, and C06 are `NOT_ATTEMPTED`. The reason is the controller fail-stop after that wire rejection. They are not analytical misses.

| Layer | Treatment |
|---|---|
| Raw hypothesis | not observable |
| Typed candidate | not reached |
| Authentication and structured representation | not reached |
| Evidence selection | not reached |
| Qualification | not reached |
| Final verification | not reached |
| Published finding | not reached |

Candidate true positives, false positives, and false negatives are not zero. They were not produced. Promotion true positives, false positives, and false negatives are likewise not computed. Recall is not 0/3. The recall denominator is 0 assessed defect cases. No unmatched published finding exists. No source-rule finding exists.

## Descriptive comparison

The control completed six analytical cases and promoted nothing. This treatment completed no analytical case. That difference describes a wire-contract stop, not a change in hypothesis quality. It does not show that the investigator reasons better or worse than staged discovery. It does not establish a cause beyond the recorded request shape.

The product code was not edited after the refusal. The case was not rerun. `vnext/consolidated` was not updated.

## Stop

No further inference is authorized by this result. Adjudication: treatment-adjudication.json (private validation artifact retained locally). Raw wire: `.validation/post03c-investigator-native-20261219/cases/C01/wire/001/`.
