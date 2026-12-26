# Task 02B/02C and scoped 02D — optional snapshot Graphify integration

Status: IMPLEMENTED, validation and independent review recorded; **owner implementation acceptance pending**. This does not close all of Phase02 or begin Phase03.
Base: `1227cd7a425ca080ad02ea5cbd8c1a52c3c6afa1`, branch `vnext/01d-input-identity`, Codex,2026-12-18. Run `.validation/02bcd-20261218/`. No staging/commit/push.

## Owner acceptance and preserved evidence

STATE records owner acceptance of02A as a completed and qualified development experiment with documented limitations, and Graphify **only as an optional contextual lead provider**. Accepted results remain lexical18/50,graph40/50,combined40/50within the same source budget,strict relationship-schema matching34/38,supported-edge recall34/44. Independent source adjudication of additional symbolimports does not change the strict score. Original failed gates, fixtures, annotations, raw outputs, reports and attempts remain unchanged. No complete repository intelligence, general Python dependency resolution, improved defect recall or production-readiness claim. Phase01 closure/checkpoint and its negative six-case diagnostic remain unchanged.

## Problem and source trace

Snapshot runtime previously forced the legacy Graphify client toNone and used only `SnapshotImpactIndex`. That was correct for unbound mutable-checkout graphs, but prevented consuming qualified optional leads. Legacy `find_callers/find_callees` share neighbor/prose operations and cannot supply the required directional/source bindings. Qualified raw extraction can provide useful leads, while losing repeated sites, some aliased test callers and identities. Enabling the legacy client would also remove a conservative health check and expose graph hints to the verifier. The integration therefore keeps that client blocked on snapshots.

Existing native `semantic.contract_context` consumes `tools.graph_callers(...).matches[:3]`, and existing proof/reflection selects related source paths from those matches. Runtime checkpoint/finding allowlists call the same `impact_index.search`. Reusing that interface lets graph-selected unchanged callers travel through existing source/evidence capture without changing model instructions or proof rules.

## Actual files and low-level design

| File / API | Implemented responsibility |
|---|---|
| `core/repository_knowledge/graph_artifacts.py` — GraphLimits,GraphArtifact,SnapshotGraphStore,installed_identity | Immutable payloads, selected-source manifest, exact identity/cache key, bounded regular-file reads, explicit build/load and atomic envelope publication |
| `core/repository_knowledge/graph_extract.py` — RestrictedGraphifyExtractor.extract | Production subprocess supervisor for pinned raw extraction; no host Graphify import, no unsafe fallback |
| `core/repository_knowledge/graph_extract_worker.py` — main | Standalone isolation/identity checks before Graphify import, deterministic serial AST extraction only |
| `core/repository_knowledge/snapshot_graph.py` — SnapshotGraphProvider.query | Side-specific artifact loading, source-scope validation, conflicting-ID quarantine and directional raw relationship leads |
| same — RetrievalBudget,SnapshotLeadRetrieval.search/query | Review-shared graph+lexical admission, stable cached path selection, authenticated source windows and contextual trace |
| `core/input/tools.py` — SnapshotBundleTools graph methods | Direct typed snapshot queries, canonical source-observation registration; original disabled symbol guards/lexical behavior preserved |
| `core<isolated-runtime>/review_runtime.py` — ReviewRuntime.run | Optional facade wiring, shared witness allowlists, no legacy snapshot graph initialization, explicit trace/incomplete-context accounting; conservative health retained |
| `cli/commands/review.py` — ReviewPipeline.run | Snapshot artifact profile never calls legacy mutable-checkout `ensure_index` |
| `core/review/worker.py` — review_config | Enabled retrieval profile and hashed cache-root configuration enter existing job/recovery identity; disabled projection unchanged |
| `config.py` — Settings | Existing false default plus explicit `graphify_snapshot_artifact_dir`, empty by default |
| `tests/test_snapshot_graphify.py` | Focused artifact/provider/source/fallback/budget<isolated-runtime>/CLI/native-package regression coverage |
| `tests/fixtures/graphify_qualification_raw/` | Byte-identical copies of12sealed raw outputs plus origin/hash manifest; original qualification inputs/outputs untouched |

Documentation: STATE acceptance/current status, LLD implementation boundary, GRAPHIFY accepted scope, ROADMAP current boundary, this record. No changes to discovery prompts, model settings, verification semantics, publication policy, schema2.6, dependency manifests or database/service infrastructure.

### 02B — source materialization, identity and persistence

