# Native quality checkpoint — execution and outcome
Status: **BLOCKED / analytically INCONCLUSIVE**, stopped for owner review. Date2026-12-18. Development diagnostic, not held-out qualification.

## Accepted checkpoint
Created local `vnext/accepted-01.3` at **4ea03a5beb697b1a32bc31f0014f3be0c328b93b**, parent873ba37b403b3ecb98a2d235c9564341403e268b. Message: `Implement Phase 01.3 qualification gate reliability`.

Revalidated607 accepted source entries, five reviewed document hashes, empty index, original branch/base and requested branch availability. Exactly14 approved members committed: six production files (`core/reflector.py`, `core/review/inspection.py`, `core<isolated-runtime>/qualify.py`, `core<isolated-runtime>/review_runtime.py`, `core<isolated-runtime>/verify_loop.py`, `core/verification/source_verifier.py`), three tests (`tests/test_qualification_reliability.py`, `tests/test_qualify_finding.py`, `tests/test_v4_verify_loop.py`), five documents (`docs/vnext/LLD.md`, `ROADMAP.md`, `STATE.md`, `phases/01-foundation.md`, `tasks/01.3-20261218-implementation.md`). Committed STATE bytes come from preserved reviewed STATE-before.md; newer lifecycle working contents were retained. Staged diff, membership and committed hashes were checked. No push, reset, stash, clean or unrelated staging. The index is empty. Untracked user work and historical artifacts remain preserved.

Exact evidence: `.validation/native-quality-20261218/checkpoint-verification.json`, `staged-diff.patch`, `staged-stat.txt`; approved proposal remains `.validation/native-quality-design-20261218/checkpoint-proposal.json`.

## Design, execution and safety
Approved design: [native-quality-20261218-design.md](native-quality-20261218-design.md). Fresh reviewer projection contains178 exact accepted runtime/configuration files with current commit/tree and allowed blobs only. Parent history, excluded document/test/evaluator blobs and historical responses are absent. Source is truthful clean accepted checkpoint. All7671 environment fingerprints and Python binary matched; original00C seal and six input revisions/hashes matched. An initial projection Git warning about missing .gitattributes was resolved before inference by including that exact accepted non-label configuration file; no product edits.

Harness, wrapper, worker and identities sealed before inference. Independent pre-inference review passed. All26 actual isolation/resource checks passed: nonroot, no capabilities, no-new-privileges, read-only source/venv/inputs, no exposed source aliases through writable artifacts, hidden docs/tests/benchmarks/host credentials, masked old venv scratch, no direct/external network, metadata-only relay, accepted commit/source hashes, absent parent history, imports/configuration,3GiB address space,300CPU seconds,256processes,512descriptors,32MiB file size, core0 and512MiB private tmp. Limits are per-process/per-user rather than aggregate cgroup/GPU limits; no aggregate/peak-memory claim.

Original native CLI ran through runpy under existing diagnostic capture. No callback injection or answer substitution. Model qwen2.5-coder:7b, digest dae161e27b0e90dd1856c8bb3209201fd6736d8eb66298e75ed87571486f4364, Q4_K_M; Ollama0.40.22, context8192, temperature0, native output ceilings and shared budgets unchanged. No risk activation, Graphify, target execution, downloads or installations. Maximum12POST attempts/case,72total,160seconds/upstream,600seconds/case,3900seconds/controller enforced with absolute worker and main-thread watchdogs. Two seconds reserved inside controller bound for finalization. Existing runtime retry behavior was not modified; no native retry or experimental repair occurred in this stopped attempt.

Exact host commands, in order (trusted stdlib orchestration only):
```text
/usr/bin/python3 .validation/native-quality-20261218/checkpoint.py
/usr/bin/python3 .validation/native-quality-20261218/prepare.py
/usr/bin/python3 .validation/native-quality-20261218/execute.py
/usr/bin/python3 .validation/native-quality-20261218/evaluate.py
```
Exit statuses respectively0,0,1,0. Project code ran only inside approved Bubblewrap namespace. Additional trusted stdlib preparation inspected/sealed harness and included exact .gitattributes bytes before launch. Full actual prlimit/bwrap argv and cleared environment: `boundary/command.json` and `cases/C01/command.json`; six intended native CLI argv arrays: `.validation/native-quality-design-20261218/commands.json`. Executed C01 CLI uses frozen base0282f72680334c55441ea6acc36e702b9f44d9ad/head9d9b185050c14621d4528b422f8b62432d2b6759, requirement-strategy investigate, max-requirements8,bundle-max4,agent-max-steps4. Fixed order remained C01–C06.

