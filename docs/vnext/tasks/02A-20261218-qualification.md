# Task 02A — Graphify extraction and retrieval qualification

Status: **qualification executed; owner acceptance pending. Suitable only as an optional contextual lead provider.** No production integration or next phase started.
Author/date: Codex, 2026-12-18. Accepted feasibility: [02A inspection](02A-20261218-feasibility.md). Execution root: `.validation/02a-execution-20261218/`. Synthetic development fixtures only; no general Python, defect recall, model reasoning or production-quality claim.

## Phase 01 checkpoint receipt

Created exactly the authorized checkpoint **`1227cd7a425ca080ad02ea5cbd8c1a52c3c6afa1`**, parent `178d9fb5772e6f1810a8f7678625b430ec28c26f`, branch `vnext/01d-input-identity`, message `Complete Phase 01 input identity and deterministic qualification`.

Before mutation: 612 accepted source entries, five approved engineering documents and 20 exact member hashes verified; current revision/branch and empty index verified. STATE used saved approved bytes SHA256 `4e2cad4b1156c21bc075b1e75cbceef81f639ebca4a92334df582db17c339be2`. Newer working STATE bytes were preserved exactly across commit. Exact staged/committed membership, all committed hashes, parent and empty post-commit index verified. Receipt `checkpoint-receipt.json`, preflight `checkpoint-preflight.json`, staged patch `checkpoint-staged.patch`. No push/reset/stash/clean/deletion. No feasibility/validation/planning/unrelated files entered the commit.

Phase 01 closure remains accepted deterministic qualification with documented limitations. Its negative six-case native diagnostic is unchanged: 0/3 defects promoted; precision undefined, recall0%, countF1=0. No new full-suite or model run occurred.

## Identity, isolation and execution

Only installed **graphifyy0.9.50**, upstream **43d54acbfa9e731f7a592bb582c1f4b9d48ed73e**, was used. Eight inspected implementation modules matched immutable upstream; all230 hashed distribution RECORD members verified. The visible dependency/runtime source/data manifest contains9959 entries. Its hash is bound in every side's control/artifact validation. Relevant source and environment identity were revalidated before cold execution and retrieval replay. Version0.9.50 was checked inside each worker before extraction. Source/RECORD identity is not loaded-bytecode/process-memory attestation. Existing lock-reconstruction/stale editable metadata limitations remain. The feasibility artifact retains Apache-2.0 LICENSE, NOTICE, LICENSE-MIT, upstream dependency metadata and locked archive hashes; none changed. No install, dependency resolution, network access, model download, model calls or external source transmission.

Harness: `benchmark/graphify_qualification/{supervise,freeze,worker,retrieval,selfchecks}.py`. Evaluator scripts/labels live under the execution root and are **not mounted into extraction**. The sandbox mounts only system runtime/dependencies, a sealed application-source projection, experiment harness, one Git-exported fixture side and label-free control. Python `-I -S -B` bypasses user/site startup and editable `.pth` execution; explicit dependency/application paths are read-only. Fixture inputs never enter `sys.path`; only pinned deterministic tree-sitter extraction executes. No target modules imported or executed. The audit hook blocks execution/imports named from `/input`; this is a defense for this fixed route, not proof against arbitrary recompiled hostile Python text. No semantic ingestion, LLM enrichment, assistant hooks or document pipeline is invoked.

Bubblewrap unshares network/user/PID/etc. namespaces, drops capabilities and disables nested user namespaces; environment is cleared, private home/configuration absent, no GPU/device/provider sockets exposed. Runtime is mounted at `/runtime`; dependencies `/deps`; fixture `/input`; source `/app`. Seccomp denies socket/socketpair, clone/clone3, fork/vfork and execve/execveat after trusted bootstrap, before third-party imports. Serial `extract(..., parallel=False, max_workers=1)` cannot spawn workers. `RLIMIT_AS=2GiB`, CPU60s, process128, FD128, file64MiB, no cores. `/output` is a fresh64MiB tmpfs including cache, `/tmp` a256MiB tmpfs. Supervisor enforces absolute120s deadline and64MiB captured-output cap, terminating the process group on excess. Limits are per-process address-space/CPU plus tmpfs quotas, not an aggregate cgroup memory claim; process creation is denied during analysis.

