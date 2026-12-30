# RI-10 Codebase Memory MCP experiment

Status: PARTIAL for production qualification. Recommendation A retains native Python intelligence and Graphify in production. Codebase Memory remains an opt-in experiment.

Base `975bffc`. Experimental implementation `da41338` and `a7b35e0`. Evaluation used exact code `a7b35e0656ce0c95a1369b97f349763c28659d25`. Upstream v0.13.0 at `297cc707df4ec53f54e3abfe4e73713f545602a4`.

## Problem and source trace

RI-10 repaired how the reviewer carries an authenticated producer and consumer across model requests. This work tested whether a broader external call index could resolve the remaining navigation gaps and deliver additional claim-critical source under the same limits. Click A needs the downstream running parser and validation trigger. Click B needs the unchanged superclass behavior and its intentional-change context. Falcon needs a fixture-injected receiver. Metaflow needs linked nested callback, URL and process/CLI operations. These are different mechanisms, so reachability, type inference, value flow, and delivery were scored separately where observable.

The Codebase Memory fixture and actual upstream source identified a plausible navigation gain in callable-value and subprocess relationships. They also exposed omissions in Python assignment flow and pytest fixture injection and one incorrect local-to-fixture `WRITES` relationship. The source-level comparison explains the bounds of those relationships and the licensing and process model. [Capability matrix and source review](ri10-codebase-memory-research.md)

## Design and implementation

`CodebaseMemoryStore` reuses the same Git-backed Python projection, manifest, bounds, ownership checks, lock, byte recheck and atomic cache as Graphify. Build explicitly through `CodebaseMemoryStore(cache).build(provider, snapshot, side, binary=absolute_pinned_path)` for each side. Use the canonical provider and repository identity that will be available to the reviewer. The cache key binds repository, snapshot, side, exact revision, file hashes, binary pin, normalization code and configuration. The worker compares SQLite source hashes with the read-only projection, checks its format and index receipt, and retains omitted sources and upstream coverage counters.

The explicit native build starts the pinned release CLI inside a private PID and network namespace. The CLI can start a detached daemon at that version. A read-only mount, a private cache with UI disabled, a fixed command, bounded scratch, resource limits and a wall deadline contain the build. The CLI reads only authenticated Python files. The review path loads the normalized artifact without executing the native provider. No MCP/editor registration, target imports, Git hooks, API credentials, network inference, or native in-review daemon are required.

For example, a CBM `CALLS` row supplies the source and target declaration identities and an upstream source line. CodeTurtle verifies the declarations against the sealed side, checks containment at the source line, and marks the relationship inferred. The existing role matcher then selects a source window and rereads it through the authenticated provider. When selected and retained, the source observation participates in evidence deduplication, claim-directed packing, paired producer/consumer preservation, pending source delivery and adaptive review budgeting. The external edge cannot provide behavioral verification or requirement authority.

| Profile | Runtime selection | Artifact configuration |
|---|---|---|
| P1 | `lexical` | Native Python plus lexical |
| P2 | `graph_assisted` | Existing Graphify plus P1 |
| P3 | `codebase_memory` | Explicit `codebase_memory_artifact_dir` plus P1 |
| P4 | `graphify_codebase_memory` | Both stores plus P1 |

P4 keeps separate provider identities, availability, edge provenance and physical query charges on the shared retrieval budget. It interleaves lead rows under the existing cap and records ambiguity and truncation. Each provider still needs both sides for strict treatment. Existing defaults select Graphify as before. The experiment uses the runtime selection and standalone prebuild API. The report-only preview facade still accepts its existing lexical and Graphify profiles.

## Tests and evaluation