## Operational failure
**The primary agent's broker required every request to carry HTTPformat as a schema dictionary. This assumption was wrong.** Native requirement investigation intentionally calls AIGateway.generate without response_schema at core<isolated-runtime>/review_runtime.py618; ollama_provider.py48 supplies format=None, which the client omits. Output is constrained by the existing prompt/application parser, not this HTTP field. The schema-less request was not model/configuration drift. Independent preflight review also missed this route distinction.

C01 discovery request001 completed. Requirement request002 passed model/context/options checks but failed the added format assertion and was blocked before forwarding. Stop reason: `AssertionError: missing native schema/messages`. Controller stopped at25.670seconds; C01command23.963seconds, exit-9. One upstream request completed, two broker POST attempts counted. No smoke, warmup, retries, repeated cases or post-stop inference. Hard termination prevented canonical result and sidecar finally-export. The15-member prediction seal preserves raw requests, completed streaming response, logs, boundary and command artifacts. Missing sidecar is a measurement limitation, not successful noninterference evidence.

## Six-case comparison
Baseline means original00C; fresh unavailable cells are not zeros or clean reviews.

| Case | Baseline matched/missed | Baseline health / policy | Baseline calls; prompt/output tokens; seconds | Fresh status | Fresh calls; prompt/output tokens; seconds |
|---|---|---|---|---|---|
| C01 |0/1|partial / COMMENT|5;6742/1245;69.319|Operational failure; discovery only|1upstream,2POSTattempts;665/115;23.963|
| C02 |0/1|partial / COMMENT|4;6766/834;49.881|NOT_ATTEMPTED|N/A|
| C03 |0/1|partial / COMMENT|5;6687/1183;66.761|NOT_ATTEMPTED|N/A|
| C04 |N/A scoped control|completed / COMMENT|2;2369/658;42.847|NOT_ATTEMPTED|N/A|
| C05 |N/A repair control|partial / COMMENT|5;7787/1295;79.843|NOT_ATTEMPTED|N/A|
| C06 |N/A scoped control|completed / MERGE|3;3626/766;66.142|NOT_ATTEMPTED|N/A|

Baseline:0matched/3missed annotated defects;0published/unmatched findings, precision undefined (zero predictions), recall0/3. Count-form F1=2TP/(2TP+FP+FN)=0 with denominator3, despite undefined precision. Additional valid/incorrect/duplicate/unresolved published findings0 in original completed output. Fresh matched/missed/additional-valid/incorrect/duplicate/unresolved published finding counts, precision, recall and F1 are **unavailable**: no completed canonical review. Do not count C01/C02/C03 as analytical false negatives. No full-suite conditional performance estimate is valid.

Baseline had2completed/4partial reviews,1MERGE/5COMMENT/0blocking,24calls,33977prompt/5981completion tokens,374.793summed case seconds. Fresh has0canonical results,1operational failure,5not-attempted; completed/partial review health, MERGE/COMMENT/blocking and promotion are unavailable. These unequal workloads do not establish speedup or regression.

## Observed reasoning and branch-specific loss
C01 discovery saw the original explicit requirement `size(None) returns zero rather than raising`, correctly directed removal of the None guard, and pinned structural context. It answered behavioral_delta=`fixed`, outcome=`fix_consistent`, hypothesis=null. This is semantically incorrect: HEAD directly calls len(None) rather than returning zero. This conclusion uses frozen source and previously validated original labels, not newly executed target code. The response is JSON and consistent with the requested shape/references; schema validity does not prove semantic truth. No raw hypothesis was emitted. This repeats the original C01 native discovery weakness; one answer cannot establish a general model regression or an improvement.

