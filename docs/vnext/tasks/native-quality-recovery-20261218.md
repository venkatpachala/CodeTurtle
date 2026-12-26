# Native quality experiment recovery — harness correction and six-case results
Status: **EXECUTION AND EVALUATION COMPLETE; owner review pending**. Task native-quality-recovery-20261218,2026-12-18. Development diagnostic only.

The corrected harness completed all six fresh reviews. **No observed end-to-end analytical improvement:** baseline and accepted reviewer both matched0of3 annotated defects, missed3, and published0findings. Evidence transport is visibly exercised, but model reasoning/citation failures still prevent correct promotion. This is not a held-out benchmark, general recall estimate, production qualification or isolation of causal effects from01.1/01.2/01.3.

## Authorization, preservation and reviewer identity
Owner accepted checkpoint `4ea03a5beb697b1a32bc31f0014f3be0c328b93b`, branch `vnext/accepted-01.3`, and accepted the interrupted experiment as BLOCKED/analytically INCONCLUSIVE. Neither checkpoint nor old report/artifacts were modified. All494old-run files are individually fingerprinted and verified; original00C inputs/labels/results remain frozen. No automatic commit, staging, push, reset, stash, clean or phase transition.

New unique run: `.validation/native-quality-recovery-20261218/`. All607accepted source entries,178projected runtime/configuration files,7671environment entries/Python binary and original six frozen Git revisions/requirements/diff hashes verified. Source projection contains only accepted production/configuration files and minimal accepted Git commit/tree/allowed blobs; excluded blobs and parent history unavailable. All6canonical results report accepted commit and dirty=False. Historical venv scratch is masked. Existing stale editable metadata, extra distributions, clean-lock reconstruction and Docker qualification limitations remain unchanged.

## Exact harness defect and correction
The old broker required `isinstance(payload.get('format'),dict)` universally. Actual `complete_requirement_stage` in `core<isolated-runtime>/review_runtime.py:618` calls AIGateway.generate without response_schema. `core/gateway/providers/ollama_provider.py:48` supplies format=None, and Ollama client serialization omits it. The native requirement output remains prompt/application-validated through RequirementDecision; omission is intentional, not drift.

Corrected `validate_payload` accepts omitted/null format only with the native1400output ceiling. Present format must remain an object JSONschema with nonempty properties. It preserves exact model,stream=True,context8192,temperature0 and400/1100/1400caps. Native user/content messages, empty/absent tools, unchanged keep_alive, allowlisted top-level/options fields, finite JSON and duplicate-key rejection are checked. Strings/lists pretending to be schemas, schema omission at discovery1100, changed options and unauthorized tool payloads are rejected. No prompt-content-based stage inference or payload rewriting. No production schemas/prompts/provider behavior changed.

Route/framing checks are shared with the live handler. Blocked-attempt accounting is recorded before payload validation. Existing12per-case/72total counts,2MB request/response limits,160second absolute upstream deadline,600second case deadline,3900second controller bound, isolation and target execution prohibition remain intact. Supervisor reserves2seconds within3900for finalization.

Exact diff: `.validation/native-quality-recovery-20261218/corrective-diff.patch`. Tests: `test_harness.py`, `offline-tests/results.json`, `offline-tests/fixture-manifest.json`. Scope is new experimental harness/artifacts plus authorized lifecycleSTATE update only.

## Deterministic red/pass and preflights
**80checks passed,0failed,0inference calls**. Exact previously blocked valid request SHA25699ecbcc5b467dde06783c396279d06e216b73c0789891df223a3f6b6b70979cb produces expected failure under original validator (`missing native schema/messages`) and passes corrected validator. Original validator and request remain immutable.

Coverage:25actual archived request structures plus12explicit families: discovery; hypothesis/proof; requirement investigate/verify; final verification; neutral contract interpretation/current ContractAnswer; assessment/proof/requirement-format/final-protocol repair; explicitnull requirementformat. Archived request repair bodies are offline fixtures only, never responses to actual reviewer. Negative cases cover wrongmodel,stream/context/temp/caps, extraoptions, malformed messages/formats/JSON, nonfinite/duplicatekeys, tool/keepalive changes, unauthorized routes/framing/size, case/total/preflight/deadline budget gates. A trusted sleep subprocess verifies actual absolute watchdog termination without inference.