- The missing-profile test failed with `ValueError: unknown retrieval profile` before implementation. The restricted focused command `python3 .../validate.py "$PWD" -q tests/test_codebase_memory.py tests/test_snapshot_graphify.py tests/test_graph_readiness.py` then passed 84 tests. The exact-tree restricted run used `python3 -IB .../ri10-cbm-a7b35e0.py` and passed 2,071 tests across 12 groups with 21 existing skips. The baseline identity check passed seven separately. Every group exited 0. The regression cases cover pin rejection, normalized source direction, BASE/HEAD cache contamination, explicit opt-in and dual provenance.
- `python3 -IB .../qualify-wheel.py "$PWD" wheel-ri10-cbm-a7b35e0` exited 0 with seven installed-wheel CLI checks. The wheel was built and installed with the existing offline lock. The archived wheel SHA-256 is `1da7d3aceadd4af838cb13a962265f487473ee339d62307b67d1b41e2df4b81b`.
- `python3 -IB .../comparison/launch.py final01 all` produced 12 successful provider preparation cells and 24 successful review cells. P2, P3 and P4 each reached ready status on all six cases, with every selected provider loaded on both authenticated sides. Their fresh cold build receipts and warm read-only load times are separate from review duration. P2/P4 loaded prebuilt Graphify artifacts, so this does not close the prior strict cold Dask deadline.
- `python3 -IB .../paired-click/launch.py` produced eight successful matched Click transport cells. Both replay harnesses used disconnected responses, equal profiles apart from treatment, a 22,000-character request cap and 120,000-character aggregate review cap, and the existing verification/policy path. Only the post-review scorer accessed frozen historical annotations. No inference spend, target-code execution, or reserve-case access occurred.

### Generalized relationship qualification

The two frozen small fixtures exercised calls, aliases, receivers, tests, callbacks, subprocesses, class relationships, local writes and ambiguity controls. The upstream graph recovered 30/38 labeled positives per revision, with 0/30 predefined negatives hit. A separate spot check found that the only `WRITES` edge wrongly linked a local assignment to an unrelated pytest fixture. Another 235 presented relationships per side were outside the frozen labels, so the negative controls do not estimate global graph precision. Enabling test traversal surfaced the explicit test-only caller. The selected fixture-injected receiver remained unresolved in the upstream graph.

The canonical role probe queried each of 59 lexical declarations on each side, with scorer labels unavailable to the probe. It scores `CALLS` separately from the broader upstream relationship test. Every profile had 0/22 labeled negative hits in source navigation and admitted observations. The two sides produced the same totals.

| Per side | P1 | P2 | P3 | P4 |
|---|---:|---:|---:|---:|
| Source-navigation recall | 20/23 | 19/23 | 19/23 | 19/23 |
| Authenticated admitted recall | 14/23 | 13/23 | 14/23 | 13/23 |
| Physical graph queries | 0 | 59 | 59 | 118 |
| Total charged local queries | 59 | 98 | 95 | 152 |

Before source selection, Graphify returned 11/23 correct CALLS and one of the 22 negatives, the outer operation's misattributed nested call. Codebase Memory returned 20/23 correct and zero labeled negatives. P3 recovered a nested caller witness lost in P2 and P4 while matching P1. There was no admission gain over native and lexical. This role probe stopped at admitted observations. The historical transport replays separately measure retained and transmitted evidence.

### Six-repository admission replay

Counts are authenticated witness lines transmitted at least once. Each profile delivered the same complete-window counts for a given case. Ragas also had 16 diff-only witness lines across all four profiles, yielding 45/103 with exact diff lines included.

| Case | P1 | P2 | P3 | P4 | Complete windows |
|---|---:|---:|---:|---:|---:|
| Click A | 71/146 | 71/146 | 71/146 | 71/146 | 4/9 |
| Click B | 25/25 | 25/25 | 25/25 | 25/25 | 4/4 |
| Falcon | 25/40 | 25/40 | 25/40 | 25/40 | 4/5 |
| Metaflow | 48/165 | 48/165 | 48/165 | 48/165 | 2/5 |
| Ragas | 29/103 | 29/103 | 29/103 | 29/103 | 2/7 |
| Dask | 31/46 | 31/46 | 31/46 | 31/46 | 2/3 |