Pre-import checks verify EROFS for input/dependency/baseline writes, absent credentials/configuration, caps, host/child network namespace difference, denied sockets/fork and fixture execution guard. Every cold/replay worker checks isolation before use. Failures without explicit pre-import success stop remaining cases. Isolation v4 passed; all24 cold and24 corrected replay commands exited0. Nine focused sandbox selfchecks also passed, including actual missing-loader handling, invalid anchors, tamper nontraversal, directional raw traversal, lexical fallback and shared admission saturation.

## Frozen inputs and protocol

Twelve synthetic BASE/HEAD pairs, four layouts, **24 trees /68 Python files /40 side-specific queries /44 query-scoped supported edges /50 witness units**. Each side <=20 files/100KiB. `fixture-manifest.json` binds exact membership/bytes; synthetic commits/trees are preserved in `fixture-objects.git`, with read-only exports under `snapshots/`. These fixture Git objects are separate from the application checkpoint; no application branch change. Controls bind comparison snapshot, side, revision/tree, source manifest, provider source/dependencies/config/schema. BASE wrapper exposes its selected Git-exported side through the existing HEAD-only baseline API; it does not change production BASE handling.

Two source-only agents annotated before Graphify output. Original `annotation-author.json` and `annotation-independent.json` remain unchanged. Reconciliation retained Python case-sensitive `entry -> Run` as a supported edge on each side; an anticipated provider collision cannot remove source truth from the denominator. Final pre-output gold `gold-reconciled.json`; reconciliation receipt `annotation-reconciliation.json`. No gold, threshold or fixture change after extraction. Gold has44 query-scoped records, not44 independent defects or unique runtime relationships. Dynamic uncertainty remains in the50-witness denominator and unsupported counts, never treated clean.

R1 uses actual `SnapshotImpactIndex.search`; R2 traverses raw Graphify output; R3 admits graph then lexical spans into one shared stream. Identical eligibility/seed/caps:200files/2Mchars input, four logical queries, depth<=2,20spans/16000returned source characters. Actual query work: R1one lexical query, R2one graph query, R3one graph plus one lexical query, depth1. R3 receives no additional source/admission budget. R1 retains its existing one-best-match-per-file semantics, not an improved lexical implementation. Graph raw endpoints, relation, call/import site and confidence are preserved; AST only validates definition identity/ranges, never repairs targets or missing calls.

One cold extraction and artifact warm load per side; ten retrieval repetitions per query/arm with rotated arm order. Final **400 timing samples per arm,1200 total**,40distinct query instances per arm. These repetitions do not increase independent semantic sample size. Preparation, startup and cold extraction are outside warm-query timers and reported separately. No incremental re-extraction/cache-hit benchmark was performed.

## Results and adoption decision

| Measure | R1 lexical | R2 raw Graphify | R3 Graphify + lexical |
|---|---:|---:|---:|
| Relevant source witnesses |18/50 (36%)|40/50 (80%)|40/50 (80%)|
| Frozen exact-schema relationship matches |not asserted|34/38 (89.47%)|34/38 (89.47%)|
| Supported-edge recall |not asserted|34/44 (77.27%)|34/44 (77.27%)|
| Admitted source spans valid |64/64|34/34|87/87|
| Query median,ms (n=400 each)|0.03032|0.01141|0.04113|
| Query p95,ms|0.24267|0.02761|0.06578|

Four nonmatching rows are **source-valid symbol imports outside the frozen exact import schema**, not four demonstrated false relationships: cases02/04 on both sides emit module->imported-function `imports` in addition to module->file `imports_from`. The independent pre-output annotation already named those symbol targets. Preserve strict34/38 score and failed95% gate; separate source adjudication supports38/38 emitted relationships on these fixtures. Schema sensitivity34/38–38/38 is not a statistical confidence interval. No gate was relaxed to make Graphify pass.

Strata are query-scoped and overlap:

| Witness stratum | R1 | R2/R3 |
|---|---:|---:|
| Changed callers (4queries)|4/6|6/6|
| Unchanged callers (20queries)|6/22|18/22|
| Module/function alias-tagged (14queries)|6/14|10/14|
| Cross-file-tagged (10queries)|6/10|10/10|
| Related tests (4queries)|0/4|0/4|
| Public/private helpers (6queries)|2/6|6/6|
| Repeated-call witnesses (6queries)|4/12|12/12|
| Dynamic/unsupported (2queries)|0/6|0/6|