Independent pre-inference read-only review passed.49harness/test/identity members sealed before launch. All26actual namespace/resource checks passed before anyPOST: readonlysource/venv/inputs/root, hiddenlabels/docs/tests/benchmarks/history/credentials/oldvenvscratch, correct import origins/source hashes/acceptedcommit, nonroot/no capabilities/no-new-privileges, no direct/external network, permitted metadata relay,3GiB per-processAS,300CPU seconds,256processes,512descriptors,32MiB file,core0,512MiB private tmp. These are not aggregate cgroup/GPU or measured peak-memory bounds.

Preparatory transparency: source projection Git object assembly emitted a nonfatal .gitattributesMissing warning before all allowed blobs were installed; final projection status/stderr and all integrity checks passed. Initial seal-list construction mixed relative/absolute Paths and raised ValueError before writing/launch; corrected during preparation. These were not failed live protocol/resource checks or inference attempts. During evaluation, exact requirement-dict comparison initially rejected omitted original context_paths versus backend default[] forC03; evaluator now normalizes only that documented empty default, retaining exact original fields/hash. No production assertion or result was weakened.

## Actual experiment and commands
Model qwen2.5-coder:7b,Q4_K_M,digest dae161e27b0e90dd1856c8bb3209201fd6736d8eb66298e75ed87571486f4364; Ollama0.40.22 at http://172.31.160.1:11434; context8192,temperature0. Originalnative review-local CLI, requirements/snapshots, prompts, stage ceilings, budgets and diagnostic sidecar. Six fixed sequential casesC01–C06, one fresh review each. All24responses generated live for corresponding requests. No old discovery answer reuse, smoke, warmup, transport retry, experimental repair call, dependency install, model download, context/prompt change, risk activation, Graphify or target execution.

Trusted stdlib host commands:
```text
/usr/bin/python3 .validation/native-quality-recovery-20261218/prepare.py
/usr/bin/python3 .validation/native-quality-recovery-20261218/test_harness.py
/usr/bin/python3 .validation/native-quality-recovery-20261218/execute.py
/usr/bin/python3 .validation/native-quality-recovery-20261218/extract.py
/usr/bin/python3 .validation/native-quality-recovery-20261218/authenticate.py
/usr/bin/python3 .validation/native-quality-recovery-20261218/score.py
```
Successful final exits0; evaluator authenticate initially exited1for the empty-default representation mismatch documented above, then passed. No inference rerun. Source/project code ran only inside approved namespace. Exact actual prlimit/bwrap command/environment are in `boundary/command.json` and each `cases/Cxx/command.json`; six exact CLI argv arrays are the unchanged `.validation/native-quality-design-20261218/commands.json`. Wrapper invokes cli.main via runpy under capture; no injected callbacks. Whole execution396.836seconds; summed case commands394.164seconds. All24POSTs forwarded/completedHTTP200/workers0; per-case5/4/5/2/5/3, no boundaryPOSTs, noerrors. All24budget reservations/provider attempts/modelrequest/response counts agree. Existing bounded native repairs occurred: one requirement-format repair inC02, one final-protocol repair each inC01/C03/C05; no extra experimental repairs. All6sidecars recorded,0dropped events/collection errors. Execute/sandbox records disabled/skippedflag_off.

## Baseline versus current
| Metric | Original00C | Accepted01.3 fresh |
|---|---:|---:|
| Selected / canonical results |6/6|6/6|
| Matched / missed annotated defects |0/3|0/3|
| Published findings |0|0|
| Additional valid / incorrect / duplicate / unresolved published |0/0/0/0|0/0/0/0|
| Precision |undefined,zero predictions|undefined,zero predictions|
| Recall |0/3=0|0/3=0|
| Count-form microF1 |0|0|
| Native hypotheses / pipeline candidates |1/3|1/3|
| Relevant requirement candidates / incorrect control candidates |2/1|2/1|
| Completed / partial reviews |2/4|2/4|
| MERGE / COMMENT / blocking |1/5/0|1/5/0|
| Model calls |24|24|
| Prompt / completion tokens |33977/5981|41356/6190|
| Cached prompt tokens,subset of prompt count |10254|12770|
| Summed case seconds |374.793|394.164|

F1=2TP/(2TP+FP+FN)=0/3, defined despite precision undefined. Zero published findings is not perfect precision, nor absence of wrong hypotheses. No unmatched findings require novel-defect adjudication; scoped controls do not imply entire repositories are universally clean. All six commands completed operationally; four product reviews explicitly partial. There are no fresh unavailable/unattempted cases to misclassify as analytical misses. Interrupted experiment remains a separate operational failure, not included in these scores.

