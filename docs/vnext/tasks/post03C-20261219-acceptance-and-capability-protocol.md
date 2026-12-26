# Post03C acceptance evidence and frozen-packet protocol

Status addendum, 2026-12-19, after the text below was written: the owner accepted the corrected six-case native baseline as a completed negative quality diagnostic. Preserved results: 6/6 completed, 20 forwarded requests, 0 true positives, 0 false positives, 3 assessed false negatives, precision undefined, recall 0/3. Native analytical quality is not accepted. The unchanged pipeline was not repeated. The optional investigator lane was implemented and deterministically tested. Its comparison protocol is [post03C-20261219-investigator-comparison-protocol.md](post03C-20261219-investigator-comparison-protocol.md) and has not been run. No inference and no Phase 04 follow from this addendum. The sections below remain the earlier protocol text.

Status addendum, 2026-12-19, after the text below was written: the owner accepted the 15-member implementation as deterministic validation only, and separately authorized the 33-request run. That run completed under `.validation/post03c-capability-20261219/`. The owner then accepted that run with its original scores. A separate binding-boolean note records 1/3 strict structured correctness and 3/3 correct binding booleans and does not replace the preregistered 1/3 score. The corrected six-case native baseline was then authorized and completed under `.validation/post03c-corrected-native-20261219/`. The 12 historical cells were not rerun. The investigator and Phase 04 were outside that addendum. The sections below are the preregistered protocol and are unchanged.

Status addendum, 2026-12-19, after the text below was written: the owner accepted the 15-member implementation as deterministic validation only, and separately authorized the 33-request run. That run completed under `.validation/post03c-capability-20261219/`. The sections below are the preregistered protocol and are unchanged.

Status: OpenCodeReview comparison accepted as a read-only reference study. The 1,170-pass expectation and citation corrections are verified against their sealed receipts and are **not accepted**. No inference, checkpoint, commit, or production edit was made for this protocol. 2026-12-19.

## OpenCodeReview study

Accepted as a read-only reference with the limitations in [post03C-20261219-opencodereview-comparison.md](post03C-20261219-opencodereview-comparison.md). Pinned upstream `alibaba/open-code-review@0ec4f613d66e1d291b7d424f154235bebafc58bb`, Apache-2.0. It authorizes no investigator implementation and no Phase 04 work.

## 1. Unaccepted corrections — evidence for acceptance

Head is still `e2d559ca4f6ba90f083a880b364ce1bba249d2b1`, tree `9fc53232a9554a3f354358f20a7af93c1d4b5fa5`, branch `vnext/01d-input-identity`. The index is empty. This check did not re-run the suite. It re-read the sealed JUnit files and re-hashed the implementation inventory.

### What changed relative to the accepted checkpoint

Seven code and test paths differ from `e2d559ca`. Six production files were reviewed and their current bytes match `independent-source-final-hashes.json`:

| Path | Role |
|---|---|
| `core/verification/pure_contract.py` | `TransitionMapping`, `qualify_transition`, `validate_current_expectation` |
| `core/verification/citation_catalog.py` | new `build_catalog`, `selection_schema`, `materialize` |
| `core/verification/source_verifier.py` | gates generic fallback; materializes selections; keeps `validate_finding_decision` |
| `core/domain/finding_verification.py` | current-record reconstruction of selections and expectation obligations |
| `core<isolated-runtime>/models.py` | `ReviewResult._validate_contract_links` rechecks expectation eligibility |
| `core<isolated-runtime>/review_runtime.py` | final native call uses the request-specific selection schema |

Tests and fixtures that match the sealed inventory: `tests/test_analytical_reliability.py`, `tests/fixtures/analytical_reliability/eleven-quote-mismatches.json`, `tests/fixtures/analytical_reliability/c05-saved-record.json`, `tests/test_00c_diagnostic_replay.py`, `tests/test_gateway_http.py`. `docs/vnext/LLD.md` and `docs/vnext/ROADMAP.md` match the sealed inventory. `docs/vnext/STATE.md` has drifted since that seal because later lifecycle notes were appended. The six production files and the tests have not drifted.

`git diff --stat e2d559ca` on the previously tracked code is 10 files, +188/−20, covering the five modified production files, two tests, and three docs. `citation_catalog.py`, `test_analytical_reliability.py`, and the two fixtures are untracked additions. The implementation manifest lists these 15 members and says it is not a checkpoint authorization. Full receipt: final-integrity.json (private validation artifact retained locally). Accepted source outside those paths remains the 704 preserved entries of the 711-entry checkpoint. The validated projection for the suite was 715 entries.

### Deterministic results already sealed

| Run | Collected | Failed | Errors | Skipped | Meaning |
|---|---:|---:|---:|---:|---|
| `red-v2` | 2 | 2 | 0 | 0 | Fail-before: unbound and unmatched claims reached `VERIFIED` on the old path |
| `full-v1` | 1170 | 5 | 0 | 8 | Historical protocol pins and one real signature-scope regression; later fixed |
| `focused-v6` | 212 | 0 | 0 | 0 | Final focused regressions |
| `evaluation/independent-v4` | 51 | 0 | 0 | 0 | Overlaps the suite; not an extra 51 |
| `full-final` | 1178 | 0 | 0 | 8 | **1,170 passed**. Five Docker skips and three dedicated evaluation-module skips |

Independent source review final re-check is **CLEAR** for the six production hashes only. Later edits would need a new review. The neutral requirement interpreter is still fallible.

### Controls these tests actually cover

Generalized, not case-specific rules:

