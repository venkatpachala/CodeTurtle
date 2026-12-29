# RI-0 through RI-7 engineering program, first slice

**Status: PARTIAL.** R13D base `06bd199aea18729a6cd2a6bdeedeecc697e3a4ae`, tree `2cfd3ae779aa1e1ab68a4fece19703d1152d357b`, preserved at `refs/tags/ri-r13d-baseline`. Code commit `3c18e4d2ca65bc9e07fe691ba705f78e6e23d9d6` on `feat/repository-intelligence-engine`. The branch starts from the R13D feature worktree. The original checkout was at `a477be3dfa86dcc33b25e2dc10931801da168de5` and the local published-main tracking ref at `503e418d14592c6e0d35f846576a63cd97455ab6`. Those worktrees and refs were left intact.

## Problem and source trace

| Bottleneck | First observable loss and current boundary |
|---|---|
| Unchanged callers, aliases, fixture/attribute receivers | The pinned `SnapshotImpactIndex` has bounded lexical and AST-site selection. `context_selection._role_candidates` and `receiver_navigation.receiver_hint` add direct, local-factory, narrow fixture, annotation and attribute clues. They cannot establish runtime receiver identity. Falcon's witness file was available and indexed, but the historical receiver/caller was lost at binding and source selection. |
| Constructors, overrides, re-exports, decorators | `navigation.destination`, `resolve_import`, and `inherited_call` support explicit imports, a single re-export hop for explicit import lookup, and transparent single inheritance. `snapshot_graph._directional_edge_issue` rejects invalid or conflicting endpoints. Package rebinding, decorator dispatch and wider class hierarchies remain uncertain. |
| Defaults, arguments, attributes, return values and validation | `python_symbols.signature_delta` sees a changed default. R13D `recover_claim_context` skips top-level functions and `value_navigation.changed_value_seeds` starts with assignments or changed guards in one file. `consumer_leads` can follow same-class attribute reads. Eligibility, guarded path feasibility, changed return propagation, arbitrary rebindings and exception behavior require further investigation or verification. |
| Callbacks and cross-process dispatch | `context_selection._select_role_candidates` models a narrow partial callback. `navigation.dispatch_hints` surfaces literal call and launch hints. Metaflow's public callers and URL-building context were lost in source selection before transport. Stored/nested callback state and subprocess runtime reach remain unresolved. |
| Early lexical hits, missing seeds and clipped source | Lexical index caps, AST candidate ranking, role checks and adapter rejection constrain selection. In Click A, some parser evidence lacked seeds. A later recovered downstream operation was subject to `pack_request_context` capacity. Click B lacks environment and intent evidence, with no reliable per-stage record for its first loss. |
| Repeated navigation, proof budget and expectation authority | `source_tools.explore` shares charged tool episodes and keeps captured and delivered states distinct. `pack_request_context` prioritizes mandatory directional source; one Click A combined request uses 21,998 of 22,000 characters. Authority, counterevidence and typed verification remain separate. A missing receipt or expired budget cannot register successful completion. |

## Architecture decision

Extend the source-only AST resolver inside the canonical snapshot review. Graphify remains enabled beside lexical and AST retrieval. The legacy mutable repository compiler behind the repository registration CLI stays outside the review's source authority.