| Case | Gold/control; current outcome | Baseline calls;prompt/output;seconds | Current calls;prompt/output;seconds |
|---|---|---|---|
|C01|defect missed;partial COMMENT|5;6742/1245;69.319|5;8004/1409;100.327|
|C02|defect missed;partial COMMENT|4;6766/834;49.881|4;9014/826;57.470|
|C03|defect missed;partial COMMENT|5;6687/1183;66.761|5;7998/1229;74.183|
|C04|scoped control;completed COMMENT|2;2369/658;42.847|2;2369/658;37.834|
|C05|repair control;partial COMMENT|5;7787/1295;79.843|5;10345/1302;78.780|
|C06|scoped control;completed MERGE|3;3626/766;66.142|3;3626/766;45.570|

Prompt tokens increased7379(+21.72%), completion209; elapsed sum increased19.371seconds(+5.17%). Seven downstream evidence-bearing requests and new replies are observable costs, not isolated causal attribution. Case1pre-metadata had no loaded model: first request load11.9925792seconds; total reported load across24requests12.5303189seconds. Remaining cases had model loaded. Original baseline followed its original smoke/warm state. Do not infer general latency regression or subtract speculative normalized times. Peak GPU/RAM,cost and sampling confidence unknown; one small fixed-order run has no significance/generalization claim.

## Per-case reasoning and branch-specific loss
**C01 — removed guard.** Native discovery sees explicit size(None)=0 and removedBASEguard but emits fix_consistent/hypothesisnull: incorrect direction/contract interpretation. Requirement investigate and independent verify correctly recover a candidate: expected0,actual`raises`,trigger`None`. Reflector retains it, positioner anchorsHEADline2; qualification does not semantically refute it. Narrow none/len source rule abstains claim_shape_unsupported; its supported claim form requires Error/TypeError and concrete trigger, not an inferred exception/invocation from these ambiguous strings. Final verification receives original R1/source/origin, but twice says refuted while prose explicitly describes reachable TypeError. Its range1–2 quote contains onlyline2; BASEquote contains escaped literal backslash-n. Exact citation gates reject both. Typedrecord invalid_response/unresolved, candidate uncertain; no authenticated disproof or promotion. Native first loss=discovery; recovery terminal loss=final verification/citation production. Existing gates must not be weakened or contradictory prose auto-promoted.

**C02 — changed signature, unchanged caller.** Discovery emits one imprecise return-value lead `Invalid output` instead of missing-argumentTypeError from unchanged render→greet call. Proof receives original requirement, full authenticated api/client captures including import, selected unchanged caller and no required gaps; still returns violation_refuted while its explanation merely describes changed behavior. Model-provided return values do not establish actual behavior. Record semantic_check not_established/dispositionunresolved; no candidate. Requirement investigation plus its native format repair both fail exact citation validation, statuserror. Native first weakness=imprecise hypothesis, terminal proof; separate requirement loss=citation validation. Unresolved hypothesis remains visible. Complete caller transport does not mean general dispatch resolution exists or model reasoning succeeded.

**C03 — exactly18 boundary.** Discovery explicitly sees `>=18`→`>18` and exactly18criterion, still fix_consistent with no hypothesis. Requirement branch correctly recovers True→False at can_register(18), reflector/qualification retain it. Originalcriterion and authenticated captures reach final model. Existing pure-contract parser accepts keyword-call inputs, so positional trigger is outside its supported path; no invented arguments or executable check added. Final model twice says refuted/equivalent_behavior while prose explains False violates the criterion, with empty countercitations. Relational validator rejects unsupported refutation; canonicalverdict unresolved and original lead retained. Native first loss=discovery; recovery terminal loss=final decision/protocol. No resource deferral.

**C04 — protected private helper.** Public size retains an activeHEADguard before calling _size, satisfying scoped public contract. Native assessment has no defect lead; requirement model nonetheless raises private direct-call concern contrary to declared private precondition/publicscope, outcomeunresolved. No candidate; producthealthcompleted but unresolved requirement causes deterministicCOMMENT. This matches baseline and is unnecessary concern/abstention, not a missed gold defect or sound final refutation. Authentic citations do not settle applicability.

**C05 — UTF8 repair.** Existing neutral anonymous specification choice uses bounded fact (éhas2UTF8bytes,limit1) and correctly choosesHEADFalse. Requirement investigation and verify nevertheless treat the move to UTF8bytes as a regression, setting old character-count expression as expectation despite original byte criterion. Candidate survives structural/reflection admission, carries originalcriterion and two boundedfactrefs; no semantic truth is implied by that admission or authority reference. Final model twice supports the incorrect allegation, not just a transport/format error. Its quote/range/escaping is invalid, preventing publication. Zero findings here depends on legitimate citation rejection, not sound semantic refutation; fixing only citation production without semantic consistency could expose a false finding. Native reasoning is correct; requirement branch first loss=expectation/repair interpretation.

