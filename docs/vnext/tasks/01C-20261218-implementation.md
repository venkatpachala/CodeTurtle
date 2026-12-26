# Original task 01C — native traces and separate attempt/survivor quotas

Status: IMPLEMENTED — deterministic validation complete; owner implementation acceptance pending.

Base: accepted01.3 checkpoint `4ea03a5beb697b1a32bc31f0014f3be0c328b93b`, branch `vnext/accepted-01.3`. Author: primary Codex agent,2026-12-18. Changes remain uncommitted. Validation: `.validation/01c-20261218/`. No artificial Phase01.4; original01D remains unstarted.

## Problem and confirmed reproducers

The owner accepted the native-quality-recovery experiment and corrected harness: six operationally successful reviews,24 fresh calls,0/3 annotated defects promoted,recall0%,precision undefined,count-basedF1=0;four partial/two completed reviews;41356prompt/6190completion tokens;394.164seconds summed case duration. Correct requirement candidates reached final verification but invalid responses withheld them. No observed final detection improvement, held-out qualification or isolated causal effect. All original/interrupted/recovery experiments remain preserved. This task ran no fresh inference or benchmark.

The original `verify_candidates` checked `len(kept) >= MAX_VERIFY`, where `MAX_VERIFY=3`. Failed/unresolved attempts added no survivor, so an arbitrary candidate list could invoke unbounded additional verification work relative to that limit. A generalized flag-return source fixture reproduced **seven unresolved verifier calls despite the three-survivor cap**. The fail-before test fails because expected calls are C-0…C-2, while all seven are called. It does not rely on diagnostic case IDs or thresholds in production logic.

An independent deterministic graph probe also showed ten failing lookups consuming zero graph quota: the counter incremented only after a successful call. Both original failures are retained in `red/` and `red-graph/`. These are observed deterministic runtime failures, not new model-quality observations.

## Smallest corrective approach and source flow

1. Existing intake, proof completeness, grounding, qualification and reflection still determine which candidates can reach verification. `ReviewRuntime.run` passes its existing shared `ReviewBudget` into `verify_candidates` rather than creating another scheduler or orchestration layer.
2. `ReviewBudget.admit_verification(candidate_id)` counts each qualification-admitted candidate presented to the verification queue, then independently checks candidate-attempt, survivor and between-call wall ceilings. It increments `attempted` **before** graph access, source shortcuts or a verifier invocation. Every started attempt consumes quota regardless of result. Later batches sharing the budget cannot reset it.
3. `verify_candidates.invoke` preserves typed budget exhaustion separately from runtime exceptions. A started attempt ends as survivor, authenticated refutation, unresolved, failed or exhausted. Work denied before starting is deferred. Graph access consumes its existing quota before a possibly failing call. Existing source/heuristic predicates are unchanged.
4. Existing callbacks still reserve shared model work at their original boundaries. `BundleAgent._complete` and native runtime gateway call sites now pass that same budget into `AIGateway.generate`. The gateway checks provider admission immediately before invocation; each existing retry reserves again, and protocol repairs continue reserving separately through their existing completion path. No extra retries or repairs are added.
5. the nested request helper in `SourceFindingVerifier.verify` catches `BudgetExceeded` before generic provider failure. A request denied by a provider-admission boundary has no response, remains deferred and does not fabricate a provider error. `VerificationAttempt.check_capture` permits absent responses for exactly failed/provider or deferred/budget states; it still rejects fake hashes, clipped absence and conclusive absent responses. Existing current-record/promotion checks exclude deferred work.
6. Runtime verifier-drop trace correlation uses backend `candidate_id` before the historical file/title fallback. Identical titles/files no longer conflate candidate identities. Sidecar events remain optional and nonauthoritative; no canonical schema version was added.
7. Verification-loop survivors still pass existing finding-record authentication, one-to-one ownership, source/evidence checks and deterministic policy. A positive callback return or a survivor count does not itself establish a promoted or runtime-confirmed defect.

### Counter semantics