`SnapshotGraphStore.build(provider,snapshot,side,extractor=None)` is explicit; runtime never calls it. `GitSnapshotProvider.paths/read` supplies immutable regular blobs on the requested side. Python/UTF-8 source policy excludes build/vendor/private-pattern paths and records omissions. Input ceilings are200files/2Mbytes, honoring tighter provider file/inventory restrictions. A HEAD-only restricted context inventory cannot be silently reused as BASE. BASE is separate and built only when explicitly requested; absent BASE artifacts fall back to side-correct lexical reads.

Identity includes schema, repository, snapshot ID, exact revision (which binds its Git tree), side, selected path/hash/size manifest, omissions, provider version/upstream/source pins/dependency metadata fingerprint, source policy, extraction/profile/limits. `graphifyy0.9.50` and upstream43d54acbfa9e731f7a592bb582c1f4b9d48ed73e are pinned. Eight inspected provider source files are checked before extraction, plus dependency distribution/version/RECORD fingerprints. This is not complete dependency bytecode/process-memory attestation. Qualified Apache-2.0/NOTICE/MIT-portion information and dependencies remain unchanged; no install/upgrade/resolve/download.

Cache filenames derive solely from the identity hash, never a target-provided path. Load reprojects/authenticates source and validates an8MB-bounded JSON envelope, exact identity and raw output hash. It rejects corrupt/stale/foreign/oversized data, final symlinks/FIFOs and unsupported cache-platform primitives. Nodes<=20000,edges<=50000; scalar metadata types/lengths are bounded. Missing/corrupt optional context is unavailable, not an empty complete graph. Authenticated source bytes stay in immutable tuples for indexing; no second whole-corpus Git pass.

Build locks one identity using nonblocking flock. It writes only generated temporary materialization/output, checks source before/after extraction, validates envelope/size, flushes/fsyncs a temporary cache file and atomically replaces the final envelope. Failed/cancelled extraction does not publish a partial new artifact or destroy an existing good one. Lock/atomic-cache/platform unavailability is explicit. This is local developer cache concurrency, not a multi-tenant persistence service.

### Restricted extraction boundary

Only `graphify.extract.extract(paths,cache_root,root,parallel=False,max_workers=1)` runs. The default graph builder is never used, so its additional collapsing behavior is not introduced. The raw extractor's own missing edges remain missing.

Linux/Python3.12 and existing Bubblewrap/libseccomp are required for the explicit builder. The worker sees `/input` and `/deps` read-only, fresh output/cache and scratch tmpfs, a cleared environment and no host home/credentials/GPU/provider sockets. Network/user/PID namespaces, dropped capabilities, disabled further user namespaces and seccomp deny sockets, fork/clone and exec after bootstrap. Pre-import checks validate source/dependency EROFS, namespace separation, caps, private-configuration absence and denied process/network creation. The fixture source is not on `sys.path`; an audit guard rejects imports/execution named from it. Fixed pinned AST extraction—not arbitrary hostile-text recompilation—is the no-target-execution contract.

Ceilings:2GiB address space,60CPU seconds,128process/FD maxima,64MiB file/output tmpfs,256MiB scratch,120s absolute supervisor deadline and8MB captured-output cap. Stricter inherited hard limits are retained rather than raised. Process group termination handles timeout/cancellation. No network/model/document/semantic/assistant route or host extraction fallback. Unavailable support leaves indexing unavailable. There is no production claim for other platforms, Python versions or hostile multi-tenancy.

### 02C — identities, relationships and uncertainty

The provider uses AST only to validate definition names/ranges and containment anchors. It never reconstructs a missing node, call target, test edge or call site. Duplicate/conflicting IDs are quarantined, including one surviving `Run()` node with two definition containment sites. Bare-name ambiguity does not choose the first candidate. Exact path+qualified-name lookup is available programmatically.

Callers select incoming raw`calls`,callees outgoing`calls`; imports retain`imports`/`imports_from`. Related tests filter incoming caller paths; this is not test coverage. Endpoints, source/target paths/symbols, available site, confidence and bounded origin/context provenance are retained. Callee/import queries expose authenticated call/import-site leads and target metadata, not full callee contracts. Raw artifact multiplicity is preserved; retrieval clipping is bounded/explicit, and omitted upstream repeated sites are never synthesized. Dynamic, missing and unsupported relationships remain unknown. Every usable graph answer is partial contextual leads, never semantic proof or proof of absence.

### Scoped 02D — existing-tool consumption and shared work

The profile requires **both** `graphify_enabled=True` and a nonempty explicit snapshot artifact directory. Default false/empty leaves original lexical responses, invalid-symbol guards, model payloads and worker config projection unchanged. It performs no Graphify import, artifact lookup or extractor launch. Remote CLI skips legacy indexing when the snapshot artifact profile is selected; runtime does not even initialize the mutable graph client for any snapshot review.

