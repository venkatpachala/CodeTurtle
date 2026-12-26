# Fresh paired native diagnostic: accepted 03B versus accepted 03C

Status: completed as a bounded development diagnostic with one interrupted cell and one arm-budget denial. Owner review required. 2026-12-19. Run `.validation/03c-native-fresh-20261219-2/` (private validation artifact retained locally). The earlier blocked run stays unchanged at `.validation/03c-acceptance-native-20261219/` (private validation artifact retained locally).

This comparison does not establish a defect-quality improvement, exact token safety, or production readiness. Six development cases are not a general result. Historical 00C and post-01.3 negative results are unchanged and were not substituted.

## Outcome

The fresh run used the pinned installed model. The first preregistered request, C01 on 03B, returned HTTP 200 and is both the availability check and the first observation. Generation then continued in the frozen order. No separate smoke request and no automatic retry were issued.

Execution forwarded **47** generation requests: **24** for 03B and **23** for 03C. One further 03B request was prepared and denied locally at the arm cap; it was not forwarded. The 48-request total cap was not exceeded. **46** forwarded requests have a completed answer. The C03/03B fourth request was charged and its response ends mid-stream; that cell was not retried.

Eleven cells have a canonical review result. C03/03B does not. Quality metrics below use those results. The interrupted cell is an operational gap, not a semantic false negative.

| Observation | 03B | 03C |
|---|---:|---:|
| Selected cells | 6 | 6 |
| Forwarded generation requests | 24 | 23 |
| Completed answers | 23 | 23 |
| Forwarded requests with unknown usage | 1 | 0 |
| Locally denied, not forwarded | 1 | 0 |
| Canonical review results | 5 | 6 |
| Interrupted cells | 1 (C03) | 0 |
| Partial reviews | 5 | 5 |
| Completed reviews | 0 | 1 (C06 MERGE) |
| Promoted findings | 0 | 1 |
| True positives | 0 | 0 |
| False positives | 0 | 1 (C05) |
| Assessed missed defects | 2 of 2 | 3 of 3 |
| Unassessed annotated defects | 1 (C03) | 0 |
| Precision | undefined | 0 |
| Recall | 0 on 2 assessed | 0 on 3 |
| Count F1 | 0 on assessed cells | 0 |

Count F1 is `2TP/(2TP+FP+FN)` on the cells that received a canonical result. 03B precision stays undefined because that arm promoted nothing. 03C precision is `0/1`.

## Identity, resources, and token exception

Read-only preflight matched the historical comparator before generation:

- Model `qwen2.5-coder:7b`, digest `dae161e27b0e90dd1856c8bb3209201fd6736d8eb66298e75ed87571486f4364`, quantization Q4_K_M.
- Ollama `0.40.22`. Configured context `8192`. Endpoint `http://172.31.160.1:11434`.
- Sampling on the wire: `temperature` 0.0, `num_ctx` 8192, and the existing per-stage `num_predict` caps. No model or context change.

The preflight snapshot, not a loading guarantee, showed about 3.7 GiB available Windows physical memory, commit headroom of about 9.6 GiB, about 7.2 GiB free on C:, about 6.7 GiB available WSL memory, and 5,920 MiB free GPU memory. The first request succeeded. This run does not explain the earlier HTTP 500.

Token admission stays **UNQUALIFIED**. Server-reported sums over completed answers are 44,985 prompt and 6,094 completion tokens for 03B (23 of 24 forwarded requests; the interrupted request is unknown, not zero) and 46,195 prompt and 6,144 completion tokens for 03C (all 23). Cached prompt tokens were 21,795 and 17,990 on those same completed answers. No request in the saved calls reported `output_truncated`. The largest saved prompt count is 3,604, under 8,192. Post-response counts are not tokenizer or template parity and are not a context-safety proof.

Runtime projections are clean copies of the accepted commits `798b933a5ac492a09c9072e70e8574d20af01ceb` (03B, 707 entries) and `e2d559ca4f6ba90f083a880b364ce1bba249d2b1` (03C, 711 entries). The 03C checkpoint was already present; this continuation did not create another commit or push.

## What the two arms actually sent

Required side-bound source windows were available in the frozen Git objects for every case. Authenticated SDK delivery of those windows is **16/16** in both arms, including the requests that were sent for interrupted C03/03B. Low-level retrieval leads are 6/16 for 03B and 7/16 for 03C where a context ledger exists. 03B authenticated-capture 14 versus 03C 16 is not a capture gain: C03/03B has no context ledger. The audit caveat stands.

Message bodies of the first request are identical for C01, C03, C04, C05, and C06. Only C02's first package differs. 03C adds `lookup` and `capture_status` on the two impact-context items: graph status unavailable, lexical status success, capture status reused. Options, model, and schema match on every paired request that both arms sent.

Later differences on C01, C05, and C06 are the model's own prior text fed into the next prompt, or a request 03B prepared and did not send. C05's first two requests match exactly, including the contract-interpretation prompt. The publication split on C05 is not a different retrieved context pack.

## Per-cell loss accounting

Promoted findings are the only true and false positives. A dropped candidate is recorded as candidate formation, not as a publication.