| Total across six cases | P1 | P2 | P3 | P4 |
|---|---:|---:|---:|---:|
| Physical graph queries | 0 | 44 | 44 | 88 |
| Returned lead rows, including repeats and rows later capped | 0 | 52 | 245 | 295 |
| CBM-attributed selected and authenticated source observations | 0 | 0 | 6 | 6 |
| CBM-attributed observations transmitted | 0 | 0 | 6 | 6 |
| CBM-attributed annotated witness lines transmitted | 0 | 0 | 0 | 0 |
| Requests, including proof | 19 | 19 | 18 | 19 |
| Proof requests | 6 | 6 | 6 | 6 |
| Prompt characters | 365,806 | 381,516 | 359,789 | 382,751 |
| Repeated source lines across requests | 1,805 | 1,967 | 1,805 | 1,948 |
| Summed review wall time, excluding prebuild | 41.75 s | 51.45 s | 52.14 s | 59.06 s |
| Peak OS-reported reviewer RSS | 110,436 KiB | 185,108 KiB | 146,276 KiB | 180,288 KiB |

The six CBM source observations were valid after authentication. None contained a frozen annotated witness line, and no new witness window appeared. Falcon produced two CBM caller leads where Graphify produced zero in this replay. The fixture-injected caller and its necessary consumer context stayed open. Metaflow's 40 P3 leads did not add its missing URL, callback or process source windows. Which selected candidate reaches a prompt is tracked with a canonical observation ID and compared against actual transmitted payloads.

### Claim-directed Click replay

| Measurement | P1 | P2 | P3 | P4 |
|---|---:|---:|---:|---:|
| A witness lines | 97/146 | 97/146 | 97/146 | 97/146 |
| A producer and consumer jointly in a proof request | 2/2 | 3/3 | 3/3 | 3/3 |
| A requested source replies delivered | 4/4 | 4/4 | 4/4 | 4/4 |
| A total prompt characters | 119,975 | 118,743 | 118,743 | 118,741 |
| B witness lines | 22/25 | 25/25 | 25/25 | 22/25 |
| B annotated proof lines | 7/25 | 10/25 | 10/25 | 7/25 |
| B BASE superclass disclosure in proof | 1 | 1 | 1 | 1 |
| B requested source replies delivered | 3/3 | 3/3 | 3/3 | 3/3 |
| B total prompt characters | 107,701 | 108,416 | 108,888 | 109,732 |
| B physical graph queries | 0 | 10 | 10 | 20 |

Click A's P3 had 80 returned lead rows versus two for P2, with identical witness coverage, request count and aggregate characters. Click B's P4 lost the three-line witness window that the individual provider profiles retained while spending more retrieval queries and prompt space. Source delivery for the BASE superclass remained intact. The missing source was the HEAD release note at `CHANGES.rst:54–56`. P4 never captured it. The investigation ledger records `contract_recovery=deferred` with reason `reserve_directed_lookup`. That guard kept a query available for a model-directed read once retrieval reached its reservation threshold. P2 and P3 captured and transmitted the release note. The doubled graph query count is a measured cost of the combined treatment under the existing budget. All reviews abstained from verified findings and advisories under their canned responses.

### Index and resource measurements

Cold bounds below include projection enumeration, explicit build, checks and artifact publication for two serial sides. Warm bounds are separate exact-side loads measured immediately afterward. All numeric ranges refer to the six measured repositories and use the existing file, source and output caps.

| Provider | Cold BASE + HEAD | Warm load per side | Persisted normalized pair |
|---|---:|---:|---:|
| Graphify | 3.32–10.69 s | 0.057–0.278 s | 2.48–6.90 MB |
| Codebase Memory CALLS | 5.35–10.89 s | 0.044–0.229 s | 0.96–2.90 MB |

