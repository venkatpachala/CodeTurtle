# Task 02A — Graphify feasibility and Phase 01 closure

Status: inspection COMPLETE; extraction qualification NOT RUN; execution approval pending.
Base: `178d9fb5772e6f1810a8f7678625b430ec28c26f`, branch `vnext/01d-input-identity`, 2026-12-18, Codex. Current source identity is the accepted 612-entry manifest, not clean HEAD alone. Scope: owner-authorized closure, read-only upstream/source investigation and bounded experiment design. No production changes.

## Phase 01 closure and checkpoint proposal

Owner accepts original 01D and closes Phase 01 as completed implementation and deterministic qualification with documented limitations. Accepted results: full suite 963 passed / zero failed / five existing Docker skips; focused 150 passed; exact CI 468 passed / five skips, overlapping the full suite; five CLI helps exit 0. Canonical pinned Git input, explicit API inventory reconciliation, authenticated scope/reviewer identity, truthful metadata/drift handling, publication/recovery bindings and schema 2.6 safeguards are accepted. Independent implementation/evaluation reviews are recorded in the original report. These are accepted historical measurements, not rerun here.

Before editing STATE, trusted stdlib hashing verified **612/612 source entries, 5/5 reviewed engineering documents and 20/20 exact changed members**, zero mismatches. Receipt: `.validation/02a-feasibility-20261218/integrity-before.json`. Original manifests and historical reports remain untouched. Negative six-case native diagnostic remains accepted: 0/3 defects promoted, precision undefined, recall 0%, count F1=0; no improved recall, general model reasoning or production qualification follows. Carry clean-lock/stale-metadata, Docker/platform, character/token and admission-time wall limits, unsupported source/path/dynamic semantics and nonattested dependencies/loaded-code limitations.

Exact local checkpoint proposal: parent must remain the full SHA above; retain current branch; proposed message `Complete Phase 01 input identity and deterministic qualification`. Use precisely `.validation/02a-feasibility-20261218/checkpoint-members.json` (copied byte-for-byte from the accepted 20-member inventory). It contains seven production files, eight test/helper files and five engineering documents:

```text
cli/commands/review.py
core/input/preparation.py
core/input/snapshot.py
core/output/publication.py
core/review/checkpoints.py
core/review/worker.py
core<isolated-runtime>/review_runtime.py
docs/vnext/LLD.md
docs/vnext/ROADMAP.md
docs/vnext/STATE.md
docs/vnext/phases/01-foundation.md
docs/vnext/tasks/01D-20261218-implementation.md
tests/input_identity_helpers.py
tests/test_00c_diagnostic_replay.py
tests/test_input_identity.py
tests/test_pr_snapshot_investigation.py
tests/test_production_contract.py
tests/test_remote_inventory.py
tests/test_reviewer_identity.py
tests/test_v4_sandbox.py
```

For STATE only, propose the saved approved blob `.validation/02a-feasibility-20261218/approved-STATE.md`, SHA256 `4e2cad4b1156c21bc075b1e75cbceef81f639ebca4a92334df582db17c339be2`; leave the newer closure/Phase 02 lifecycle bytes in the working tree. Other members use their inventory hashes. Before any later authorized staging: recheck HEAD/branch, empty index, all member hashes and exact staged membership; then inspect staged diff and verify parent/content after commit. Do not use broad `git add`. Exclude this report, new closure STATE bytes, all validation artifacts, skills/configs, planning pack, unrelated docs and `prf_check.py`. **No staging, object writing, branch change or commit performed.** Approval of this proposal would be separate from execution approval.

## Verified upstream and dependency identity