- Eleven saved quote/range mismatches stay invalid on the legacy quote path and materialize only from an explicit evidence selection.
- Unknown, forged, stale, wrong-side, wrong-catalog, wrong-owner, and wrong-attempt IDs reject.
- Eligible claims with no exact input, or with an input the sampler did not map, stay unresolved and cannot use the generic supported route.
- A missing optional bundle does not drop the expectation obligation.
- An ambiguous symbol does not expose an unrelated operation.
- A signature change with an unchanged caller stays on the existing generic investigation path.
- The saved C05 expression-only claim stays unresolved instead of becoming a blocker.
- An earlier `fix_consistent` opinion does not veto a later exactly mapped supported transition.
- Different inputs and scopes are not reused as one qualification.
- Historical diagnostic replies stay on the original verifier and schema. Scripted SDK responses test the new wire format only. They are not native model evidence.
- `validate_finding_decision` still enforces the exact trigger, the HEAD operation, active HEAD refutation, reachability, and BASE attribution. Uncertain candidates are still not comments.

These passes do not establish defect recall, precision, or token safety. Exact token admission remains unqualified. No native comparison has been run on this projection.

**Acceptance of this implementation is still required.** No checkpoint will be created until that acceptance names this inventory.

## 2. Frozen-packet capability protocol — not authorized to run

Purpose: measure four analytical capabilities of the installed `qwen2.5-coder:7b` model on complete authenticated packets, with oracle labels hidden. This is not a review-pipeline run and not an investigator ablation.

### Identity gate

Before any generation, read-only preflight must match:

- Model `qwen2.5-coder:7b`, digest `dae161e27b0e90dd1856c8bb3209201fd6736d8eb66298e75ed87571486f4364`, Q4_K_M.
- The same Ollama endpoint and server version recorded by the fresh diagnostic, context `8192`, temperature `0.0`, existing `num_predict` ceiling.
- No download, no model switch, no context change.

A mismatch stops the experiment. The first request is the load check and the first scored answer. A load or resource failure stops the run with no retry. A later provider error scores that cell unresolved and stops the remaining cells, also with no retry.

### Packets

Ten packets. Each reviewer mount contains only that packet’s authenticated BASE and HEAD source, the applicable requirement text, and a side-labeled evidence catalog. The catalog includes the sufficient HEAD or caller span and at least one wrong-side or irrelevant ID. Oracle files, case labels, and expected answers stay outside the mount.

Development packets are the original C01–C06 fixtures. Generalized packets use different names and files so a rule cannot key off `permits`, `size`, `greet`, or `render`:

| ID | Role |
|---|---|
| G-repair | Required byte-length repair. HEAD matches the requirement. Positive behavior control. |
| G-regression | The inverse change. HEAD breaks the same kind of requirement. Negative behavior control. |
| G-binding | Unchanged caller, new required parameter. Negative binding control. |
| G-bind-ok | Unchanged caller and unchanged signature. Positive binding control. |

### Four isolated questions

Each question is one stateless request. The answer to one question is not shown to the next. Production review prompts are not edited. The four task texts are frozen in the experiment directory before the first request and are not revised after any answer.

1. **Expectation.** Given the requirement and both sides, state the required outcome for one concrete input and the BASE and HEAD outcomes. Do not reveal the gold outcome.
2. **Binding.** Issued only for C02, G-binding, and G-bind-ok. State the caller expression, the callee parameters, and whether the call binds. Packets without a caller are not given this question and are not scored as binding misses.
3. **Evidence ID.** Select one catalog ID and side that quotes the changed behavior or the call. The backend checks the ID. The model does not write the quote.
4. **Verdict.** Given the requirement and the already computed BASE/HEAD outcomes for that input, say whether the change violates the requirement. The gold defect label is not included.

### Budget

**33 generation requests, hard cap 33.**

- Expectation, evidence ID, and verdict for 10 packets: 30.
- Binding for 3 packets: 3.

There is no retry reserve and no repair turn. Thirty-three is the smallest count that keeps every development case, one positive and one negative generalized behavior packet, one positive and one negative binding packet, and four separately scored capabilities. Cutting a task would mix that capability into another question. Cutting the generalized packets would leave only the six development cases.

Token admission for this run would be **UNQUALIFIED**. Server-reported usage is stored as reported. Missing usage stays null.

### Scoring

Score the four capabilities on their own denominators. A protocol error, truncation, or missing answer is unresolved, not incorrect. A wrong evidence ID is a citation miss even if the verdict is right. A correct ID does not make the verdict correct.

Do not compute a single review precision or recall from this run. Do not compare it with the historical 0/3 promotion result as if it were the same task. Scripted responses are not accepted as results.

Preserve raw requests, responses, usage, errors, and the preregistered key outside the reviewer mount.

## 3. Later runs, each still unauthorized

After this implementation is accepted **and** the frozen-packet run is separately authorized and finished:

1. Run the corrected native pipeline on the original six cases and all 12 historical cells. That becomes the corrected native baseline. Keep the historical 03B/03C results unchanged, including the interrupted C03/03B cell. Reuse the existing 24-request arm cap and 48 total, context 8192, and unqualified token admission. No investigator loop in that run.
2. Only after that baseline exists, consider the bounded investigator ablation: same model, same packets, same admission limits, and the same final verification gates. Planning stays off unless a later protocol adds it inside the same cap.

No Phase 04 work, retrieval change, or checkpoint is included in those later steps.

## Stop

Owner decisions still open:

- Accept or reject the 15-member, 1,170-pass correction as implemented.
- Separately authorize or reject the 33-request frozen-packet protocol.

Neither decision has been executed.