| Counter | Meaning |
|---|---|
| `verification_work.admitted` | Qualified candidates presented to verification admission, including those subsequently deferred by quota; not the number of started attempts |
| `attempted` | Candidate verification attempts started, including deterministic work; default ceiling3 |
| `survivors` | Candidates retained by the verification loop after post-verification qualification; separate default ceiling3 |
| `verified` | Positive verifier returns before post-verification qualification; not a count of established semantic truths or promoted findings |
| `refuted` | Producer-authenticated refutations, never bare verdict words |
| `unresolved` / `failed` / `exhausted` | Distinct terminal outcomes of started attempts |
| `deferred` | Eligible candidates denied before starting; typed reason identifies attempt/survivor/wall limit |
| `deterministic` | Started attempts containing source-rule/heuristic/pure calculation work; overlaps outcomes and can coexist with a neutral model challenge |
| `calls` / `calls_by_lane` | Shared model-work reservations, including existing repair/retry reservations; not necessarily provider or HTTP activity |
| `provider_attempts/successes/failures` | Provider-function invocations/returns/errors; returns may still contain invalid model output |
| `gateway_failures` | Post-provider-return failures; a successful provider return is not counted again as provider failure |

For current loop paths, `attempted = survivors + refuted + unresolved + failed + exhausted`, and `admitted = attempted + deferred`. `verified` and `deterministic` overlap these totals and must not be summed into them. Provider attempts equal returned plus failed provider invocations; reservations may exceed attempts when admission is denied or injected callbacks are used. Provider-internal HTTP attempts remain unknown unless separately recorded by the experiment broker; these counters do not invent that measurement.

`MAX_VERIFY` retains its historical survivor meaning for standalone default behavior. `ReviewBudget.max_verification_attempts` independently defaults3; `max_verification_survivors` defaults3. The existing shared limits remain12 model reservations,120000prompt characters and300seconds between-call admission. Multiple successful candidates still survive until the independent survivor ceiling; failure does not create additional capacity.

### Generalized walkthrough

Consider a renamed service whose changed function returns a flag instead of its inversion. Seven proof-complete candidates pass the unchanged source/qualification gates. `verify_candidates` calls `ReviewBudget.admit_verification` for each. The first three start, call the existing verifier and return unresolved; `complete_verification` records three unresolved finishes. Four later candidates are deferred with `verification_limit` and typed budget reasons. No fourth verifier invocation occurs. If the first call needs one existing protocol repair, that repair consumes another model reservation but not a new candidate attempt. If a bounded source shortcut resolves a candidate, it consumes one candidate attempt and zero provider invocations unless its existing neutral challenge requires one. Final finding promotion remains a separate authenticated step.

## Changed files and compatibility

- `core/review/budget.py`: independent work limits/counters, admission/completion methods and provider admission.
- `core<isolated-runtime>/verify_loop.py`: shared budget wiring, pre-work quota admission, graph failure charging, typed outcomes and completion events.
- `core<isolated-runtime>/review_runtime.py`: gateway/shared-budget propagation and exact verifier-drop correlation.
- `core/agent/bundle_agent.py`, `core/gateway/gateway.py`: native provider admission and existing retry accounting.
- `core/verification/source_verifier.py`, `core/domain/finding_verification.py`: truthful deferred attempt capture at the provider boundary.
- `tests/test_verification_quotas.py`: generalized quotas, successful controls, zero/exact boundaries, cross-batch limits, deterministic/graph/provider failures, typed exhaustion and clock-expiry tests.
- `tests/test_00c_diagnostic_replay.py`: exact assertions for new accounting and event reconciliation, with only seven approved new budget keys excluded from historical normalization.
- `docs/vnext/STATE.md`, `LLD.md`, `ROADMAP.md`, this record: owner acceptance, actual implementation and future diagnostic priorities. Original task numbering retained.