The normalized Codebase Memory cache contains a narrower relationship set, which accounts for part of the size difference. Raw upstream databases and transient daemon memory are separate measurements. The separate historical native diagnostic measured 11.14–21.89 MB of raw SQLite per side. The small synthetic trial measured about 3.34 MB per side, peak process RSS near 41 MiB and a sampled sum of child RSS near 71 MiB. The profile review measurements record peak OS-reported reviewer and reaped child RSS in the scorer output. They do not establish peak live tree RSS for all historical builds. The incremental synthetic run used one stable root and observed two-file closure repair in 49 ms of worker work and 1.017 s end-to-end, compared with 1.120 s cold BASE. All 265 endpoint relationships matched cold HEAD. Three argument spellings differed while the decoded literal values matched. The experimental adapter independently builds both immutable sides and does not reuse native incremental state across them.

### Historical relationship diagnosis

A separate post-review run exported five native relationship families after the reviewer finished. It used the same projection boundaries on all twelve sides. It exported zero `DATA_FLOWS` relationships on every historical projection. Call references, inheritance and subprocess leads were present in the underlying graphs. Their presence did not contribute any of those relationship types to the experimental review prompts.

- **Click A.** The raw graph located `Option.add_to_parser` calling `parser.add_option` on both sides. It did not form an explicit constructor-assignment-to-parser or parser-to-validator value chain. The paired producer evidence came from the RI-10 source path.
- **Click B.** The raw graph located the option resolver's call to the superclass resolver on both sides. In the replay, the model-directed source request captured and delivered BASE superclass source in all arms. The graph alone could not establish pre-existing behavior.
- **Falcon.** In the labeled test witness the raw graph resolved `test_default` to `simulate_request`. It did not produce the subsequent `req.get_param*` receiver binding. Source independently establishes those method calls, but the fixture-created receiver remained a navigation gap.
- **Metaflow.** The raw graph recovered `S3.list_recursive._list` referencing `S3._url_and_range`, its call to `S3._url`, and the nested `try_s3_op` dynamic spawn. It also recovered references from the CLI listing operation to the prefix dispatch helpers. These are useful partial hypotheses. The dynamic spawn endpoint carried no identity linking it to the specific CLI destination, and the `CALL_REFERENCE` and `SPAWNS` rows were outside the qualified adapter. There was no end-to-end gain on the annotated windows.

### Independent review

Separate agents reviewed upstream extraction and dependencies, the isolation boundary and the adapter, and ran the synthetic comparisons. The adapter review identified incomplete index receipts, cross-provider readiness and budget attribution, and ambiguity handling. The implementation now validates the native CLI receipt and SQLite format, retains source omissions, tracks each member independently, skips degraded members and preserves named query outcomes. The first historical build failed because upstream writes virtual Git/config input rows into its file table. The fix recognizes only the release's four reserved metadata keys, then compares every actual indexed source digest to the projection. The failed attempt and diagnostic are preserved.

A native trace on an intentionally drifted synthetic copy returned the stale target without a freshness marker. `get_code_snippet` detected drift and withheld source. After rebuilding, the exact-key `search_graph`, `search_code`, snippet and trace returned the current anchor. The public `detect_changes` and `compare_graphs` implementations were inspected, and were outside the runtime tests.

### Learning checkpoint

1. **Why use CodeTurtle's reader after building an authenticated graph?** The artifact proves which bytes were available to the indexer. It cannot prove that a suggested path, receiver or reachable behavior is semantically correct. Source rereading and role selection establish the actual source observation.
2. **What does `data_flow` tell us?** On the fixture it grouped the same reachable endpoints as calls and exposed six argument expressions. It supplied zero Python producer-to-consumer edges. The upstream route flow relation and a local assignment's effect have different contracts.
3. **Why does P4 use more resources than P2 or P3?** Each logical lookup can spend two physical graph queries. Both stores have independent validation and lead budgets, while both compete for the same downstream retrieval and prompt capacity.

## Acceptance

Keep the present production architecture. The source and process review, opt-in adapter, regression suite, wheel checks and controlled historical replays are complete in the measured Linux configuration. Promotion is unsupported by the delivered evidence. Generalized upstream matches, raw historical graph relationships and the experimental adapter are separate evidence layers. The adapter qualifies the tested `CALLS` route only. Additional relationship families, broad runtime performance guarantees and native analytical effectiveness remain open. Production prompt and resource limits remain in force. All changes are local.