Official upstream is [Graphify-Labs/graphify](https://github.com/Graphify-Labs/graphify), corroborated by installed distribution metadata and [PyPI 0.9.50 metadata](https://pypi.org/pypi/graphifyy/0.9.50/json). Python distribution is **graphifyy**, import package **graphify**, CLI **graphify**. Qualify existing **0.9.50**, tag [v0.9.50](https://github.com/Graphify-Labs/graphify/tree/43d54acbfa9e731f7a592bb582c1f4b9d48ed73e), commit **43d54acbfa9e731f7a592bb582c1f4b9d48ed73e**; do not silently track latest/default branch (`v8`). GitHub API tag response and repository metadata retained locally. Eight inspected implementation files fetched from that immutable commit exactly match installed bytes: extract, build, ids, serve, cli, cache, extractors/engine, symbol_resolution. This is a scoped source match, not whole-install attestation.

License: Apache-2.0; upstream NOTICE preserves pre-relicensing MIT portions and LICENSE-MIT. Retain LICENSE, NOTICE and LICENSE-MIT with redistribution. Inspected immutable files and hashes are in `upstream-source-manifest.json` under the run directory.

Python >=3.10; required NetworkX >=3.4, NumPy >=1.21, RapidFuzz >=3 and tree-sitter >=0.23,<0.26 plus many language grammars, including Python >=0.23,<0.26. MCP extra adds mcp >=1,<3 and starlette >=1.3.1,<2; watchdog, Neo4j, FalkorDB, document/semantic and clustering extras are optional. Full exact requirements are retained in the fetched pyproject and installed METADATA; existing `uv.lock` already pins 0.9.50. Root pyproject lower bound `>=0.9.50` alone is not a reproducible pin. Wheel SHA256 `2eff8219a8759fcbb7390b6604114090d5c2ca0a06a0dec07324183e63c38aa4`; sdist `1758fa973a8a6dc27ca5271ecf3ef55fa619da77a1120bf8bf685a865f20283f`, matching current lock. No package archive downloaded or installed. Later runs must use frozen dependencies without resolver/network changes; clean reconstruction remains unqualified.

## Observed capabilities and limitations

Observed implementation below, rather than advertising claims, governs the proposal. Immutable source links: [extract.py](https://github.com/Graphify-Labs/graphify/blob/43d54acbfa9e731f7a592bb582c1f4b9d48ed73e/graphify/extract.py), [engine.py](https://github.com/Graphify-Labs/graphify/blob/43d54acbfa9e731f7a592bb582c1f4b9d48ed73e/graphify/extractors/engine.py), [build.py](https://github.com/Graphify-Labs/graphify/blob/43d54acbfa9e731f7a592bb582c1f4b9d48ed73e/graphify/build.py), [serve.py](https://github.com/Graphify-Labs/graphify/blob/43d54acbfa9e731f7a592bb582c1f4b9d48ed73e/graphify/serve.py).

`extract.extract(paths, cache_root=None, *, root=None, parallel=True, max_workers=None, resolution_context_nodes=None, resolution_context_edges=None)` returns dictionary nodes/edges. Pipeline: per-file tree-sitter extraction/cache; cross-file import/name resolution and language resolvers; optional builder normalization/dedup; graph serialization. Python functions/classes/methods, containment, imports, direct calls and references/type-related leads are present. `_import_python` records import aliases; package-import repointing and Python resolution facts exist. This establishes implemented paths, not their measured accuracy.

| Relationship | Qualification treatment |
|---|---|
| definitions, containment, class methods | Supported syntactic candidates; verify path, qualified name, definition span and collisions |
| imports/imports_from, relative/package imports | Implemented; distinguish external/unresolved from in-repository targets |
| direct calls and cross-file imported/aliased calls | Implemented candidates; validate call site and independently annotated endpoint; no sound/complete dispatch claim |
| incoming callers / outgoing callees | Extracted edge endpoints permit separate traversal; existing CodeTurtle facade does not |
| unchanged callers and public/private helpers | Query full snapshot corpus; names/visibility do not justify excluding callers |
| related files/tests | Derive candidates from validated imports/calls and existing test-path heuristic; no established dedicated Python test-coverage relation |
| decorators, inheritance, callbacks, references | Preserve exact relation/provenance; references/indirect leads must not become calls |
| monkey patching, getattr, eval/exec, runtime imports, arbitrary dispatch | Unsupported or ambiguous; no absence/refutation claim |

IDs use path/name parts with Unicode normalization, case folding and punctuation collapse (`ids.make_id`); these are not collision-free Python identities. Bind to side/path/qualified name/span, detect collisions and return multiple candidates. Nodes and edges expose `source_file`, `source_location` commonly `L<number>`, relation and confidence such as EXTRACTED/INFERRED; fields can be absent and generally do not supply authenticated full ranges or Git hashes. EXTRACTED is extractor provenance, not verified runtime semantics. Expand source ranges using existing AST/excerpt readers and authenticate bytes.

Persistence: extraction dictionaries use nodes/edges; graph.json uses NetworkX node-link nodes/links, graph attrs, direction flags and optional hyperedges. Disk cache supports per-file reuse; incremental extraction accepts unchanged resolution-context nodes/edges, and CLI supports merge/watch workflows. These do not establish CodeTurtle snapshot invalidation. Initially rebuild each small pinned side; qualify incremental behavior later against cold rebuilds.

**Important loss boundary:** `build_from_json(..., directed=False)` defaults to an undirected Graph. It stores `_src/_tgt`, but can drop reverse same-relation edges and collapse multiple relations/sites per pair; even DiGraph can collapse repeated pairs. Do not use its default graph as a complete caller inventory. Prefer the raw `extract.extract` nodes/edges persisted without semantic merging, keeping edge multiplicity and original provenance. This is serialization/adaptation of Graphify output, not a competing extractor. Existing graph.json may be loaded only with declared lossy coverage; never reconstruct lost edges. If raw schema fails qualification, reject directional capability rather than implement custom resolution.

MCP has query_graph, get_node, get_neighbors, shortest_path, graph_stats and other tools; responses are text. get_node uses substring/first match; neighbors distinguishes stored incoming/outgoing internally, but CodeTurtle discards structured meaning. Direct Python extraction plus structured JSON is the smallest qualification interface; internal API stability is protected by exact version and schema fixtures. Query structured raw edges locally; do not parse prose as resolved semantics.

CLI `extract --code-only` skips semantic extraction; deterministic AST requires no model, credentials or GPU by source inspection. Semantic/doc paths can invoke external backends. Existing CLI can preserve an older semantic layer even on code-only force rebuild: use a fresh isolated artifact directory, never an inherited graph. No runtime no-network claim has been measured yet; enforce network denial and no credential inheritance in the approved run. Do not invoke install hooks, assistant skills, introspection, LLM dedup, document ingestion or telemetry-capable integrations.

Current WSL observations: 16 logical CPUs, 7,981,132 KiB total RAM (~7.61 GiB), ~5.84 GiB available at inspection, ~934 GiB filesystem space available. These are point samples, not peaks. AST/JSON processing is CPU/RAM/storage work, no GPU required by this route; NetworkX graphs and default CPU-count parallel extraction can amplify RAM. Propose serial extraction (one worker), 2 GiB memory, 120s wall per side, 60s CPU, 128 PIDs, 64 MiB outputs, 256 MiB scratch; measure actual peak RSS/bytes/time before widening. No indexing measurements or GPU qualification exist.

## Existing seams and smallest adapter

Current source/tests inspected; source bindings are the accepted manifest plus base SHA. Independent read-only exploration confirmed these seams and limitations.

| Existing file/API | Reuse / bounded change after approval |
|---|---|
| `core/input/snapshot.py`: ReviewSnapshot, GitSnapshotProvider.read/paths/change_inventory | Authoritative regular Git blobs, bounds and side identity; BASE resolves comparison_base_sha or base_sha |
| `core/intelligence/changes.py`: compare_python, build_change_context, SymbolChange | Changed-symbol seeds incl. nested names/signatures; 50-file/100-symbol limits, explicit duplicate/parser/rename uncertainty |
| `core/input/impact.py`: SnapshotImpactIndex.search | Actual lexical baseline/fallback: 200 files, 2M chars, 20 hits; HEAD-only currently; retain omissions |
| `core/input/tools.py`: SnapshotBundleTools.read_source/_search_repository/graph_node | Reuse bounded reads and strict canonical observation registration; add validated provider, retain compatibility tool names |
| `core/input/excerpts.py`: capture_excerpt | Source ranges, bounded excerpts, unresolved dependencies |
| `core/review/evidence_transport.py`: EvidenceView.register/authenticate/context, resolve_evidence_context | Reauthenticate original source; graph metadata remains separate contextual provenance |
| `core/repository_knowledge/models.py`, provider.py | Extend existing shapes with artifact identity, direction, status, omissions and uncertainty; replace “structural truth” language |
| `core/repository_knowledge/graphify_mcp.py`, factory.py | Keep legacy interface; add adjacent structured artifact provider, no prose dependency for qualified traversal |

Current find_callers/find_callees both call identical `get_neighbors(..., relation_filter="call")`. `graphify_ops.run_op` conflates errors with empty lists. Snapshot runtime deliberately disables graph client (`review_runtime.py:495–496`); blanket missing-graph health at1020–1025 needs later obligation-aware replacement. `workspace.ensure_index` indexes mutable clones with SHA sidecar and up to3600s timeout: insufficient for sealed builds. Do not expand legacy repository_intelligence parser/import-resolver/Neo4j graph engine or require Qdrant.

Proposed files/APIs (new, not claimed present):

1. `core/repository_knowledge/artifacts.py`: GraphArtifactManifest and `build_or_load(provider, snapshot, side, config, limits)`. Materialize explicit eligible regular blobs, bounded paths and bytes; input manifest before/after; key by repository/snapshot/side/revision/tree/source-manifest/provider+dependency/config/schema hashes; bounded isolated extractor, output hash/schema validation, temp+lock+atomic publication; cancellation never publishes incomplete cache.
2. `core/repository_knowledge/graphify_artifact.py`: GraphifyArtifactProvider with `lookup_symbol(snapshot_id, side, path, qualified_name)`, `callers/callees/imports/related_tests(symbol_ref, limits)`. Store raw multiedges and build only bounded query indexes; lookup collisions ambiguous, no first-match selection. Returned EdgeResult carries complete/partial/unavailable, reason, omissions, artifact ID, source/target, relation, site, extractor confidence and resolution exact_syntax/inferred/ambiguous/unresolved. “complete” refers to completed bounded query, not semantic graph completeness.
3. Extend models/provider/factory and SnapshotBundleTools to validate paths/anchors through pinned reader; register source via current observations; retain graph relationship provenance separately. Existing graph quotas (four calls), source/context bounds and required-before-optional admission remain. Limit failure is explicit and lexical fallback shares remaining budget.
4. Later 02D only: wire validated provider into runtime, graphify_ops typed errors and obligation-based health. No policy/schema/prompt/verifier weakening. Related-test results never assert test coverage or successful execution.

Example: signature-changing `pkg/api.py:f` seeds HEAD incoming calls and lazy BASE incoming calls independently. A returned unchanged caller is resolved against that side's source, captured through SnapshotBundleTools and admitted under context limits. Graph relationship is a lead; authentic source citation is still not semantic proof. Missing/ambiguous/stale artifact triggers bounded lexical retrieval and unresolved obligations where material.

## Bounded deterministic retrieval experiment — proposed, not executed

Research rationale: the [survey v2](https://arxiv.org/html/2602.13377v2) separates change understanding/localization from comment generation and calls for explicit task/metric definitions and grounded evaluation. [CodeReviewQA](https://aclanthology.org/2025.findings-acl.476/) separates change type recognition, change localisation and solution identification. Apply that decomposition to diagnostic strata; neither work validates Graphify. This experiment measures relationship/witness retrieval only, not those papers' benchmark scores or model reasoning. No dataset download, labels in index, review model or oracle execution.

Freeze **12 synthetic BASE/HEAD fixture pairs**, four layouts (flat modules, package-relative imports, src-layout, nested packages/tests), <=20 Python files/100 KiB each. Cases: (1) direct call; (2) cross-file call; (3) module alias; (4) imported function alias; (5) signature change with unchanged caller; (6) changed caller with unchanged callee; (7) public/private helper chain; (8) related tests plus same-name distractor; (9) duplicate leaf names/case/punctuation ID collision; (10) add/delete/rename and BASE/HEAD edge reversal; (11) dynamic dispatch/getattr/monkey patch; (12) unavailable/partial/stale/foreign/invalid-path artifacts. Cases may contain several independently enumerated relationships; freeze exact denominator before execution, never invent it afterward.

Two independent annotators identify expected syntax relationships, directional endpoints/call sites, required source witnesses and unsupported/ambiguous states from both trees before seeing provider output. Reconcile disagreements, preserve alternatives and unknown labels. Keep gold and scorer outside extraction/reviewer mounts. These are development fixtures, not held-out recall evidence.

Arms: R1 actual SnapshotImpactIndex lexical path; R2 raw Graphify retrieval; primary adoption comparison R3 Graphify+lexical versus R1. Same pinned trees, eligibility manifest, seed list and total caps: <=200files/2Mchars input, four logical queries, depth<=2, <=20 witness spans and <=16,000 returned source characters per seed. R3 graph and fallback share caps; no free extra lexical budget. Same side-aware source read path; R1 BASE wrapper selects identical BASE bytes explicitly (current index is HEAD-only). Log logical and underlying operations, omissions and effective source consumption. Larger-input exploratory graph coverage must be a separate experiment, not part of this comparison.

Run serial on same WSL profile; one cold build per tree, one warm load, ten fixed query repetitions with balanced arm order. Preserve all failed/timed-out attempts; report completed-only and all-attempt latency separately, no silent retry. Negative artifact mutations are separate declared validation cases. No target Python imports/execution. Later harness files: `tests/fixtures/graphify_qualification/` (source-only trees), `tests/test_graphify_artifacts.py`, `tests/test_graphify_retrieval.py`, and `benchmark/graphify_retrieval.py` with evaluator-owned gold outside indexed projection. Reuse snapshot/investigation and phase74 graph-op tests; do not claim existing fakes test upstream accuracy.

Metrics: relevant witness recall (retrieved annotated units / all eligible annotated units), relationship precision (correct typed directional edges / asserted evaluable edges), supported-edge recall, anchor validity, query coverage, ambiguous/unsupported/unknown/omitted counts, changed versus unchanged and public/private/layout strata; cold/warm index seconds, peak RSS, disk/output/cache bytes, per-query median/p95 and failures. Lexical hits are witness leads, not false resolved edges; score retrieval for all arms and edge accuracy only where edges are asserted. Report numerators/denominators and small-N limits. Extraction success alone proves neither semantic correctness nor defect detection.

Proposed adoption gates, frozen before run: all stale/wrong-side/foreign/path tamper cases rejected; 100% admitted anchor validity; no fabricated exact resolution for ambiguous/dynamic cases; preserve all required direct directional fixture relations; evaluable relationship precision >=95%; R3 relevant witness recall >=R1 overall with no regression in required unchanged-caller witnesses and at least one demonstrated alias/cross-file gain within equal caps. All eligible small sides finish within proposed120s/2GiB/64MiB bounds; warm query p95<=1s. Failed gate => remain optional lead provider or defer adoption, preserving R1; no measured values currently exist. If finite fixtures pass, qualify only tested static subset. No mandatory database, comprehensive replacement parser or broad architecture cycle.

## Validation, independent review and next action

Commands performed: Git status/branch/rev-parse/diff reads, rg/sed/cat source reads, trusted `/usr/bin/python3 -I -S -B` stdlib file hashing and HTTPS GETs for public upstream metadata/source. Hash verification exit0; fetched pinned source matches eight inspected installed modules. No project or upstream module imported/executed; no pytest, model calls, install, model download, code transmission, stage or commit. Upstream files are untrusted data only. Existing accepted deterministic test evidence is retained unchanged.

Independent read-heavy seam review confirmed identical caller/callee behavior, prose-only MCP, mutable-workspace risks and reusable snapshot/evidence boundaries. Final independent documentation recheck found no material seam/closure error; upstream-specific claims were outside that reviewer’s inspection. Primary reconciled against source. Runtime capabilities, incremental accuracy, source privacy enforcement and resources remain unmeasured until the restricted experiment is approved.

Learning checkpoint: Graph identity is contextual identity, not Git authority. Three interview checks: Why raw edges? Default builder can discard direction/multiplicity. Why re-read source? Authentic graph bytes do not authenticate their relationship claim or source binding. Why R1/R3 equal caps? Otherwise added context budget confounds retrieval benefit.

Next requested authorization: restricted deterministic 02A fixture/harness implementation and extraction qualification using the existing pinned environment and the proposed no-network/no-credentials bounded profile. No installation or download is included. Phase02 implementation/integration acceptance and the separate exact Phase01 local checkpoint remain owner decisions. Stop here.