Canonical version remains2.6. Prompts, model-facing schemas, request contents, settings/context8192, interpreter semantics, proof strength, finding fingerprints, source predicates and deterministic policy are unchanged. Intentional differences are bounded candidate retention/deferral, charged retry/failed graph work, truthful budget/failure metadata and trace identity. High-volume failures stop earlier; surviving capacity is not automatically filled by unlimited additional attempts. There is no new evidence store, scheduler, tracing platform, dependency or target-code execution.

## Tests and evaluation

Trusted stdlib supervisor command:

```text
/usr/bin/python3 -I -S -B .validation/01c-20261218/validate.py <unique-label> <pytest-selection>
/usr/bin/python3 -I -S -B .validation/01c-20261218/validate.py red-budget-request-fixed @prior tests/test_verification_quotas.py::test_budget_denied_inside_request_remains_deferred_not_provider_error
/usr/bin/python3 -I -S -B .validation/01c-20261218/validate.py contracts-final tests/test_verification_quotas.py tests/test_00c_diagnostic_replay.py tests/test_gateway_http.py tests/test_proof_repair.py tests/test_disposition_contracts.py
/usr/bin/python3 -I -S -B .validation/01c-20261218/validate.py qualified-final tests
/usr/bin/python3 -I -S -B .validation/01c-20261218/ci.py ci-qualified
```

Each per-attempt `command.json` records exact expanded argv, HEAD, exit and duration; JUnit and terminal logs are retained. Supervisor exit0 alone is not pytest success: child exit is authoritative. `@prior` uses accepted01.3 production bytes plus current tests, not an old model response. Earlier `red-graph` command description incorrectly said accepted01.2; actual git-show base was4ea03a5/01.3. Corrected future metadata, preserved old record.

| Attempt | Observed result / interpretation |
|---|---|
| `red`, `red-graph` | One expected failure each: unresolved attempts and failed graph work bypass old limits |
| `green` |82passed; initial regression coverage |
| `expanded` → `expanded-fixed` |11passed/one test-import error →12passed; both retained |
| `full` |897collected;886passed/six replay failures/five skips. All six failures were the new budget keys in historical comparison, not changed requests/outcomes |
| `resumed-targeted` |42passed,exit0; exact new accounting assertions and existing replay checks |
| `red-budget-request` → `red-budget-request-fixed` | First probe lacked repository fixture; corrected probe fails for the intended old absent-response/provider classification |
| `resumed-contracts` |115passed/two failures; exposed the nested absent-response invariant rejecting deferred/budget capture; corrected contract rather than weakening promotion |
| `contracts-final` |117passed/zero failures/errors/skips,exit0 |
| `full-final`, `sealed-suite`, `qualified-final` | Each902collected;897passed/zero failures/errors/five existing Docker skips,exit0. `qualified-final` is the final byte-identical candidate, including both provider-return failure fixtures; earlier successes retained |
| `ci-final`, final `ci-qualified` | 473collected;468passed/zero failures/errors/five existing Docker skips,all exits0;five CLI helps exited0. Overlaps the full suite |

Attempts overlap and are not additive. Full-suite five skips are existing explicitly disabled live-Docker cases. No failure was fixed by weakening existing source/promotion assertions. Quota tests include zero/one/three-attempt boundaries, different survivor ceilings, multiple successful candidates, shared budgets across batches, invalid admission, failed static capture, no-provider deterministic controls, unauthenticated disproof, provider failure/retry, gateway postprocessing and expiry between reservation and provider admission. Existing repair tests establish separately charged repair reservations and bounded repair paths.

Six-case HTTP replay still validates naturally constructed native requests against the accepted deterministic request expectations, supplies immutable archived response bytes and compares diagnostics off/on/failing-recorder canonical outputs under frozen clocks. New provider/verification counters reconcile with events. Only the seven named backend additions are normalized for historical comparison; common product output and archived captures remain checked. This is fixture replay, not fresh inference, token consumption, improved recall or a rerun of the accepted real-model diagnostic. The test process intentionally sees development fixtures/archived answers and is not a hidden-oracle quality benchmark.

### Execution profile and integrity