The requirement-recovery branch constructed original R1 and both complete BASE/HEAD source observations, with correct immutable Git/file/excerpt hashes and shared snapshot identity, context_gaps=[]. Offline evaluation independently authenticated those against frozen Git bytes. That packet was blocked before the model saw it. No requirement decision or candidate resulted in persisted output. Backend validated-hypothesis counts, candidate retention, qualification/reflection outcomes, EvidenceContext propagation, final verification protocol/semantics, refutation authentication and promotion are NOT_OBSERVED. The accepted01.1–01.3 changes were therefore not measured end-to-end.

C01 branch losses: native assessment→observed model reasoning error; requirement recovery→operational broker rejection; downstream qualification/verification/promotion→unknown. C02/C03 branch loss is NOT_ATTEMPTED due controller stop, not a model rejection. Controls C04–C06 have no fresh outcome. Baseline branch ledger remains unchanged: C01/C03 discovery loss recovered by requirements then lost at final validation; C02 imprecise native proof and separate requirement citation failures. No fresh result can update those historical outcomes.

## Usage and cold loading
One completed response reports665prompt/115completion tokens,cached0. Server total21.5600143s,load13.9709052s,prompt evaluation0.644141s,generation6.912106s. Upstream wire21.629385s; command23.963s; controller25.670s includes boundary/setup/stop handling. Pre-request model metadata showed no loaded model. Reported load duration is observable cold-loading overhead, not measured peak GPU/RAM. Baseline followed its own smoke/warm state; no comparable whole-review latency exists. Blocked request002 generated no upstream usage; unattempted cases have N/A usage, not measured zero review cost.

## Evaluation and integrity
Predictions were sealed before evaluator annotation access. Evaluator verifies every member first, then reads original labels separately; labels/answers were never in reviewer projection or mounted Git history. No old evaluator was run: it hardcodes zero findings/old SHA. New artifact-only parser does not import reviewer or target code. Since no final findings exist, one-to-one final adjudication has no completed-review population; do not invent TP/FP counts. Independent ct_eval_auditor_native and ct_protocol_review confirmed failure classification, raw discovery semantics, counters, usage, source availability and unavailable metrics. See `.validation/native-quality-20261218/independent-evaluation.md`, `evaluation.json`, `comparison.csv`, `defect-loss-ledger.json`, `prediction-seal.json`, `execution-summary.json` and final integrity manifest.

## Architecture and learning checkpoint
Producer/consumer contracts matter at transport boundaries: a prompt-structured producer may intentionally omit provider-enforced format; the harness must preserve that, not impose a stronger schema. Offline contract checks must cover each actual request family before expensive inference. Citation authenticity answers where evidence came from, not whether a conclusion follows. Discovery can lose a lead even when the diff and requirement are present; independent requirement investigation is a recovery branch, which was operationally blocked here. Qualification admission and authenticated final refutation occur later and cannot repair a lead never emitted by discovery. Hard fail-stop protects scope but can prevent in-process finally-based telemetry export, so raw transport captures remain the only surviving observations in this run.

Interview questions: (1) Why is a JSON-valid fix_consistent answer wrong? Its conclusion contradicts direction and public contract; schema only validates structure. (2) Why not call unattempted defects false negatives? No analytical review ran; availability and reasoning denominators differ. (3) Why does accepted Git commit not expose oracle labels? Projection exports only accepted commit/tree and allowlisted production blobs; excluded blobs and parent objects are absent and independently checked.

## Prioritized remaining weaknesses and owner boundary
1. **Measurement blocker, confirmed:** overstrict broker contract; a separately authorized future attempt needs offline coverage of both HTTPschema and schema-less native request families. No harness correction or rerun performed after stop.
2. **Reasoning weakness, observed once:** directional removed-guard interpretation still wrong despite explicit requirement/diff. Investigate more broadly only with later authorization; do not tune on this case or attribute failure to transport.
3. **Observability limitation, confirmed:** fail-stop kill loses in-memory sidecar export; retain raw requests/responses and mark absent stages unknown. No new telemetry platform proposed.
4. **Unmeasured accepted behavior:** qualification, transport and final provenance safeguards remain deterministically validated but without new end-to-end analytical outcome evidence.

Original remaining01C attempt/survivor trace/quota closure and01D patch reconciliation/reviewer identity work remain outstanding. ROADMAP/foundation plan unchanged; no new01.4. No corrective production changes, tuning, phase transition or additional inference. Stop for owner review; experiment remains BLOCKED, not completed or accepted.
