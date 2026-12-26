# Original Phase 05 — hypothesis-specific investigation

Status: deterministic implementation, owner acceptance pending. Base `ded3e9ba9b6072a4c6003c41c2e6acc0d1d45ef0`, 2026-12-20. Development-only entry is owner authorized; Phase 04/native analytical qualification remains open. No inference, dependency changes, target execution, commits or Phase 06 implementation.

## Source trace and implemented changes

The existing default route is `ReviewRuntime.run` → `BundleAgent.run_result` → `semantic.run_semantic`. Change assessments create stable `ReviewHypothesis` roots; the existing proof call, source citations, `EvidenceView`, requirement transport, reflection, `SourceFindingVerifier`, `verify_candidates`, finding provenance and policy remain the execution path. This reuses the semantic reviewer, not the closed investigator experiment.

Confirmed deficiencies were missing hypothesis-linked investigation obligations/history; repeated authenticated source capture; loss of original requirement criterion when constructing a candidate; and mechanical facts insufficiently constraining a contradictory proof. The first regression failed with `KeyError: investigation` before integration. Current tests exercise actual callbacks and the local scripted HTTP SDK request, not native inference.

* `core/review/investigation.py`: bounded annotations on existing proof runs. `prepare` derives BASE/HEAD operation, expectation, trigger/attribution and applicable relationship obligations. `source_window` reuses authenticated complete source under the original 100-line/4000-character capture limits. `packet` carries scoped facts and obligations through the existing packer. `delivered_roles` uses authenticated question delivery, not lookup success. `inspect_guard` reuses the existing None-path predicate. `conclude` records supported/refuted/unresolved/deferred decisions; `finalize` joins existing candidate, reflection/drop, final-verifier and publication identities. No public schema version or second evidence store.
* `core/agent/semantic.py`: integrates these functions into the real proof loop, retains discovery assessment and exact authenticated requirement criterion, checks duplicate identity before the two-hypothesis ceiling, and withholds contradictory or insufficiently scoped proposals. The same proof-call and single shared repair budgets apply.
* `core/review/context_health.py`: projects required investigation omissions into existing context health; investigation checkpoints require authenticated recapture rather than trusting saved dispositions.
* `core<isolated-runtime>/review_runtime.py`: two-line final-history hook only. Preexisting closed-investigator edits are preserved separately.
* `tests/test_hypothesis_investigation.py` and `tests/test_gateway_http.py`: generalized deterministic controls and actual SDK/runtime transport assertions.

## Behavioral contracts

Availability, authentication, relevance, role fulfillment, source-supported interpretation and verified semantic correctness remain separate. `supported` here is an investigated source-supported lead; it does not confer verified status. Explicit requirements must resolve to original authenticated source content; the model's echoed ID/paraphrase does not create authority. Candidate invariants retain the exact criterion, preserving the downstream C05/pure-contract expectation safeguard.

For `score(x=10)`, the existing pure evaluator may establish concrete BASE/HEAD results without executing source. A contradictory proof cannot erase those results. An agreed HEAD result equal to the proposed expectation can refute that supplied invocation only; it does not establish general equivalence or requirement truth. Unsupported expressions remain unsupported.

Binding facts retain direction and side: a compatible BASE call is baseline context, never HEAD protection. A compatible HEAD argument shape opposes a binding allegation only; it does not establish return behavior. An explicit, uniquely resolved `public(None)` caller can be checked with the existing bounded None-path predicate. All matching callsites are considered; reachable alternate sites prevent refutation, and dynamic/other calls, clipping, fact-limit deferral or multiple caller identities prevent absence inference. This is not a transitive resolver.

An unreachable selected HEAD operation is opposing evidence about that operation. It leaves the broader hypothesis unresolved because an alternate operation may fail. Missing graph edges never establish absent callers or safety. Available but uninspected, unavailable, ambiguous, clipped and deferred roles remain visible. Required relationship delivery must reach the proof request; an observation merely existing in a cache is insufficient.

No extra model call or retrieval budget is introduced. Mandatory investigation metadata competes inside the existing serialized-character cap; pressure may withhold the proof. Exact token safety remains unqualified. Existing read/graph/lexical limits, output reserves and model identities are unchanged. Complexity per hypothesis is bounded source traversal plus the existing AST/binding analysis (12 files/32 facts), and linear ledger/proof transport; at most two admitted hypotheses. No untrusted imports, `eval`, target execution or new resolver.

## Diagnostics and deterministic evaluation

Each nested proof-run investigation retains snapshot, hypothesis/root identity, original discovery assessment, exact requirement reference/content, obligations, authenticated source/fact references, directional propositions, model proof, typed disposition, retrieval budget snapshot, scoped refutations and history. Existing proof attempts/raw outputs retain provider and protocol details; existing usage records remain canonical. Missing usage is not fabricated. Final candidate IDs, verifier IDs, drop reasons, publication and first-loss stage are joined without granting authority to diagnostic records.