`SnapshotLeadRetrieval` wraps the existing lexical index, with four actual queries,20unique source spans and16000shared characters for source windows plus serialized match/relationship metadata. Graph and fallback share these limits; failed graph work consumes a query. Duplicate/cached identical lookups return the previously admitted selections rather than new context or a reset quota. Graph results are capped at40leads per query; raw artifact retains the complete supplied rows. Existing model/prompt budgets remain unchanged; this character cap is not a tokenizer guarantee or a bound on every wrapper byte.

Thirty-second retrieval admission/loop deadlines propagate through source projection, artifact validation, definition indexing and fallback reads. Definition-site maps avoid quadratic validation scans. In-flight Git calls keep their existing subprocess timeouts: retrieval timing is not hard cancellation of an already running read. Explicit extraction separately has an absolute supervisor deadline.

Every admitted window comes from the selected-side snapshot reader, with exact file/excerpt hashes, revision/path/span. It is registered as a **truncated window SourceObservation**, never a complete file/function or verified relationship. EvidenceView and all existing source/promotion/refutation checks remain authoritative. Graph-related paths do not grant arbitrary model `read_source` permissions. The same facade/cache is used for native packaging and downstream exact witness allowlists.

Optional leads are not the legacy verifier client. Graph presence cannot make a previously partial review completed through that old proxy. Retrieval clipping becomes an explicit degraded/unresolved context stage. Treatment/artifact IDs/query status are traceable in `optional_graph_context`; native packaged graph matches retain relationship/artifact provenance. Bundle checkpoints are disabled for the optional profile to avoid restoring selections from another graph context; existing durable job checks bind the enabled profile and hashed root. Cache changes are not authenticated semantic revisions, and no graph data mints verification provenance.

The conservative old multi-file graph-health safeguard remains. Full replacement by required-obligation health accounting is **remaining original02D work**, not a new phase or a claim that Phase02 is closed.

## Execution flow example

An API signature changes while an aliased caller is unchanged. An explicitly built HEAD artifact binds those Git bytes and the pinned extractor. A review opts into its cache; `BundleAgent` asks its existing `graph_callers` tool. Incoming raw edges select the unchanged caller; the shared facade reads the call-site window from HEAD and admits it with source hashes and contextual relationship metadata. Existing semantic packaging receives the same match shape; proof/reflection can collect that backend-selected path through the existing evidence view. No graph edge establishes the allegation or refutation. Missing/stale/conflicting output uses lexical fallback or records a bounded omission. BASE queries use their own artifact/revision and cannot borrow HEAD.

## Tests, attempts and independent review

All project/upstream execution was inside restricted sandboxes. Host scripts use trusted stdlib orchestration/hashing only. Source/dependencies read-only, private scratch/fixture loopback, no host credentials/live provider/network. No review-model inference, benchmark rerun, target module execution, package install or model download. Existing regression fixture/oracle code runs only in the established test sandbox; that is not a new production target-execution capability.

Commands:

```text
/usr/bin/python3 -I -S -B .validation/02bcd-20261218/validate.py red tests/test_snapshot_graphify.py
/usr/bin/python3 -I -S -B .validation/02bcd-20261218/validate.py focused-sealed tests/test_snapshot_graphify.py tests/test_snapshot_runtime.py tests/test_pr_snapshot_investigation.py tests/test_evidence_transport.py tests/test_production_contract.py tests/test_durable_reviews.py tests/test_qualification_reliability.py tests/test_00c_diagnostic_replay.py tests/test_phase74_graph_ops.py tests/test_v4_symbols.py
/usr/bin/python3 -I -S -B .validation/02bcd-20261218/validate.py native-context tests/test_snapshot_graphify.py -k native_semantic_package
/usr/bin/python3 -I -S -B .validation/02bcd-20261218/extractor-smoke-sealed.py
/usr/bin/python3 -I -S -B .validation/02bcd-20261218/validate.py full-sealed tests
/usr/bin/python3 -I -S -B .validation/02bcd-20261218/cli-helps.py
```

Each attempt preserves exact expanded argv, immutable source manifest, child exit, terminal/JUnit and omissions/skips; supervisor exit0 alone is not test success. Counts overlap and must not be summed.

| Attempt | Observed result |
|---|---|
|red|3desired API assertions fail before implementation;zero errors/skips|
|focused-v1|41passed|
|focused-v2|148passed/2failed; stricter cache schema rejected nonstring source locations before provider query, so test expectations were corrected to assert early rejection|
|focused-v3|179passed|
|focused-v4|248passed/1failed; test monkeypatch of global Popen preceded its own Git setup; moved mock after setup, without weakening production checks|
|focused-final /focused-final-v2|257passed /259passed|
|focused-sealed|261passed,zero failures/errors/skips,child0; before adding the separate native packaging assertion|
|native-context|1passed/61deselected,child0; actual BundleAgent packaging with a deterministic scripted response, not model inference; graph caller consumed and unresolved status retained|
|initial full-final|1022passed/5existing Docker skips,zero failures/errors,child0|
|full-sealed|1030collected/1025passed/zero failures/errors/5existing Docker skips,child0; includes62new graph regression cases|
|five existing CLI helps|all five child exits0; no network/install/inference|

