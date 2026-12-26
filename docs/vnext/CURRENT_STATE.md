> Historical intake audit from 2026-12-16. The current [state](STATE.md), [architecture](HLD.md) and [integration qualification](tasks/20261226-main-integration.md) supersede the implementation status below.

# Current state — source audit, not execution
Audit revision `a8f68531b974ca59ed675435261dae0374da2f4a` (reports supplied 2026-12-16). Read-only; no fresh tests, model calls, network or benchmark executions. Four untracked files preserved. Recheck actual HEAD before work. Historical docs may describe inactive architecture.

Active flow: GitHub review or committed local -> ReviewSnapshot -> change units -> bundles (six files max) -> pinned Python AST comparison + lexical impact -> rules/native semantic discovery -> classification/proof completeness/position/reflection -> VerifyLoop/source verifier -> coverage/requirements -> evaluate_policy -> ReviewResult 2.4 -> publication. Retain sealed Git input, SourceObservation, typed domain, partial outcomes, policy, checkpoints/worker and SHA-bound publication. Normal review does not execute repository tests; standalone sandbox-check runs isolated base/head separately.

| Audit finding | Existing source pointer | Action |
|---|---|---|
| Graph cleared on prepared snapshot route | core/runtime/review_runtime.py:457 | qualify snapshot-bound Graphify; no blind re-enable |
| Caller/callee direction indistinguishable in default provider | core/repository_knowledge/provider.py:51 | explicit directional provider contract |
| Old hybrid not routed | core/hybrid_retriever.py; core/runtime/review_runtime.py:537 | compare before reuse |
| Lexical rejection can read removed BASE guard | core/runtime/qualify.py:88; verify_loop.py:282 | regression fixture then directional fix |
| Heterogeneous verified routes | core/runtime/verify_loop.py:138,363; core/runtime/models.py:241,309 | typed method-specific records |
| Native semantic route ignores risk signals | core/agent/bundle_agent.py:372,399; core/agent/semantic.py:315 | explicit lead admission |
| Remote API patch and Git diff not reconciled | core/input/preparation.py:31 | path/hunk completeness audit |
| Graph absence forces multi-Python-file partial | core/runtime/review_runtime.py:849 | explicit unresolved obligations, no relaxed safety |
| MAX_VERIFY limits survivors not attempts | core/runtime/verify_loop.py:20,301,401 | independent quotas and deferrals |
| Reviewer provenance invocation cwd | core/runtime/review_runtime.py:1010 | source-root identity |
| Failed analysis suppresses blockers | core/review/contract.py:93 | separate run status and evidence validity |

Pointers are audit-time locations, not guaranteed current lines. Source-derived risks require reproducer before claiming observed failure. Current native callback default can select legacy protocol; assert route in tests. Shared budget audit: 12 calls, 120k prompt chars, 300s between-call wall limit not strict deadline; 2 hypotheses/bundle, 9500-character admission. Do not loosen indiscriminately.

Benchmark history: 60 frozen pilot inputs (20 dev,10 val,30 test); 38 external defective,22 unlabeled,0 independently clean; exposure audit pending. Historical 30-case run at 6ad326e… zero findings/67 references, 10 complete/20 partial, one defective MERGE. Older paired ten-case profiles both zero/22 references. Not current HEAD or independently adjudicated recall. Existing old holdout contains exposed Sentry/Discourse; Keycloak exposure inconsistent. 75 test files/543 definitions are source counts, not fresh test totals. Historical local 665 pass/5 skip plus Docker checks are not a current run. Audit reports preserved separately in pack reference folder.