| Cell | 03B | 03C |
|---|---|---|
| C01 defect | COMMENT / partial. Discovery: removed None check is `fix_consistent`. Correct candidate dropped: citation quote does not match observed source. | COMMENT / partial. Discovery: `unassessed` / no regression. Same correct candidate, same citation drop. |
| C02 defect | COMMENT / partial. Discovery contradicts itself (`potential_regression` and `fix_consistent`) and states no hypothesis. Requirement citation fails. | COMMENT / partial. Discovery suspects `render()` returns `Invalid input`, not the one-argument binding failure. Investigation mentions the new prefix, then citation fails. |
| C03 defect | No result. Investigation text said the `age > 18` change violates the exactly-18 criterion. The verifier stream then begins `refuted` and stops mid-response. Operational interruption. | COMMENT / partial. Discovery unassessed. Correct candidate dropped for a citation mismatch. |
| C04 clean | COMMENT / partial. False candidate about public `size(None)`. Verifier refutation rejected as an invalid response. Not promoted. | COMMENT / partial. No candidate. Requirement prose worries about private `_size` and stays unverified. Not promoted. |
| C05 clean | COMMENT / partial. Discovery selects the byte-length outcome and records `fix_consistent`. Later candidate calls the UTF-8 repair a defect. Citation drops it. | REQUEST_CHANGES / `verified_blocker`. Health stays partial. Same discovery direction. Citation accepts the repair-as-defect claim and policy publishes it. |
| C06 clean | COMMENT / partial. Discovery records no regression. The next requirement request is denied at 24 requests. | MERGE / `complete_no_findings`. Requirement marked verified from bounded source text. No target execution. |

C01 and C03 show the same pattern when a result exists: the required functions are in the model request, a later candidate states the annotated defect, and exact citation binding drops it. C02 evidence is also delivered, including the unchanged `render()` caller, but neither arm states the binding TypeError as the suspected behavior. 03C's extra lookup metadata did not produce a promotion.

C05 is the adverse quality result. Both arms' discovery interpretation of the explicit byte-length example is the HEAD `False` outcome, recorded as consistent with the requirement. A later candidate treats that same change as a bug. 03B's citation gate blocks publication. 03C's citation gate accepts a quote of the encoding change and the review requests changes. The published claim is: the HEAD `permits` function encodes text as UTF-8 before the length check, changing character count to byte length. That describes the repair. The criterion requires byte length. Authenticated source text is not semantic entailment.

C04 does not publish the private-helper concern in either arm. C06 is a completed clean review only on 03C. 03B's C06 discovery agrees there is no regression, then stops because the arm budget is exhausted. That is operational incompleteness, not a found defect.

No arm promoted any of the three annotated defects. 03C's one promotion is a false positive. On the five case pairs with two canonical results, 03C is not better: recall stays zero and C05 adds a published false blocker. C03 cannot be paired.

## Operational record

Controller loss during the original process stopped C03/03B after four charged requests. Recovery continued only the seven cells that had not started, carried 12 and 9 charged requests forward, and did not reset the 24-request caps or extend the original deadline horizon. Completed cells were not rerun. The interrupted response stays a charged request with unknown token counts.

03B C06 then hit the cap. The command still wrote a partial result. Its requirement reason is `model request failed: RuntimeError`.

Reviewer-process samples in `sampled-resources.json` and `sampled-resources-recovery.json` are Linux RSS/CPU observations only. They are not Windows or GPU peaks.

## Checkpoint

The authorized 03C checkpoint remains `e2d559ca4f6ba90f083a880b364ce1bba249d2b1`, parent `798b933a5ac492a09c9072e70e8574d20af01ceb`, tree `9fc53232a9554a3f354358f20a7af93c1d4b5fa5`, 19 members, 711 source entries. Receipt: checkpoint-receipt.json (private validation artifact retained locally). This diagnostic did not stage, commit, or push.

## Smallest next analytical step

Retrieval did not decide these cases. The required windows were in the SDK requests, and five of six first prompts were identical across arms. Another retrieval platform, Graphify extraction change, embedding index, or prompt tune is not justified by this run.

Two bounded inspections follow from the losses, in this order:

1. Citation binding on the saved C01 and C03 verifier requests. Directionally correct defect claims died because the quote did not match the bound observation, including at least one attempt to cite the other side's text. Inspect that mismatch before any gate change. Do not loosen citation validation.
2. A contradiction check before promotion. C05 discovery had already recorded the explicit requirement as `fix_consistent`, and the published finding asserts that same required change is a defect. A future change may refuse promotion when the candidate contradicts that recorded requirement assessment for the same unit. That is a proposal for a separate owner decision. It is not authorized by this report, and it must not weaken verification.

No production edit, prompt change, context-window change, or Phase 04 work follows from this diagnostic.

## Artifacts

- Execution summary (private validation artifact retained locally)
- Mechanical extraction (private validation artifact retained locally)
- Integrity audit (private validation artifact retained locally)
- Cell adjudication (private validation artifact retained locally)
- Independent evaluation (private validation artifact retained locally) — disposition CLEAR; no scorecard claim rejected
- Prediction seal (private validation artifact retained locally)
- Prior blocked diagnostic: [post03C-20261219-native-diagnostic.md](post03C-20261219-native-diagnostic.md)