| Option | Decision and trade-off |
|---|---|
| Graphify adapter only | Keep the pinned `graphifyy 0.9.50` adapter and endpoint validation. It supplies useful leads, but an edge alone cannot bind a default to a formal parameter. The two measured Click comparisons have zero exclusive annotated gain. [Pinned extractor](https://github.com/Graphify-Labs/graphify/blob/43d54acbfa9e731f7a592bb582c1f4b9d48ed73e/graphify/extract.py#L2924-L3065) |
| Native Python AST with existing providers | Chosen for the first slice. The standard library supplies source ranges and syntax without analyzer setup or target execution. Python symbol tables can classify lexical scope, while cross-file definitions and reaching definitions still need independent analysis. [Python AST](https://docs.python.org/3.12/library/ast.html), [Python symbol tables](https://docs.python.org/3.12/library/symtable.html) |
| Jedi or Pyright | Potential later providers for name and reference breadth. Jedi's compiled subprocess and Pyright's Node runtime and environment discovery enlarge the qualification surface. Neither was run, so precision, recall, latency and memory relative to the current treatment are unknown. [Jedi implementation](https://github.com/davidhalter/jedi/blob/dee5b68dcd0d76db3c57f293a2b2267b2760f913/jedi/inference/compiled/subprocess/__init__.py), [Pyright import resolver](https://github.com/microsoft/pyright/blob/c952004ff3de3caeebb5d9a46666633f94545551/packages/pyright-internal/src/analyzer/importResolver.ts) |
| Native index with optional semantic providers | Preserve this as an extension boundary. LibCST supplies formatting-preserving syntax and scope metadata, with additional dependencies and no demonstrated benefit for this slice. Tree-sitter or Stack Graphs could support incremental parsing or file-local name resolution. The stack-graph stitch model supports separating syntax reuse from revision-specific import resolution. [LibCST 1.8.6](https://github.com/Instagram/LibCST/blob/v1.8.6/libcst/metadata/scope_provider.py), [Stack Graphs paper](https://arxiv.org/abs/2211.01224v3), [Pinned Python rules](https://github.com/github/stack-graphs/blob/fcb7705d5b38ae13b3665a9b2c882e5a97243d44/languages/tree-sitter-stack-graphs-python/src/stack-graphs.tsg) |
| External index | SCIP Apache-2.0 is an interchange contract for source positions and references. SCIP Python is an MIT Pyright fork, with Node/Python and default environment probing. Integrating these is deferred pending observed gains and source-only isolation. [SCIP 0.6.1](https://github.com/scip-code/scip/blob/v0.6.1/scip.proto), [SCIP Python](https://github.com/sourcegraph/scip-python/blob/74d73bd7aa428b4cc1774e3d6b2cc3159aa32573/README.md) |

Cross-procedure analysis needs callsite-specific argument and return edges to avoid mixing incompatible contexts. The implemented slice uses the existing Python argument binder and stops after one import and one forwarding call. [Horwitz, Reps and Binkley](https://www.cs.odu.edu/~cmo/classes/old/cs771sp05/readings/HorwitzRepsBinkley90.pdf)

Alibaba Open Code Review `2489bc07f5bf5055f0497f09187f6d306f07f94b` (Apache-2.0) uses changed-file symbol postings and capped affinity, with per-side Git search and bounded observation replay by ID and cursor. Search ordering can still starve late matches. Its task runners use scoped groups and cancellation, while asynchronous comment processing uses a detached context. CodeTurtle can reuse the design principle of reviewing bounded source windows without importing comment relocation or accepting summary-only evidence. [Grouping](https://github.com/alibaba/open-code-review/blob/2489bc07f5bf5055f0497f09187f6d306f07f94b/internal/agent/grouping_evidence.go#L146-L266), [Search](https://github.com/alibaba/open-code-review/blob/2489bc07f5bf5055f0497f09187f6d306f07f94b/internal/behaviortask/search.go#L52-L183), [Observation replay](https://github.com/alibaba/open-code-review/blob/2489bc07f5bf5055f0497f09187f6d306f07f94b/internal/behaviortask/context.go#L8-L56), [Worker pool](https://github.com/alibaba/open-code-review/blob/2489bc07f5bf5055f0497f09187f6d306f07f94b/internal/reviewtask/pool.go)

OpenHands SDK `de083aa` and SWE-agent `3ea751c` provide useful precedents for history projection and cursor windows. The projections can also hide source still needed for a directional claim. Greptile and CodeRabbit describe repository-graph and investigation context publicly. Their private implementations and comparative accuracy were unassessed. [OpenHands](https://github.com/OpenHands/software-agent-sdk/blob/de083aaac0ffa744f25bca5ff09adcd10b892a57/openhands-sdk/openhands/sdk/event/condenser.py), [SWE-agent](https://github.com/SWE-agent/SWE-agent/blob/3ea751c087f32b16e039a2233dd6eefecef325d5/sweagent/agent/history_processors.py), [Greptile](https://www.greptile.com/docs/introduction), [CodeRabbit](https://www.coderabbit.ai/blog/explainable-reviews-coderabbit-review-context-engine)

## Implementation

- `core/review/default_flow.py` compares literal defaults on authenticated opposite sides and follows a direct forwarded name into a unique imported top-level callee. It checks the parameter binding and finds a read in a single return expression. The lead requires an omitted originating argument and leaves runtime dispatch unresolved.
- `core/intelligence/call_binding.py` shares the declaration checks and argument arranger with the existing binding analyzer.
- `core/review/navigation.py` and `core/review/source_tools.py` capture an authenticated, bounded consumer operation and preserve explicit lookup failures. `core/review/investigation.py` admits automatic top-level recovery when the existing directional impact record identifies a changed default.
- `core/repository_knowledge/snapshot_graph.py` owns a review-local, 16-entry LRU of ASTs for source of at most 64,000 bytes. Source identity and SHA checks precede cache reuse. Each lookup recomputes module resolution and argument binding against its selected side. File bytes alone never cache a resolved edge.
- `tests/test_ri_default_flow.py` covers both directional lookups, independent caller retrieval, dirty checkout exclusion, limited syntax reuse, source mutation, unsupported consumers and the canonical proof packet. Missing or ambiguous bindings preserve an unavailable result.

The controlled change `app.timeout(value=2)` → `app.timeout(value=None)` leaves `client.read()` and `arithmetic.apply(operand)` unchanged. The lexical caller tool locates `client.read`. The value lookup follows `return scale(value)` to `apply` and its parameter read. The exact HEAD consumer reaches the canonical proof request in both the positive and intentional-control fixtures. Independent cross-file verification is unavailable. Both scripted responses explicitly abstain, yielding zero candidates and verifications. The report captures the unresolved disposition and has no path attribution for this item. The separate R13D same-file constructor rule still reaches independent verification with four pinned citations.

## Tests and evaluation

The restricted runner invokes `/venv/bin/python -m pytest -p no:cacheprovider` on a read-only projection using the frozen CPython 3.12.16 environment and pinned Graphify 0.9.50. Execution uses Bubblewrap `--unshare-all --clearenv`, no network, a 3 GiB address-space cap, 240 CPU seconds, 256 descriptors, a fresh writable receipt directory and no credential mounts. The baseline reproduction `tests/test_ri_default_flow.py -q -k 'authenticated_parameter or canonical_proof'` exited 1 with four expected failures. The accepted focused rerun of `tests/test_ri_default_flow.py tests/test_r13b_retrieval.py tests/test_consumer_investigation.py tests/test_repository_exploration.py tests/test_r13b_value_navigation.py tests/test_r13a_budget.py -q` exited 0 with 92 passes. The exact candidate source passed all 12 isolated test groups, 1,843 passes, zero failures or errors, and 21 skips. The 1,864 collected outcomes match the historical 1,852 plus the 12 added cases. The first baseline archive run lacked Git metadata and reached 1,827 passes, 21 skips, two failures and two setup errors. After the interrupted full reruns, those four tests passed from the exact R13D worktree with its Git metadata. The exact historical baseline record has 1,831 passes and 21 skips. The test group members, command arrays, exit codes and JUnit results are preserved in the local qualification receipts.

The installed wheel contained the new module and passed all seven restricted CLI checks. Wheel SHA-256 `9842c6377c0faa986a98a55a34a761cebc6ffd5007dbb770dfb0f5259f59b5c7`. The static preview and report both exited 2 with an expected incomplete-review report and zero model calls.

| Exposed cell | R13D → first slice witness lines / complete windows | Candidate proof characters / provider bytes |
|---|---|---|
| Click A lexical | 68/146 → 68/146, 3/9 → 3/9 | 21,828 / 25,626 |
| Click A combined | 68/146 → 68/146, 3/9 → 3/9 | 21,998 / 25,818 |
| Click B lexical | 11/25 → 11/25, 2/4 → 2/4 | 21,942 / 26,227 |
| Click B combined | 11/25 → 11/25, 2/4 → 2/4 | 21,903 / 26,403 |

The original offline harness completed all four candidate cells. Both lexical body sequences were byte-identical to the R13D capture. The only changed JSON fields in the combined bodies were Graphify artifact IDs. Both combined arms loaded both revisions. They retained one and four graph-attributed observations, respectively, with zero unique annotated witness lines. Candidate local query counts were 4/4 (A lexical/combined) and 12/17 (B). The combined cells took 6.96/7.09 seconds and peaked at 94,180/96,484 KiB, versus 2.85/5.03 seconds and 65,972/70,784 KiB for lexical in the same four-arm session. These single-session measurements include extraction and parallel qualification load. The exposed Falcon and Metaflow candidate replays use the preserved `r13a/run.py` harness and independent `score_v2.py` scorer with frozen source manifests. Eight paired cells completed on each exact source, with zero invalid candidate observation records. All eight candidate provider-body sequences were byte-identical to R13D. Witness delivery, captures, caller evidence, query counts and graph states matched in every cell.

| Exposed candidate cell, lexical and default | Delivered witness lines | Complete windows | Local queries | Provider bodies |
|---|---:|---:|---:|---:|
| Falcon unassessed | 25/40 | 4/5 | 4 | 4 |
| Falcon admission | 25/40 | 4/5 | 4 | 5 |
| Metaflow unassessed | 66/165 | 3/5 | 14 | 3 |
| Metaflow admission | 48/165 | 2/5 | 15 | 3 |

Both directional changed operations reached the wire in all eight cells. The missing Falcon receiver and Metaflow caller evidence remain open. Both sides of the default-profile graphs degraded in those replays, so this is a fallback measurement. The graph-enabled Click cells above provide the marginal Graphify measurement for this checkpoint.

### Parse reuse microbenchmark

Seven sweeps per arm from an in-memory source provider with authenticated hashes. Times cover the same source identity checks and parsing, excluding repository I/O, binding and ranking. Separate processes provided the peak RSS. Repetition uses fixed sequential order.

| Files | Mode | Cold ms | Median repeated ms | Peak RSS KiB |
|---|---|---:|---:|---:|
| 8 (198,312 bytes) | Uncached | 27.420 | 25.775 | 42,948 |
| 8 | Cache | 36.574 | 0.101 | 55,772 |
| 32 (793,270 bytes) | Uncached | 106.300 | 104.416 | 43,084 |
| 32 | Cache | 164.691 | 149.961 | 72,964 |

The cache helps a fitting hot set and loses on a sequential sweep larger than its capacity. This is evidence for limiting the cache to the new targeted source lane. Persistent indexing, semantic dependency invalidation, steady-state full-review latency, concurrent cache contention and repository-scale recall remain unqualified.

## Independent review

Independent source review reproduced an alias write that could send the investigator to the pre-mutation module member and found that the inherited import helper admitted out-of-package relative imports. The final focused suite covers both corrections. A separate integration review confirmed enforced shared query admission and that an unsupported top-level default can consume up to two contextual lookups. It also reproduced the partial-report attribution gap. The existing report test now checks the actual unresolved disposition. The safety reference, exposed raw comparisons, original inventory and held-out separation were preserved. CodeTurtle did not execute external target repositories or send paid model requests.

## Learning checkpoint

1. **Why can a parsed tree be shared across BASE and HEAD?** Parsing depends on the authenticated bytes and fixed interpreter within the review. Module binding depends on the current path, inventory and operation, so semantic relationships are rebuilt for each side.
2. **What does a recovered default-to-parameter edge establish?** A syntactically bound continuation on one side under an omitted-argument assumption. The unchanged caller, contract and actual behavior need separate evidence.
3. **What metric detects useful Graphify contribution?** A marginal gain in authenticated, delivered evidence or resolved requirements under comparable budgets. Raw nodes or matching tokens cannot establish that gain.

## Acceptance and next experiment

RI-0 baseline authentication and offline Click, Falcon and Metaflow comparisons, narrow RI-2 through RI-5 source recovery and delivery, and RI-6 parse reuse have evidence. The unified RI-1 index, general receiver/reference resolution, complete cross-file and callback traces, semantic incremental indexing, historical receiver and authority gaps, and RI-7 qualification remain open. The next offline engineering boundary is a separately verified default-to-consumer regression and intent control with a reportable result. The next real-world experiment is one frozen development regression and matched intentional control with evaluator-only expected evidence, source delivery and independent verification endpoints, and no posting. Native efficacy and exact cost require separate authorization. This checkpoint has no publication or release disposition.
