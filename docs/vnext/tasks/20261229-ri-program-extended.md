# RI-0 through RI-7 repository intelligence program

**Status — PARTIAL.** R13D base `06bd199aea18729a6cd2a6bdeedeecc697e3a4ae`. Candidate code and fixture commit `865952573d18748100376c3729d8d371ef8379dc`, tree `5f994d00de41ab715f9255b17f394c7e130474a2`. Local branch `feat/repository-intelligence-engine`, 2026-12-29. The [first-slice record](20261229-ri-program-first-slice.md) documents the frozen baseline, original architecture research, historical inputs and initial tests.

## Problem and source trace

The first slice could deliver an unchanged imported consumer into canonical investigation and preserve a gap. The independent verifier had no cross-file default rule. Definition, import and call-site lookups also carried separate parsing and resolution paths. The continuation initially failed four end-to-end tests when `recover_claim_context` wrote to an undefined ledger variable. Updating the actual recovery ledger let the proof call run. Independently replayed candidates also need a changed-line anchor, so the default rule uses the exact added signature line.

| Historical role | First observable loss and current result |
|---|---|
| Falcon fixture and attribute-provided receiver | Pinned source is available. Receiver binding and source selection still omit the relevant caller. The existing receiver hints and new explicit import lane supply navigation for bounded fixtures. The exposed replay still delivers 25/40 lines. |
| Metaflow public caller and URL construction | Source selection still lacks both missing caller windows. Default-profile Graphify degrades and the lexical path continues. Unassessed and admission runs retain 66/165 and 48/165 lines. |
| Click A parser and validation | A longer tool guide displaced a previously delivered four-line witness in both arms. Compact descriptions restored the previous 68/146 lines while retaining the new tool entries. Full parser and validation coverage remains open. |
| Click B environment and intent | The final lexical run additionally delivers the 11-line argument test window. The Graphify-assisted arm still omits that window. Both arms omit the three-line release note. The historical first loss for some intent evidence remains unknown. |
| Callback registration and native dispatch | Named callable arguments, including nested call expressions, can be located by exact explicit import. Callable execution, closure cells, stored callbacks, and subprocess behavior remain unresolved. |
| Requirement and proof promotion | Source navigation supplies a lead. The default rule independently needs a deterministic return transition and unchanged authority. Missing or updated authority leaves the finding unresolved. |

## Design and implementation