Tests execute only within the corrected Bubblewrap profile. Both `/workspace` and `/artifacts/source` are read-only, confirmed by EROFS probes before project execution. Source/dependencies are pinned/read-only; private scratch/home and fixture loopback; no local-model endpoint, host credentials or Docker socket. Existing qualified resource argv:3GiB address space,300CPU seconds,512FDs,32MiB file limit,no cores,600-second supervisor wall limit,8MiB persisted terminal cap and bounded tmpfs/process setup. This is deterministic test isolation, not live Docker qualification or a hostile multi-tenant guarantee. No repository code executes directly on the host; host scripts use stdlib for orchestration/hashing and explicit read-only Git.

Historical integrity verified115360 entries across13 seals with zero immutable mismatches. Three mutable lifecycle STATE references are explicitly excluded rather than resealed; historical reports and all run artifacts are checked. Initial audit incorrectly treated repository-relative checksums as run-relative; corrected reader supports both forms. No historical artifact was changed to satisfy a check. All 608 final source entries and all15 CI/help projections match current candidate bytes; accepted HEAD and Git index remain unchanged.

## Independent review

`ct_reviewer` inspected actual budget, loop, gateway and runtime changes. It found the provider-admission budget denial being mislabeled provider failure. Final trace review also corrected provider-return event projection for absent usage and malformed metadata without weakening telemetry validation; the strengthened fixture checks both failures against counters/events. Primary reproduced and corrected it; validation also exposed the nested `VerificationAttempt` absence restriction, corrected narrowly for deferred/budget. Reviewer rechecked the final contract and retained promotion safeguards. It explicitly distinguishes loop survivors from final findings and admission-time wall checks from preemption.

`ct_eval_auditor` inspected the corrected profile, red/green/full artifacts, replay compatibility and CI coverage. It required explicit assertions/event reconciliation for the seven accounting additions and correction of future `@prior` descriptive metadata. Both incorporated. Final audit confirms source/projection identity, counters/replay, read-only preflights and actual full/CI counts; artifacts retain independent findings and resolutions.

## Learning checkpoint and limitations

An attempt budget measures work started; a survivor budget measures retained results. Counting only successes lets repeated failures spend unbounded work. Reservations and provider invocations are likewise different: a reservation can be denied at a later boundary, while a returned response can fail parsing or gateway postprocessing. Typed failure handling prevents either situation from becoming a fabricated success or wrong failure cause.

The budget object is per-review mutable execution state, deliberately distinct from immutable evidence/domain values. It is shared by existing producers/consumers, not copied for each candidate. Native execution is currently sequential; this change adds no thread-safe distributed reservation service. Bounds check admission between calls, not cancellation of an in-flight provider, graph or deterministic operation. Prompt limits count characters, not exact tokens. Strict execution deadlines, token-level packing and provider-internal HTTP accounting remain separate hardening work. A source heuristic retains its limited strength; this task does not make it a semantic proof.

Interview checks: (1) Why charge an unresolved attempt? It consumed work regardless of confidence or survival. (2) Why not equate provider_successes with verified defects? It means only the provider returned; protocol, evidence, semantic checks and promotion follow. (3) Why can model reservations exceed provider invocations? Budget admission can stop before invocation, or a deterministic injected callback may stand in for the provider during tests.

Future diagnostic priorities recorded in the existing roadmap: contradictory verdicts/behavioral reasoning; citation precision/ineffective repair; possible backend evidence-ID reuse at the model boundary; generalized deterministic verification including positional binding; requirement applicability/repairs/public-private caller scope. None authorizes a new interpreter, prompt tuning or a quality rerun within01C.

## Acceptance / next action

Targeted/full/exact-CI validation passes; final independent review and integrity are recorded in the validation directory. Owner acceptance remains pending. No automatic commit/push, inference, model/context/prompt/dependency/policy change, risk activation or Graphify. Do not rerun the six-case native experiment without substantive implementation and separate authorization. Stop at original01C implementation acceptance; original01D follows only after authorization.
