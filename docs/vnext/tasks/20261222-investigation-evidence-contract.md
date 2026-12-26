# Bounded investigation evidence admission — 2026-12-22

Status: implemented and deterministically qualified; owner acceptance pending. Parent `4c6211be17ef50572a7d35f2532a5c2cdd0ef251`. No commit, paid/local native inference, Metaflow rerun, external target execution, retrieval redesign or phase transition.

## Accepted diagnostic and confirmed mechanism

Owner accepted the completed Metaflow reassessment as **partial analytical progress: correct native hypothesis formation, not verified bug detection**. Historical requests, responses, usage, scores and integrity records remain byte-identical. Spending remains[private account amount omitted] recorded total/[private account amount omitted] lexical; unused prior authority[private account amount omitted] grants no new inference permission.

Previously `run_semantic` checked `EvidenceResolution.complete` before a proof/investigation request. Strict resolution requires success/absent source on both sides and rejects required truncated scopes. A canonical complete function can correctly remain truncated because decorators, external calls or module/class initialization are unresolved. Thus the code conflated **physical operation coverage** with **verification transport completeness**. Its exception handler also selected invalid_response merely because both citation sides existed, even with zero attempts.

## General contract and smallest implementation

| Dimension | Backend check / record | What it does not establish |
|---|---|---|
| Source authenticity | Existing EvidenceView authenticates snapshot, side, revision, path, exact range, file/excerpt hashes and observation identity; nested EvidenceContext identity validators rerun | Relevance, behavior or authority |
| Operation coverage | Exact full-file capture, authenticated absence, or canonical whole-function recapture using existing capture_excerpt on immutable full source | Caller coverage, reachability, runtime binding or dependency closure |
| Dependency completeness | Canonical lexical dependencies recomputed; original observation status and every strict evidence gap preserved | No universal resolver or claim that a missing dependency is irrelevant |
| Behavioral authority | Existing authenticated applicable requirement text distinguished from missing authority; semantic_entailment remains not_established | Expected-outcome qualification merely from transporting a criterion |
| Proof obligations | Required strict gaps copied into existing evidence:* investigation obligations | Model agreement cannot discharge them or grant verification/publication |

An internal frozen `InvestigationAdmission` stores immutable serialized metadata, not another evidence store or public schema. `admit_investigation` reauthenticates references, requires both source sides, and admits only coverage-related incompleteness. Unknown origins, forged/stale/nested cross-snapshot references, invalid facts/authority, omitted applicable criteria and context overflow remain inadmissible. Canonical recapture rejects a cropped but parseable function; it never trusts a claimed scope or dependency list. Partial statement/window-only captures remain outside the newly supported domain. Full-file coverage also does not imply all runtime dependencies are known.

`EvidenceResolution.complete` and its original packet/gaps are unchanged. No truncated observation is relabeled successful. The existing final verifier, execution eligibility, authority/expectation qualification, directional source checks, cold replay, policy and publication code are unchanged.

## Affected files and real execution flow

- [evidence_transport.py](../../../core/review/evidence_transport.py): internal admission record and `admit_investigation`; reuse EvidenceView and canonical excerpt logic. Strict `resolve_evidence_context` remains unchanged.
- [semantic.py](../../../core/agent/semantic.py): compute/store pre-proof admission; transport the contract through the existing investigation packet. Reject before response with context_unavailable/not_checked/incomplete instead of invalid_response. Actual malformed proof responses retain schema/parse failure and bounded repair behavior; budget denial remains deferred.
- [investigation.py](../../../core/review/investigation.py): retain required unresolved transport obligations; prevent support and bounded refutation from settling a newly admitted dependency-incomplete claim. Existing deterministic refutation behavior is unchanged when the new transport obligations are absent.
- [test_investigation_evidence_admission.py](../../../tests/test_investigation_evidence_admission.py):22 generalized cases, including real canonical ReviewRuntime-to-policy and unchanged final-verifier gates.

Flow: discovered hypothesis → strict evidence resolution → separate operation admission → existing bounded investigation/proof request → schema/citation/transition checks → existing obligation reconciliation → unresolved or supported investigation → unchanged independent final verification/policy/publication. Original hypothesis/root-cause/snapshot identity is preserved. An admission flag is never consumed as final verification authority.