**C06 — preserved guard.** Both revisions preserve Noneguard; parentheses around len preserve behavior. Native no-defect assessment and requirement satisfied decision/verification are consistent with scoped source/label; no candidate, no unresolved lead, completedMERGE. This is not a proof of correctness for arbitrary inputs/repositories.

## Evidence, provenance and architecture
Artifact-only authentication checks all14persisted observations against frozen Git revision/file/excerpt/range bytes. Seven downstream packets (C02proof002; C01/C03/C05final004–005) contain exact original criteria/sourcehash/authority, source refs and allegation origins, no required evidence gaps. C05has2boundedfact references. `evidence-authentication.json` documents only empty context_paths default normalization; no semantic authority inferred from models. All six first-stage requests exactly match their original baseline stage requests; downstream content intentionally differs. No archived answers were replayed.

Execution flow: sealed GitSnapshotProvider→ReviewIntent/SourceObservation→BundleAgent.run_semantic→backend EvidenceContext references/EvidenceView resolution→RequirementInvestigator or native hypothesis→Candidate→reflect_candidate/positioner/qualify_finding admission→SourceFindingVerifier.verify→FindingVerificationRecord/disposition→promotion gates→deterministic policy. Canonical PipelineTrace starts at candidates; sidecar/raw requests expose earlier losses. Three pipeline candidates(C01/C03correct,C05incorrect) all pass reflector and reach final verification; all three final records invalid_response/model/unresolved,6modelattempts total. No model final decision satisfies full promotion/provenance validation; no candidate classified authenticateddisproved, no promotions. CurrentMAX_VERIFY survivors cap not exhausted; no sharedbudget/context omission explains these losses.

01.1 provides truthful invalid/unresolved dispositions;01.2 visibly preserves source/requirement/origin context;01.3 avoids unsupported lexical disproof and retains unresolved work. These are exercised correctness safeguards, but final output quality and candidate retention counts did not improve. Evidence availability and citation authenticity are prerequisites, not semantic entailment. The model still reverses verdicts or treats a repair as a defect even with relevant context. There is no justification to claim metadata alone improved reasoning.

## Independent evaluation, priorities and learning
`recovery_eval_auditor` independently verified prediction seal before labels and all six analytical conclusions. `recovery_protocol_audit` independently verified source/digest/options/counts/deadlines, fresh transport, all sidecars and previous-run preservation. No substantive evaluation disagreement. See `.validation/native-quality-recovery-20261218/independent-evaluation.md`, `mechanical-evaluation.json`, `evaluation.json`, `adjudication.json`, `comparison.csv`, `defect-loss-ledger.json`, `evidence-authentication.json`, `execution-summary.json` and final artifact/integrity manifests.

Priorities supported by this run, without implementing fixes:
1. Verdict/prose and requirement-consistency failures in discovery/final decisions (C01/C03;C05false support).
2. Exact citation range/quote generation and ineffective existing bounded repairs (C01/C02/C03/C05). Preserve gates; valid serialization alone will not fix semantics.
3. Producer/consumer alignment for explicit typed triggers/outcomes and supported bounded verification; ambiguous strings/positional triggers must remain unknown rather than invented facts (C01/C03).
4. Repair-versus-regression and public-versus-private applicability reasoning (C05/C04).
5. Evidence serialization cost has increased without measured recall gain; retain boundedness and evaluate semantic use before adding more context or metadata.

Learning questions: Why can HTTPformat be absent legitimately? The producer requests plain generation and validates output through existing application contracts; transport must preserve it. Why is a valid source quote not proof? It authenticates bytes/range, not whether the claim follows or applies. Why retain a candidate after invalid refutation? Missing/contradictory/unauthenticated decisions are uncertainty, not evidence of correctness; budgets may defer work but cannot erase leads. Why can completedhealth produceCOMMENT? Work completion and unresolved semantic claims are separate policy inputs. Why is precision undefined yetF1zero? No predictions means precision denominator0, while count-formF1 denominatorFN3is nonzero.

Original outstanding01C trace/attempt-versus-survivor quota closure and01Dremote patch/revieweridentity reconciliation remain. Local experiment projection gives truthful identity for this run, not a general production identity fix. No defined01.4, no roadmap modification, corrective production changes or phase transition. Stop after reporting for owner review.