Production extraction smoke: first attempts1/2failed before Graphify because the inner requested64MiB file cap exceeded the outer test hard limit32MiB. The builder now retains stricter inherited ceilings. Smoke3failed before Graphify because the outer namespace mounted its local`/proc` read-only, preventing the inner uid-map bootstrap. For the dedicated boundary test only, outer nested-userns and namespace-local writable proc allow launching the actual production inner sandbox; that inner profile still disables further user namespaces and uses read-only proc/source/dependencies with all restrictions intact. Smoke4,finalandsealedeach passed1integration test: actual default builder/extractor/worker built HEAD and lazy BASE, loaded separate artifacts and retrieved an aliased caller. A top-level-raise sentinel in the synthetic target never executed. Failed attempts are preserved; no unrestricted fallback or silent retry. The full regression sandbox retains its stronger no-nested-userns/read-only-proc setup.

The full suite covers all newly added focused cases, original evidence/promotion tests and deterministic six-case native replay. Archived answers/outcomes remain unchanged; replay usage counters are historical, not fresh inference/quality evidence. No frozen qualification threshold/gold/score changed. Recorded Graphify outputs in unit tests are explicit replay fixtures, not new extraction accuracy measurements. Current tests introduce no simulated semantic proof from a passing helper.

Independent read-heavy implementation and security/evaluation reviews found: legacy CLI indexing/client initialization under opt-in; disabled invalid-symbol behavior; unbounded provenance bypass of character limits; missing enabled worker-profile binding; repeated Git reads and insufficient deadline/index-loop checks. All were fixed, with regressions. Main review also fixed JSON round-tripping of source omissions. Final rechecks were clear, conditional on final tests/seals. Callee/source scope and in-flight Git timeout limitations are explicit. Reviewers did not edit or execute project/target code. Receipts: `independent-review.md`, final source/document recheck and integrity manifests in the run directory.

## Integrity, remaining limits and learning checkpoint

Final receipts bind exact changed members, source/test projections, raw fixture copies, task docs and test artifacts. Pre-existing work and historical artifacts are preserved; lifecycle STATE changes are recorded separately rather than rewriting prior seals. HEAD/index remain unchanged. No dependency or service additions.

Graphify remains optional/off by default. Qualified upstream losses, broad Python runtime semantics, complete dependency/test coverage, clean-lock reconstruction/stale editable metadata, live Docker and non-WSL platforms remain unqualified. Context wall/character limits are not in-flight cancellation/token proof. Installed metadata/source pins are not loaded-code attestation. Local atomic cache is not a production hostile multi-tenant guarantee. This implementation adds source-backed context leads, not detection quality evidence.

Concepts for the owner:

- A **Git snapshot** names immutable source; BASE and HEAD are distinct namespaces, not mutable checkout states.
- A **content hash** checks bytes and cache identity. It cannot prove a call target, expected behavior or defect.
- **Frozen dataclasses plus JSON/bytes** prevent accidental mutable aliases in returned artifact values; fresh dictionaries are views. A frozen outer object alone would not freeze a nested dict.
- A **directed edge** answers incoming versus outgoing navigation. Multiple rows can share endpoints; collapsing them can lose call sites.
- **AST validation** identifies which definition/range a node claims. It does not resolve dispatch or repair Graphify's missing graph.
- **Atomic publication** keeps readers from seeing half-written artifacts; a lock limits duplicate writers. Validation still precedes publication.
- A **shared admission budget** limits graph plus fallback work and returned context together. A cached answer preserves the same backend-selected witnesses, rather than obtaining new evidence for free.
- A **source observation** authenticates a quotation at a pinned path/revision. Its graph-selected origin remains uncertain; existing verification must establish any semantic conclusion.

Interview questions: Why keep the legacy verifier clientNone? An optional graph's presence must not change refutation or completion authority. Why quarantine one node with two definition sites? Case-folding can hide a second Python definition even when the surviving node looks valid. Why separate explicit build from review-time load? It makes extraction/privacy/resource cost controlled and keeps missing optional infrastructure from silently running target-adjacent tooling.

Acceptance boundary: owner review of this scoped implementation and limitations. Do not automatically enable Graphify, commit, close the remaining02D boundary or begin Phase03.