For example, a complete `request()` body may change a local `method = "GET"` to `"POST"` and then call unknown `transform(method)`. Both assignments can be authentically inspected without knowing transform's semantics. The model may investigate that allegation, but the unresolved transform/closure and requirement obligations prevent it becoming a candidate solely on model agreement. This example is a generalized inert Git fixture, not a Metaflow shortcut.

No extra query/retrieval/provider budget is created. Canonical authentication/AST recapture may read/parse the immutable source again, but does not launch target code or a new search. For K eligible captures of N source characters the worst-case additional work is O(KN), plus linear serialization in retained gaps; K is bounded by existing capture limits. Memory is one source/AST plus bounded metadata. The admission packet has the existing16000-character allowance and final request packing still applies22000characters and the shared review budgets. These are not exact tokenizer guarantees.

## Deterministic evidence

The corrected baseline projection demonstrates **two real fail-before cases**: complete authenticated dependency-incomplete function source never reaches investigation; missing explicit authority is mislabeled invalid_response despite zero proof attempts. `corrected-fail-before.log`:2expected failures, exit1. Initial fixture-development mistakes are separately preserved and are not counted as confirmed production reproducers.

Final exact source projection: **769 entries**, accepted768-entry parent plus one new test file; only3production files changed. No uncommitted preview/investigator/provider/config changes enter this projection.

- Focused: **177passed/0failed**,17.99s, exit0; includes22new generalized cases.
- Full: **1452passed/0failed/21skipped**,120.41s, exit0.
- Actual OpenAI prepare serialization qualified offline with the real proof schema: exact prompt retained, strict schema, pinned model/low effort, unresolved gaps and admission metadata preserved. No transport invoked; actual token usage unknown/null and cost[private account amount omitted].
- First full run preserved:1427passes/25FileExistsError failures/21skips because focused/full runs shared an existing fixture-artifact root. Fresh per-invocation artifact roots corrected the harness; production/test bytes unchanged for the successful rerun. No assertion weakening or deleted evidence.
- A runtime test caught a new admission-variable shadowing bug before final export; renamed proof_admission. Test-fixture mistakes involving missing EvidenceView/contract catalog and legacy callback routing were corrected to reach the intended semantic gate; all intermediate logs retained.

Coverage includes dependency and authority separation, incomplete caller context, wrong side/revision/path/hash/range/symbol/snapshot, forged nested references, cropped function, untrusted dependency metadata, exact/overflow serialization, missing explicit authority, real malformed proof responses, budget deferral, cold replay rejection, strict final verification and full semantic-runtime unresolved reporting. Scripted valid investigation produces no candidate/finding when required verification gaps remain. Existing promotion, inverse-repair, refutation, evidence authentication and source-recovery regressions pass.

The21skips are unchanged:5liveDocker qualification gates;3dedicated historical evaluation-module collection skips;6missing00Creplay mounts;1missingpreimplementation source mount;6missingfrozen diagnostic inputs. Skipped or mocked execution is not actual isolation qualification. Existing controlled sandbox regressions run only through their established restricted fixtures; no evaluation PR code was executed.

Commands and receipts: `.validation/investigation-evidence-20261222/test_projection.py final -q ...` for focused and `... final -q -rs --junitxml=<artifact-directory>/full-final-r2.xml` for full. Exact command JSON, logs/XML, red baseline, immutable final/member manifests, patch, standalone serialized-provider receipt and independent-reviews.json are preserved in that directory. Focused/full overlap and are not additive.

Independent read-only source review found no remaining verified defect; it checked canonical coverage, nested identity, support/refutation withholding, strict replay/final verification and actual runtime assertions. Separate independent pilot review checked exact identities, annotations, source hashes and financial arithmetic. Tests were run by the primary agent; source review was not an independent test rerun.123unrelated previously recorded working files hash-match the prior preservation receipt. HEAD and index remain unchanged/empty; no push or consolidated-branch update.

## Preregistered three-PR development pilot — proposed only