Production false-rejection status is always `not_adjudicated`. A withheld allegation is not automatically a false rejection. Future annotated adjudication can join these identities to distinguish discovery, transport, interpretation, invalid protocol, qualification, final verification and budget losses.

The offline off/on test holds source bytes and the scripted proposal fixed, disabling only the new investigation conclusion gate for its comparator: one contradictory proposal is admitted without the gate and withheld with it, at two request slots in each arm. This is a deterministic gate ablation, not native precision/recall, a full historical harness ablation, or evidence of general quality improvement. Positive supported controls still create candidates and reach final source verification/publication through the actual local HTTP SDK transport.

Final host result: **1263 passed, 0 failed, 21 skipped**, exit0,90.44s. Focused result: **178 passed**, exit0,21.43s. This adds33 investigation regressions to the accepted1230-pass host baseline. Skips:5 Docker;3 dedicated03A/03B/03C evaluation modules;6 preserved00C replay mounts;1 pre-implementation source mount;6 frozen diagnostic-input cases. No skipped historical case is counted as executed.

Exact commands (repository root, existing `.venv`):

```sh
CODETURTLE_TEST_ARTIFACTS=/tmp/codeturtle-phase05-qualified-final .venv/bin/pytest -q --tb=line -rs tests
CODETURTLE_TEST_ARTIFACTS=/tmp/codeturtle-phase05-focused-qualified .venv/bin/pytest -q tests/test_hypothesis_investigation.py tests/test_semantic_review.py tests/test_gateway_http.py tests/test_source_finding_verifier.py tests/test_pure_contract_verifier.py tests/test_evidence_transport.py tests/test_context_health.py --tb=short
```

Final results and integrity receipts are in `.validation/phase05-20261220/`; the final integrity receipt binds source/tests and logs. An earlier reused artifact root caused 55 `FileExistsError` fixture collisions; that failed log is retained, and qualification uses fresh independent artifact roots. No test assertion or skip was weakened.

## Independent review

Read-only source and evaluation reviewers identified required-role delivery, BASE-direction, shared-view evidence scope, typed-disposition consistency, proof-stage pressure and weak root-cause controls. These were corrected and covered. Source review reproduced two unsafe refutations: an unreachable later call hiding a reachable/dynamic earlier call, and a wrong unreachable citation hiding a genuine alternate failure. Both now preserve the appropriate support/unresolved outcome. A final unique `(path, caller)` check preserves ambiguous caller resolution. Tests do not establish native reasoning quality or a false-rejection rate.

## Boundaries and next action

05A–05C are integrated deterministically within supported source, binding, pure-invocation and narrow None-path domains. 05D has a scripted gate ablation and preserved raw/final dispositions; native analytical quality and broader off/on quality measurement remain unqualified. Dynamic/transitive dispatch, arbitrary path conditions, inferred requirement authority and exhaustive dependency coverage remain unsupported. No model-confidence or source-authenticity shortcut promotes a finding. Owner acceptance is pending.

Two sequential code/test patches are prepared under `commit-boundaries/` in the local receipt directory: (1) proof investigation and gate regressions; (2) health/replay/final-history wiring and its tests. They apply in order to a temporary HEAD file projection. They exclude the closed experiment, planning Markdown, validation artifacts, credentials and operational files. No index, branch or consolidated branch was updated.

Phase 06 proposal only: first qualify a narrow `CheckSpec` bound to the original requirement, exact invocation, expected result and immutable BASE/HEAD identities. Reuse predicate/input selection and pure-contract authority; then run identical checks in fresh exports via `core/review/isolated.py` (`DockerRunner`, digest-pinned image, network off, read-only input, bounded resources). `core/verification/execute.py` is a legacy host helper, explicitly **not** a sandbox: do not use it as a host fallback. Qualify pass/fail, pass/pass, fail/fail, setup errors and repeated/flaky checks before integrating typed verification artifacts and promotion. Live Docker qualification remains outstanding. Phase 06 requires separate owner authorization.

## Learning checkpoint

Why does authentic source not prove the claim? Hashes establish which bytes were read; only applicable behavioral/requirement reasoning establishes what those bytes entail.

Why can an unreachable citation not refute the hypothesis? The citation may select the wrong operation while another reachable operation exhibits the failure. Preserve the lead and record the operation-selection loss.

Why reuse rather than retrieve again? Exact snapshot/range/hash authentication allows existing observations to satisfy a physical read without consuming more work; evidence roles and independent hypothesis identities still need separate accounting.