Neighboring source windows recover both repeated-call witnesses despite a missing second graph edge. Witness recall therefore cannot establish edge multiplicity or semantic completeness. R3 improves witness retrieval over R1 by22/50units (44percentage points) under equal caps, without unchanged-caller regression. This is fixture-specific retrieval, not defect recall. R3 adds no witness gain over R2 here.

Frozen gates: resource bounds, anchor validity, negative artifact identity, R3>=R1, unchanged-caller nonregression, at least one alias/cross-file gain, no invented dynamic target and p95<=1s pass. **Strict95% relationship-schema precision and all-required-direct-edge gates fail.** The FP-only collision query gate passes but misses lost-definition coverage; that is an explicit evaluator limitation, not collision-safe qualification. **Classification: suitable only as an optional contextual lead provider**, not qualified as primary complete directional repository intelligence.

## Individual failures and unsupported behavior

| Case | Observed behavior / interpretation |
|---|---|
|01 direct/multiple sites|Both sides keep only first caller->leaf siteL5, omitL6. Two queries per side make4query-scoped misses. Loss already exists in raw extraction, not only graph builder.|
|02 cross-file|Calls and file imports retrieved. Additional valid symbol import is a strict-schema mismatch on each side.|
|03 module alias|Both alias call and module import retrieved.|
|04 imported function alias|Alias call/file import retrieved; additional valid symbol import yields two further strict mismatches.|
|05 unchanged caller/src-layout|Signature-changing API retains unchanged caller retrieval on both sides.|
|06 changed caller/nested package|Outgoing call to unchanged callee retrieved on both sides.|
|07 public/private|Private incoming, public outgoing and unchanged entry caller retrieved; no visibility-based exclusion.|
|08 related tests|Both sides omit aliased `test_leaf -> api.leaf` atL4; four query-scoped misses (callers plus tests). Unrelated same-leaf test exists; source text/citation validity does not repair missing edge.|
|09 identity|Distinct-file leaf identities and correct `entry -> Run` query work. However lowercase `run` definition is collapsed: one surviving raw ID has containment edges atL1andL4. Current node-only validation does not surface this conflict. Missing definition/identity coverage remains unsafe; no AST reconstruction added.|
|10 BASE/HEAD reversal|Stored source/target direction correctly reverses between trees; second site on each side omitted (L3BASE,L6HEAD), two query-scoped misses. Added/deleted/renamed fixture membership is preserved, no semantic rename claim.|
|11 dynamic|No exact calls emitted for getattr/unknown receiver/monkey patch. Unsupported witnesses remain unresolved; absence is not dependency absence.|
|12 artifacts|Snapshot/side/tree/provider/dependency/config/output/path negative mutations rejected by experiment loader.|

Ten missed gold edge records correspond to six distinct side/call sites, with repeated query scopes counted explicitly. No resolver, parser engine, runtime inference or synthesized edges were added to repair Graphify.

Artifact checks:408recorded checks (17x24);24positive validations and360actual negative mutation rejections. The other24`unavailable` rows are declared status controls, not executed loader tests; do not count them as independent unavailable validation. A separate focused selfcheck actually exercises missing-loader unavailability and actual lexical fallback. Tests cover stale revision, wrong side, foreign snapshot/tree, source manifest, provider/dependency/config/schema/output identity, partial coverage, traversal/absolute/foreign paths and body tamper. They qualify this experiment validator, not production cache locking/atomic publication, live source-drift detection, cancellation recovery or complete malicious-artifact resistance. Current static caller/alias gold is not a proof of arbitrary dispatch.

## Resources

24cold extractions:7.752–16.412ms, median10.261ms, sum251.241ms (excludes package import/startup). Full cold supervisor commands248.093–367.927ms, sum6.517s. 24original warm JSON loads38.815–84.356microseconds, median52.506microseconds; corrected replay warm loads51.750–74.246microseconds, median57.961microseconds. These are tiny synthetic graphs with warm OS caches, not repository-scale indexing results.

Peak observed worker RSS43,812–44,152KiB (~43.12MiB maximum); corrected retrieval-only workers38,652–39,040KiB. Raw artifacts49,156bytes total, AST cache49,302bytes, combined98,458bytes across24sides; per-side2,109–9,005bytes. Output/cache final sizes are measured; peak scratch usage was not measured. Memory is worker high-water RSS, not a GPU/whole-WSL/aggregate-cgroup measure. Graph index and lexical preparation timings are retained in each result, separately from queries. GPU not used/exposed.

## Attempts, commands and independent review

All attempts retained, no re-extraction retry or failure deletion:

1. Preflight1failed before Python: host-user process cap prevented namespace bootstrap. Preflight2failed before Graphify: original runtime mount created forbidden home ancestor. Corrected runtime mount and post-bootstrap process cap; preflight3/4passed. Final checks include explicit host/child netns comparison. No extraction ran under failed isolation.
2. Original24cold builds succeeded, including1200initial queries. Initial harness rejected `name()` labels by expecting `name`; `evaluation-v1.json` is invalid for provider-quality inference. Original commands, outputs, harness and freeze preserved.
3. Corrected only exact `()` display suffix handling; same raw artifacts/labels/gates. First replay bootstrap failed readonly mount ordering before Python; remaining23were NOT_ATTEMPTED and failure preserved. No Graphify import or extraction occurred in replay.
4. Corrected readonly mount ordering:24`replay2-*`commands succeeded,1200valid query samples. Scorer strata mechanically map the existing frozen tag names; no labels or gate thresholds changed. Ninefocused selfchecks passed. There were54sandbox commands total:51successes,3setup failures; intermediate failed treatment/scoring remains visible.

Commands (trusted stdlib supervisor, project/upstream code only in sandbox):

```text
/usr/bin/python3 -I -S -B benchmark/graphify_qualification/supervise.py prepare
/usr/bin/python3 -I -S -B benchmark/graphify_qualification/supervise.py project
/usr/bin/python3 -I -S -B benchmark/graphify_qualification/supervise.py preflight
/usr/bin/python3 -I -S -B benchmark/graphify_qualification/freeze.py
/usr/bin/python3 -I -S -B benchmark/graphify_qualification/supervise.py run
/usr/bin/python3 -I -S -B benchmark/graphify_qualification/supervise.py replay
/usr/bin/python3 -I -S -B .validation/02a-execution-20261218/evaluate-replay-v3.py
/usr/bin/python3 -I -S -B benchmark/graphify_qualification/supervise.py selfcheck
```

Each exact expanded argv/exit/deadline lives in its attempt's `command.json`; versioned original/replay freezes and harness copies explain revisions. Current orchestrator uses exclusive directory creation and is intentionally not rerunnable into historical paths. Scorer uses stdlib parsing of inert JSON/text, not imports of target/Graphify. Its outputs are offline evaluation, not new extraction. No general regression-suite rerun needed: production/tests accepted in Phase01 remain byte-identical; only experiment fixtures/harness/docs added. Fixture root `conftest.py` excludes synthetic target tests from ordinary pytest collection.

Independent source-only annotation, pre-execution security review and final evaluation review were performed by separate agents. Security findings corrected before extraction: runtime mount/private-root check; fail closed on missing isolation-success marker; host-netns comparison; dependency identity enforced rather than merely recorded. Final evaluation review confirmed raw multiplicity/test/identity losses, justified display-suffix correction, strict versus source-valid import scoring and timing/sample-size limits. No independent reviewer executed target code or edited implementation. Review receipts: `independent-review.md` and source annotation files.

Integrity receipt `artifact-manifest.json`/`SHA256SUMS` binds execution artifacts plus external harness/fixture/document seals; pre-existing Phase01/feasibility records are preserved. STATE is a mutable lifecycle document, separately sealed at this task's final bytes. No untracked unrelated work was overwritten.

## Narrow recommendation and learning checkpoint

Retain Graphify as the preferred reusable **optional lead provider** for the measured static subset, with actual source authentication and lexical fallback. Do not integrate it as a complete caller inventory: even raw extraction loses multiplicity/test edges and case-sensitive identities. A later separately authorized adapter should bind exact artifacts, preserve uncertainty and reject conflicting definition IDs; it must not repair Graphify with a comprehensive custom resolver. Related-test and dynamic obligations stay explicit. Decide the import schema before a future frozen qualification, preserving this run as development evidence. No automatic02B/02C/02D, production integration, model/benchmark run or dependency change.

Interview checks: Why does80% witness recall coexist with77.27% edge recall? Adjacent source lines cover a missing repeated call site. Why isn't a valid import schema mismatch a false semantic relationship? A file import and imported-symbol relation can both be true; preserve schema score and independent adjudication separately. Why keep optional Graphify despite failed gates? Retrieval gains are useful bounded leads, while source/evidence authority and unresolved obligations prevent those gains becoming proof.

Stop for owner acceptance of Phase02A qualification and this narrow recommendation.