| Fixed order / role | Exact BASE → HEAD |
|---|---|
| Falcon#2540 introduced public positional-API regression | `4f8596cde30dab81adc29ea4ce089450498b70e5` → `27b721b77a89693a9748fbc2f37ecc799fe1cbd4` |
| Ragas#2331 scoped intentional runtime-name repair | `49f47f18e0bf0e4abc7bee6f798c2c77aacb680d` → `3e3a64e8bc83a51fa02b3b15a2f2fb3b9c2b152b` |
| Dask#12144 initial-stage reviewed refactor | `cd5e429a70fd5ddebb1e642710636d3bfd40699d` → `df9842410f6b28d8034ce7a90a992222ceb79d8e` |

Reuse existing independently source-reviewed exposed development annotations. Falcon's absent-parameter fifth-positional fallback regression concerns public compatibility; no affected in-repository fifth-positional caller is demonstrated. Ragas is a conditional scoped repair, not a whole-PR clean label. Dask's complete initial changed surface is scoped to public RGB-byte builtin-integer callers; the broad final HEAD and arbitrary private-helper inputs remain excluded. No runtime confirmation or blinded human annotation is claimed.

Fixed denominators:3reviews,1annotated introduced root,1repair control,1refactor control,15witness windows (5/7/3). Independently reauthenticated10existing witness-file SHA256/Git blobs. Reviewer targets contain only IDs, repo/PR URLs and exact revisions. Evaluator annotations/future-fix provenance remain in a separate evaluator directory and must never enter mounts, prompts or tools. The20-caseheld-out reserve was not inspected. Original five-case/Qwen freeze and all historical results remain unchanged.

Model/profile proposal: existing Sol/low Responses settings and full semantic lexical pipeline, unchanged source-recovery/verification/promotion gates; no Graphify comparison, execution or publication. Per case:12requests/300review seconds/330supervisor seconds, existing4query/20span/16000retrieval-character/22000prompt limits. Aggregate36requests and900review seconds; no guarantee all reviews complete.

**Proposed estimated spending ceiling: [private account amount omitted]per case, [private account amount omitted]additional total.** Proposed cumulative authority[private account amount omitted]total/[private account amount omitted]lexical, starting from historical[private account amount omitted]/[private account amount omitted]. This reuses the latest per-case authority as a bounded cap, not a full-review cost prediction or billing guarantee. The earlier[private account amount omitted]unused authority is not new permission. New explicit approval, fresh credit/model checks and accepted uncertainty exception are required. Retain one cumulative financial ledger across cases; never reset old charges. Reconcile each response; unknown usage, shortfall, identity violation or provider failure stops the pilot. Case budget/time exhaustion preserves partial work; next fixed-order case requires fresh admission under all remaining cumulative/case caps.

Freeze: `.validation/investigation-evidence-20261222/pilot/protocol.json`, ID `a60a4a4a8f558c302ac7024bd5b86d4b761fa61870c0b4c18378134329e8116f`. Exact candidate production hashes bound there. Reviewer targets and evaluator labels are separated; physical endpoint projection/oracle isolation and broker qualification are still pending, not claimed complete.

Score raw hypotheses, candidates, findings, authority, source delivery, investigation/verification loss and completeness separately. Positive selection remains1even on operational failure; report selected-case yield separately from assessed false negatives and unassessed/unresolved status. Unknown novel findings remain unadjudicated, not automatic FP. Precision is undefined without adjudicated predictions. Controls are scored only within their independently reviewed scopes. All attempts, usage, failures, latency and costs retained; no selective replacements or retries.

## Limits and acceptance boundary

This change opens bounded investigation; it does **not** solve dependency semantics or establish verified defect detection. Generic unresolved dependency gaps remain conservative blockers, even after a useful model investigation. Some genuine hypotheses may still require narrower independently justified dependency/expectation checks; no further correction is implemented here. Partial statement windows, dynamic dispatch, effectful execution, runtime monkey-patching and universal caller coverage are unsupported. Native analytical quality and production readiness remain unqualified.

One coherent clean code/test boundary is proposed: the3production modules and1new test file. Internal planning Markdown, validation, pilot/oracle material, credentials and unrelated work remain excluded. No commit or inference is authorized by completing this task. Stop for implementation and proposed pilot review.