The first-slice [comparative architecture decision](20261229-ri-program-first-slice.md#architecture-decision) cites pinned Python tooling, Alibaba Open Code Review, Graphify, SCIP and related primary sources. This checkpoint continues with the native AST option beside the existing providers. A Graphify-only change would leave lexical binding, call arguments and invocation independently unmodeled. Jedi, Pyright and external indexes remain unqualified alternatives, with their integration and dependency trade-offs documented in that decision. There is no cross-process index service. The per-review hot set is enough to measure reuse and keeps dependency invalidation simple. Semantic edges can be rebuilt per query, so an unchanged caller blob can bind to a different export on the opposite revision.

| Workstream | Implemented evidence and limits |
|---|---|
| RI-0 baseline and protocol | R13D source and the earlier captures are preserved. Exposed paired fixtures keep lexical and combined arms, planned modes, raw wire requests, skips and distinct evaluator storage. Full historical funnel telemetry is absent for some early losses. |
| RI-1 index | `core/repository_knowledge/python_index.py` indexes file-local definitions, overload declarations, lexical bindings and imported call or callback references. `core/repository_knowledge/snapshot_graph.py` attaches it to canonical retrieval. Every captured span is authenticated for path, bytes, side and revision. Same-path operation comparison preserves duplicates and overload ambiguity. Automatic rename continuity and a standalone complete documentation index remain open. |
| RI-2 resolution | `core/review/navigation.py` resolves explicit relative and aliased imports, qualifying class members and following bounded package exports. `find_references` captures an explicit callable argument separately from an invocation. Existing source navigation covers selected local constructors, annotations, fixtures, inheritance, and superclass clues. Complex decorators, descriptors, dynamic import and method resolution remain open. |
| RI-3 flow | `core/review/default_flow.py` handles the direct default path. `core/review/repository_flow.py` follows bounded local assignments, aliases, receiver fields, positional or keyword binding, changed returns, and conditional expression arms. Reverse lookup follows reaching local definitions or one imported return. Branch selection, runtime receiver identity, and arbitrary control-flow joins remain open. |
| RI-4 impact | `core/intelligence/change_impact.py` records directional syntax and signature changes covering additions/removals, parameters, defaults, attribute writes, guards, returns, imported names, validation, exceptions, invocations and module configuration assignments. Unknown placement effects yield a partial impact record. The tool exposes source-backed questions and does not infer behavioral direction from structural changes. |
| RI-5 delivery | `core/review/context_selection.py` uses native references after a relevant re-export seed and a failed caller lookup within the existing budget. `core/review/source_tools.py` captures indexed alternatives through the same source observations and delivery receipts as lexical or Graphify work. Repeated call sites share one source window. Mandatory proof evidence still uses existing packing and caps. A new persistent ranker or semantic search service was unnecessary for this scope. |
| RI-6 incrementality | Two revision inventories are materialized under a lock and published on completion. Up to 16 file-local ASTs, with definitions and call sites, reuse blob SHA-256 within the review. The bounded scan reads up to 48 eligible files and applies source-size, import-attempt, result and deadline limits. Changed package exports and path inventories trigger fresh resolution, including after addition, removal or rename. Persistent storage and cross-review warm measurements remain unqualified. |
| RI-7 integration and qualification | `core/agent/bundle_agent.py` identifies the new semantic prompt. `core/agent/semantic.py` and `core/review/investigation.py` require the registered delivered consumer for the scoped claim. `core/verification/default_consumer_contract.py` and `source_verifier.py` replay it independently. `core/domain/finding_verification.py` and `core/runtime/models.py` cover stored evidence and authority rechecks. `core/output/publication.py` attributes unresolved obligations to a file when the review supplies one. |

The changed test files are `tests/test_ri_default_flow.py`, `tests/test_ri_python_index.py`, `tests/test_ri_repository_flow.py`, `tests/test_repository_exploration.py`, and `tests/test_semantic_review.py`. Together with the source paths in the table, this is the code and fixture inventory relative to `7b2be43`. The architecture and task record update is a separate local documentation change.

### Verified example

An unchanged `client.read()` calls `timeout()`, which forwards its default to an unchanged arithmetic helper. The signature changes from 2 to 3. Pinned caller evidence reaches canonical discovery, and the exact consumer enters the proof request. The proof proposes BASE 4 and HEAD 5. The independent rule reads both complete files on both revisions, checks the local import and evaluates the bounded call, then checks the explicit unchanged compatibility declaration. The medium finding is nonblocking and has six citations, covering both origin signatures, both contract lines and both consumer bodies. The same fixture with an intentional authority change retains an unresolved verification record and yields zero product findings. Serialized records round-trip through the review model.

The verification scope is an ordinary local import of the pinned source in a supported invocation. Binding uniqueness is checked from both pinned inventories when the live verifier runs. Stored source replay rechecks the modeled computation and cited authority. It has no independent copy of the repository inventory, and therefore cannot re-derive inventory completeness from its four cited files alone.

## Tests and evaluation

The seven-module focused command below passed 140 tests. Earlier runs preserved the undefined-ledger failure, the initial Click clipping regression, a fallback proposal that consumed a needed context query, and a test harness assertion that expected inline observations where the runtime retains references. The corrected fallback requires a concrete package re-export seed and leaves a capture slot available.

```bash
v=.validation/ri-program
python3 "$v/validate.py" "$PWD" tests/test_ri_default_flow.py tests/test_ri_python_index.py tests/test_ri_repository_flow.py tests/test_semantic_review.py tests/test_context_questions.py tests/test_repository_exploration.py tests/test_r13a_budget.py -q --tb=short
python3 "$v/ri-final-shards.py"
python3 "$v/qualify-wheel.py" "$v/ri-final-exact" wheel-ri-final
python3 "$v/compare-click.py" click-ri-final "$v/ri-final-exact" 865952573d18748100376c3729d8d371ef8379dc
python3 "$v/exposed-harness/run.py" ri-final "$v/ri-final-exact"
python3 "$v/exposed-harness/score_v2.py" ri-final
```

Every command above exited 0. The clean code checkout covered all 145 test modules across 12 isolated groups with Graphify extraction enabled. Results were **1,879 passed, 21 skipped, zero failures or errors**. The R13D input-identity gate separately passed seven tests. Skips cover five live Docker tests and 16 tests requiring frozen diagnostic or evaluation mounts. A prior full run on `661cac6` had 1,873 passes and 21 skips. The installed wheel passed seven offline CLI checks, with the static preview and report each returning the expected incomplete review exit code 2. Wheel SHA-256 `e15d265c9f97db2946c4a302403bcda95f6bbc84e9fe6ae7bd7493dce1e96f`. The harness used the locked Python 3.12.16 environment, pinned Graphify 0.9.50, Bubblewrap with an empty environment and no network, read-only source and bounded resources. The append-only command, test, graph, and wheel receipts are retained under `.validation/ri-program/`.

### Exposed Click comparison

R13D figures use the preserved matching replay. Each pair below reports the observed final request, source delivery, and shared retrieval usage. These coverage values span the captured request sequence.

| Arm | Annotated lines | Complete windows | Proof characters | Proof wire bytes | Queries |
|---|---:|---:|---:|---:|---:|
| A lexical | 68/146 → 68/146 | 3/9 → 3/9 | 21,828 → 21,915 | 25,626 → 25,786 | 4 → 4 |
| A Graphify-assisted | 68/146 → 68/146 | 3/9 → 3/9 | 21,998 → 21,880 | 25,818 → 25,753 | 4 → 4 |
| B lexical | 11/25 → 22/25 | 2/4 → 3/4 | 21,942 → 21,824 | 26,227 → 26,162 | 12 → 13 |
| B Graphify-assisted | 11/25 → 11/25 | 2/4 → 2/4 | 21,903 → 21,990 | 26,403 → 26,563 | 17 → 17 |

All four proof requests fit the existing 22,000-character cap. The Click B lexical run retained nine of ten authenticated observations, up from seven. The proof instruction decreased from 2,215 to 1,894 characters. The added 11 annotated test lines reached a request in the sequence, and all four cells produced zero findings. The final lexical pairs took 3.70 and 6.43 seconds at 66,436 and 69,648 KiB peak RSS. The Graphify-assisted pairs took 9.37 and 8.78 seconds at 94,688 and 98,372 KiB peak RSS. These are single-session end-to-end measurements with concurrent offline work.

Both revisions loaded Graphify in both Click cases. Click A recorded 1,461 raw nodes and 1,038 validated records per side, with 3,779 raw edges per side. Click B recorded 1,429/1,430 raw nodes, 1,013/1,014 validated records, and 3,680/3,681 raw edges on BASE/HEAD. Directional validation rejected 14 conflicting and 33 unvalidated endpoints on each A side and 14 conflicting and 26 unvalidated endpoints on each B side. The complete rejection ledger includes unsupported kinds, unanchored source and quarantined endpoints. Graphify contributed one and four retained graph-attributed observations respectively, with **zero exclusive annotated witness lines** or query savings in the paired cells. The evidence supports retaining a lexical fallback and measuring graph contribution per repository before changing the default.

### Exposed Falcon and Metaflow comparison

All eight exact-input replay cells and independent observation scoring completed. Both changed operation windows reached requests in all eight cells. The four default-profile cells exercised degraded Graphify and preserved lexical retrieval. The paired BASE/HEAD witness counts, captured counts, caller-role coverage, query counts, request counts and dispositions match R13D. Request text sizes differ because of the new tool guide and packing. The scorer found zero invalid source observations.

| Replay mode | Wire lines | Complete windows | Queries | Requests |
|---|---:|---:|---:|---:|
| Falcon unassessed, both profiles | 25/40 | 4/5 | 4 | 4 |
| Falcon admission, both profiles | 25/40 | 4/5 | 4 | 5 |
| Metaflow unassessed, both profiles | 66/165 | 3/5 | 14 | 3 |
| Metaflow admission, both profiles | 48/165 | 2/5 | 15 | 3 |

These scripts exercise source transport and dispositions. Evidence recovered, admitted, delivered and used to verify are separate observations. The held-out reserve remains outside the exposed experiment.

### Incremental index benchmark

The exact code checkpoint ran 18 isolated source-only samples. Each process performed a cold BASE sweep, a warm BASE sweep, a HEAD sweep after a changed package export plus an add and rename, and seven bounded caller lookups. The table reports medians of three processes per size and cache setting. Sizes count synthetic callers, with two additional BASE files and three additional HEAD files. Cold duration includes first-use helper imports. Peak RSS covers the Python process and the synthetic source provider. No files are persisted by the index.

| Callers | AST capacity | Cold ms | Warm ms | Incremental ms | Query median ms | Peak RSS KiB | Parsed on HEAD | Reads reusing syntax on HEAD |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 8 | 0 | 29.745 | 0.692 | 0.863 | 1.279 | 42,620 | 27 | 0 |
| 8 | 16 | 27.926 | 0.226 | 0.432 | 0.602 | 42,600 | 2 | 25 |
| 64 | 0 | 32.795 | 6.734 | 6.618 | 1.431 | 42,860 | 195 | 0 |
| 64 | 16 | 31.727 | 2.547 | 3.222 | 0.804 | 43,040 | 66 | 129 |
| 256 | 0 | 52.733 | 24.209 | 26.364 | 2.022 | 43,584 | 771 | 0 |
| 256 | 16 | 37.846 | 10.425 | 12.630 | 1.342 | 43,496 | 258 | 513 |

The three cached HEAD sweeps each recomputed all 8, 64, or 256 relationships and found the changed destination. The largest cached sweep still reparsed callers as they cycled through the hot set. Reuse mostly came from rereading the small group of imported modules. Every bounded caller query reported omissions when the result cap or scan limit left remaining candidates. These timings isolate index behavior on small in-memory sources and do not estimate repository-scale review latency or broad reference recall. Commands and raw rows are in `.validation/ri-program/ri-final-index-benchmark-commands.json` and `ri-final-index-benchmark.jsonl`.

### Validation coverage

The new fixtures cover aliased and relative re-exports, unchanged source with a changed package binding, cyclic and shadowed imports, qualified class members, callable arguments, receiver attribute forwarding, cross-file return propagation, a conditional expression, an unreachable return, a same-line unrelated assignment, reverse tracing, directionally changed signatures and configuration, source identity and import collisions. Existing focused and full suites cover fixture and superclass leads, conflicting authorities, Graphify degradation, capture limits, concurrent retrieval, cancellation and near-cap proof. General closure execution, arbitrary import hooks, full conditional reaching definitions and a complete transitive dependency graph remain unsupported. An unsupported result preserves the scope and never supplies proof of absence.

## Independent review

The read-only architecture and verification reviewers found the recovery ledger error, direct access to a Python 3.12-only AST field, qualified import and overload handling regressions, duplicate caller windows, and missing report attribution. Focused controls cover those corrections. Soundness review identified built-in or standard-library module collisions, non-UTF-8 encoding declarations, syntax rejected by the compiler, native extension or symlinked module collisions, expired verification, and unreachable returns. Source replay rejects ambiguous module candidates and unsupported encodings, validates bounded source with compile-only checks, and checks budget again before a deterministic success. Navigation stops at the first straight-line return. The verifier’s origin contract is cited on both sides.

The structural comparison can see equal lists of return expressions after their placement changes. That case now yields an explicit unclassified impact. The cross-file requirement gate applies even when a proof reports a different kind of outcome. Tests and scripted replays ran under the existing offline restrictions. Target repositories supplied pinned files only. Paid inference and publication are outside this work.

## Learning checkpoint

1. **Why does an unchanged file need new binding work?** A re-export or package path can change independently of its bytes. Reuse syntax by content hash and resolve it against the current snapshot side.
2. **Why is a callback reference different from a caller?** Passing a function proves a reference at that expression. A registrar can store, wrap or ignore it. Execution still needs its own evidence.
3. **How can a default change become a verified finding?** Delivery establishes what the investigator saw. The independent rule checks the same binding and behavior anew on pinned source, then compares the result with unchanged compatibility authority.

## Acceptance boundary

The generalized direct-default vertical slice reaches a positive independently verified finding and a matched intentional control. The canonical path owns a usable bounded repository index and can recover callers without Graphify. It can explain selected cross-file value changes with authenticated leads and can verify the narrowly modeled form.

Historical receiver and public caller recovery, richer branch and callback flow, complete intent coverage, cross-review caching, and native analytical effectiveness remain open. The smallest proposed native experiment is one frozen development regression with a matched intentional control, using separately held annotations for exact evidence delivery, verification, and report outcomes. Native execution requires separate authorization. The existing default Graphify profile remains in place pending owner review of the paired results.

## Local checkpoints

- `661cac6` adds bounded snapshot indexing, flow, impact and independent default verification.
- `211bea7` tightens module uniqueness, budget checks and authority citations.
- `e710214` compacts the tool guide and recovers historical proof headroom.
- `8659525` adds imported callback references and verifies caller delivery in the generalized fixture.
