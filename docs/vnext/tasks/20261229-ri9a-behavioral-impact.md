# RI-9A — Behavioral impact and investigation

Engineering record for 2026-12-29. Owner acceptance and live analytical effectiveness remain open.

## Identity and boundary

Started from clean `feat/retrieval-reconciliation` at `b23f0d082c67a2997f3e48a8cc211967ab2f608f`, protected by `safety/ri9a-b23f0d0`. Implementation on `feat/behavioral-impact-investigation` at `97238dcb822057503930d4f8708d79c438aebf98`, tree `56a0d3c27544c611d802d9d748493930b12af1e5`. The subsequent documentation commit is outside the reviewer projection. Original `ri9-reviewer-cee16bb` remains `cee16bbf08c9257555f3b082752c3929d97369df`. The prior RI checkpoint is `c143856917a865a76f40b1968e2f4bc2418ad65b`, R13D is `06bd199aea18729a6cd2a6bdeedeecc697e3a4ae` and the local origin/main tracking ref is `503e418d14592c6e0d35f846576a63cd97455ab6`. Original dirty worktree preserved. No push, hosted requests, target execution, publication, credential changes, blind pair or reserve inspection.

## Problem, implementation and limits

| Loss at RI-8 | RI-9A change and evidence | Remaining boundary |
|---|---|---|
| B1. `receiver_hint` found plausible receivers but did not link a fixture's attribute to a constructor input. | `receiver_navigation.attribute_origin` and `context_selection._role_candidates` trace a unique local or same-file fixture, explicit field or constructor assignment and imported class. Return source hash, revision, contributing lines and conditional method binding. VS-1 changes a zero-argument method to require a key. BASE binds, HEAD fails and an updated caller binds again. | Role stays ambiguous. Reassignment, alias mutation, multiple initializers and opaque injection cannot establish dispatch. |
| B2. `repository_flow._forward` stopped at two calls. An initializer with alternative literals could not seed navigation. | Follow a changed literal or conditional literal through definitions, uses, explicit imports and positional or keyword binding. Track local overwrites, visited operations and a shared 160-statement allowance per forward search, up to five argument edges. Trace a returned value through a direct caller. | One deepest path is selected. Termination at an unsupported join or exhausted frontier may produce only a generic unavailable result. No general alias, predicate satisfiability or dynamic import analysis. |
| B3. `SnapshotPythonIndex.references` skipped nested bodies and stored callbacks. | `callback_paths` recognizes unique stored references, collections, imported partial construction, one nested level, local append followed by literal index dispatch, and literal table lookups. For commands require an explicit command decorator key plus an imported subprocess launch of the matching script or module. VS-3 returns original source through `find_references`. | A reference or possible dispatch leaves execution open. Computed argv, dynamic command registries, indirect closures and external process behavior remain unsupported. |
| B4. Straight-line body filtering rejected guarded validators. Automatic recovery skipped non-default top-level operations. | `navigation.impact_map` records a flow seed for imported operations. `investigation.recover_claim_context` can request an authenticated continuation. `_validation_body` stops at a return or raise guard. `trace_origin` walks aliases back from the predicate. VS-2 follows the false arm of a conditional initializer syntactically to a downstream absence test. | No verified exception claim. The exact input and branch still require reconstruction. Neither the agent nor this navigation establishes the full parser chain. |
| B5. `find_contracts` required an explicit request. | `recover_changed_contract` scores added documentation lines against operation identifiers, arguments and change language. Re-read the best phrase on HEAD through the existing authenticated tool. List items exclude unrelated neighboring entries. VS-4 delivers the note beside the guarded consumer. | A lexical match is a lead. Existing docs and tests remain available through directed tools. The bounded scan considers the first 128 changed paths, 12 hunks per document and 6,000 added characters per hunk. No general intent classifier. |
| B6. Near-full proof bodies dropped retrieved documents. | `pack_request_context` preserves the existing size-based source selection, then uses compact JSON savings for documentation. It prefers the registered tool packet. If necessary it transmits the entire original observation under `document_leads` and records omitted navigation metadata separately. | Actual packet delivery requires the registered envelope. A source-only projection does not count as full tool delivery. The 22,000-character default stays in place. |
| B7. Default verification accepted a direct expression only. | `default_flow.forwarded_default` finds an absence guard. `default_consumer_contract.compare_default_consumer` re-parses both complete files on both revisions, checks direct binding, unique import, unchanged consumer, matching invocation, changed default and outcomes. `_guarded_returns` and `analyze_path` admit one identity check against None and two restricted return branches. VS-5 yields a nonblocking finding with six source citations under the unchanged exact compatibility declaration. | Reject extra imported names, unsupported expressions, missing source, competing bindings, changed authority and unmatched outcomes. No new blocking eligibility. |
| B8. Default reporting mixed refutations with unresolved items and lacked reconciled timing and spend. | `publication.render_review_report` groups cause and stage across paths, separates refuted hypotheses and shows elapsed review time. Show recorded cost only for a complete successful no-retry telemetry set. The default-consumer finding explains attribution and suggests restoring omitted-argument behavior. | JSON retains all obligations, omissions and source identities. Static partial output has no inference cost claim. |

### Investigation and safety

Repository knowledge remains scoped to a snapshot. Semantic working memory retains tool actions, active hypothesis, outstanding obligations and stop reasons. The ledger classifies trigger, attribution, consequence, authority, execution context and conditional assumptions. Existing materiality, required flags and validation stages remain authoritative. The narrower invocation does not establish an external caller. `blocked`, admission, authenticated evidence transport, independent replay and publication policy keep their separate gates. An automatic lookup reserves a query and a directed slot. An omitted result can be reused from the authenticated cache. Previously delivered duplicates stay suppressed. Existing bounded source windows, per-review work accounting, cancellation and deadlines apply. There is no automatic proof from a summary, a graph edge or a matching test.

### Research and design decisions

The [R13B source ledger](20261228-r13b-reference-research.md), [RI decision record](20261229-ri-program-first-slice.md) and [RI-8 research](20261229-ri8-retrieval-reconciliation.md) carry the original source permalinks and license details. Reused Jedi dee5b68 and Pyright c952004 (MIT) for reference versus inference separation, Tree-sitter e0754b4 (MIT) for source roles, LibCST 1.8.6 (MIT) for qualified-name metadata and SCIP 0.6.1 (Apache-2.0) for positional identity. The [Python AST](https://docs.python.org/3.12/library/ast.html) supplies positional anchors and [symtable](https://docs.python.org/3.12/library/symtable.html) supplies lexical scope information. Neither establishes the runtime object. [Local and global data flow](https://codeql.github.com/docs/codeql-language-guides/analyzing-data-flow-in-python/) motivated retaining local definition-use chains and crossing only explicit call bindings. A fresh write kills the previous binding. Ambiguous joins require further source.

Alibaba 2489bc07 and Aider 5dc9490 (Apache-2.0) informed bounded retrieval and rendering. OpenHands SDK de083aa and SWE-agent 3ea751c (MIT) separate stored history from the displayed window. Greptile and CodeRabbit's public context descriptions in the RI-8 record inform product expectations only. Installed graphifyy 0.9.50 extract.py SHA-256 `f631577b92acc83f15eb91f06ca6c09e1f2f6409cd9214e162655bd0e7eb57b6` matches Graphify 43d54ac (Apache-2.0). Its class-qualified member pass deliberately skips generic instance dispatch. Retain snapshot graph validation and the local AST supplement. No new service, target plugin, analyzer subprocess or dependency was needed.

## Capability matrix

D means demonstrated within the stated syntax, P means partial, U means deliberately unresolved. Numbers correspond to the assignment. The cases reuse existing tests where they exercise the same behavior.

| Cases | Result | Reproduction |
|---|---|---|
| 1–4 constructor, parameter, fixture, attribute | D as navigation | test_ri_receiver_dispatch, test_r13b_retrieval |
| 5–6 ambiguous or replaced receiver | U for dispatch | mutation, competing writes and alias timing controls |
| 7–8 inheritance and overrides | P, single inheritance and super only | test_r13b_retrieval, test_r11_navigation |
| 9 factory, 10 dynamic | D for a direct local return, U for dynamic | test_r13b_retrieval, test_context_questions |
| 11–16 arguments, defaults, result, configuration, field | D for positional, keyword, default, result and field. P for configuration | test_ri_repository_flow, test_ri_default_flow |
| 17–20 conditional assignment, absence, exception, unchanged | D for navigation and guarded returns. U for runtime exception proof | test_validation_slice, test_ri_default_flow |
| 21–26 named, stored, nested, partial, registered and dictionary callbacks | D as references, P for dispatch | test_ri_callback_paths, test_ri_python_index |
| 27–30 command, ambiguous dispatch, subprocess and shadowing | D for anchored navigation, U for ambiguous or runtime reach | test_ri_callback_paths |
| 31–34 documentation, tests, intent, contradiction | D for source retrieval, P for semantic applicability and contradictions | test_engine_retrieval, test_evidence_transport, test_ri_default_flow |
| 35–40 absent authority, unrelated text, changelog, declaration, intentional break, external caller | U for absent, unrelated and external authority. D for note delivery and exact declaration. P for broader intent | test_validation_slice, test_ri_default_flow, test_repository_exploration |
| 41–45 providers, degradation, duplicate prevention and dependent actions | D | test_snapshot_graphify, test_engine_retrieval, test_r10_tools, test_repository_exploration |
| 46–48 cap, interruption, cancellation and reuse | D within shared review limits | test_proof_context, test_r13a_budget, test_retrieval_active_time |
| 49–50 independently verified positive and matched negative | D for direct and guarded defaults | test_ri_default_flow |

## Independent review, failures and corrections

* The new conditional initializer originally returned no observation at depth one. The initial guarded default control failed both canonical cases. A verifier control then exposed a second imported name that could fail before invocation. Restrict the origin to one direct import. A 116-test verifier selection passed after the correction.
* Independent reviewers found stale field writes after alias capture, mutation through a constructor alias, comprehension shadowing, lost guards after docstrings, automatic lookup starvation and duplicate references. Added controls and reserved directed capacity. A six-operation partial application fixture initially retained three operations. It now retains six within the same result cap. The affected 34-test selection passed. No policy exception was introduced.
* Three historical report views lacked usage provenance. The first full-suite attempt stopped after a failed shard. The 80-test report and default-flow rerun passed after adding absent-provenance handling. A benchmark mount raced creation of an empty scratch directory. Pre-create that mount point before starting the restricted commands.
* The first historical candidate captured release notes but omitted their envelopes. Compact JSON used during initial selection admitted a larger competing navigation item. Click A fell to 64 lines in both profiles, B reached 25 lexical and 22 combined. Preserve the original selection cost until documentation admission. This restored the lost consumer. An intermediate projection carried exact text and revision but failed full observation equality on two Falcon admission arms. Preserve the canonical object in full and remove repeated surrounding metadata instead. No scorer or expected label was changed.
* No evaluator-only labels enter generation, ranking, tools or review. The exposed Click scorer verifies observed IDs and exact text. The Falcon/Metaflow scorer also compares full canonical observations, source digests and line ranges. Frozen RI-8 seal checks covered 253 Click and 318 other exposed files. All attempts and failed runs remain in separate private directories.

## Resource tests

The private depth experiment crossed four caps with chains of lengths 1, 2, 3, 5 and 6 plus a two-module cycle. The 24 restricted checks passed. Caps 1, 2, 3 and 5 recovered respectively 1, 2, 3 and 4 of the five terminal validators. Every cap abstained on the cycle and the six-hop chain. The successful five-edge case consumed seven statement visits. There was one possible downstream path per synthetic chain, so this experiment cannot estimate precision under fan-out. No additional proof requests are implied by traversal depth.

Three repeated runs with a 16-entry cache on the pinned reviewer, milliseconds except for process high water RSS. The harness also ran uncached controls. Incremental work includes package export changes, additions and rename. Local concurrent load can affect these observations.

| Callers | Cold median | Warm median | Incremental median | Median query | Peak KiB |
|---:|---:|---:|---:|---:|---:|
| 8 | 63.852 | 0.497 | 0.982 | 1.443 | 44,128 |
| 64 | 64.894 | 6.459 | 7.190 | 1.171 | 44,248 |
| 256 | 82.942 | 21.937 | 32.510 | 3.276 | 44,828 |

## Developer preview

Use the pinned local wheel in a fresh Python 3.12 environment with the locked dependencies, Git and the restricted Linux extraction profile. From the pinned checkout the development equivalent is as follows.

```sh
uv sync --frozen
uv run --frozen codeturtle preview doctor
uv run --frozen codeturtle preview local --repo "$REPO" --base "$BASE_SHA" --head "$HEAD_SHA" --output "$OUT/review.json"
uv run --frozen codeturtle report "$OUT/review.json" --output "$OUT/review.md"
```

The installed example changed a function signature in a temporary Git repository. Its Markdown showed NEEDS_REVIEW, partial inspection 0/1, duration 0.17 s, degraded required context and missing assessment. There were zero provider calls. CLI exit 2 is intentional for this incomplete result. For a verified omitted-default transition the report presents trigger, contract, outcomes, supporting ranges, attribution and a specific correction to restore the prior default and test the downstream result. No recommendation to auto-approve follows from an empty report.

## Local history

* cf1c88f Trace fixture and constructor attribute origins with conditional call binding
* ee81a3f Verify omitted defaults reaching a downstream absence guard
* a05a4fd Trace conditional initialization to guarded validation across bounded import paths
* a1d6eac Follow stored callbacks, nested imported calls and literal dispatch references
* 7178b25 Reject attribute origins written after alias capture
* f5f794f Acquire changed contract text and downstream validation within claim budgets
* 774090f Reject shadowed paths and reserve directed recovery after automatic lookups
* c965edc Group unresolved concerns and display scoped corrections and reconciled review metrics
* 8467d2f Allow historical report views without usage provenance
* b9da216 Retain authenticated document excerpts when proof navigation metadata exceeds capacity
* 96d6599 Distinguish partial application and local registration from executed callbacks
* 34881a1 Bound numeric display for untrusted report telemetry
* a5127e7 Preserve source ranking before spending compact JSON savings on scoped documentation
* 793e10f Count each callback argument once against the reference limit
* 97238dc Preserve complete observation identity on compact document delivery

The final architecture and qualification commit follows the frozen implementation.

## Exact qualification protocol

Private validation root V is the RI worktree's ignored .validation/ri-program directory. Each new run uses a clean detached reviewer, new receipt folder and independent broker projection. These commands describe completed runs. Use fresh labels to reproduce without replacing any receipt.

```sh
SHA=97238dcb822057503930d4f8708d79c438aebf98
git worktree add --detach "$V/ri9a-pinned-exact" "$SHA"
mkdir "$V/ri9a-pinned-exact/tmp"
python3 -B "$V/ri9a-serial-broker.py" ri9a-pinned "$SHA"
python3 "$V/ri9a-depth-validation.py" "$V/ri9a-pinned-exact" -qs /diagnostic/test_depth.py
git worktree add --detach "$V/ri9a-quiet-exact" "$SHA"
mkdir "$V/ri9a-quiet-exact/tmp"
python3 -B "$V/ri9a-serial-broker.py" ri9a-quiet "$SHA" broker clicks
python3 -B "$V/ri9a-summary.py" ri8-final ri9a-pinned ri9a-quiet
```

The sharder ran all 148 eligible test modules in 12 groups through `CT_MEASURE_EXTRACTION=1 python3 validate.py ri9a-pinned-exact -q -ra --junitxml=/out/GROUP.xml FILES`. Exact file lists and argv live in the private manifest and command receipts. Bubblewrap isolated source, runtime and temporary outputs, cleared the environment, unshared networking and applied CPU, address-space, file and wall limits. All groups exited 0 with **1,942 passes, 0 failures and 21 skips**. Skips comprise seven historical disposition fixtures, five opt-in live Docker checks, three dedicated 03A/B/C mounts and six 00C replay fixtures. The separate baseline gate passed. The depth matrix passed all 24 checks on the frozen code.

Wheel `codeturtle_review-0.5.0a1-py3-none-any.whl` SHA-256 `5d90ef757cca06c7688b0b7c6cfe4b8b3a0092069df2b867f33ad09a323d9c35`, lock `b4f40302888f1c816b3dca2327ebccf11f64384f9f3703e6bd9dff36ed48ba49`. Installed imports came from site-packages without a checkout mount. Help, preview help, doctor, review help and report help exited 0. Static local preview and Markdown export each exited 2. Both were expected. The aggregate wheel qualification passed.

## RI-9B proposal for separate authorization

The pinned reviewer uses semantic-contract-v17-behavioral-impact, ChangeAssessments and SpanProof with per-request strict schemas. The synthetic AF_UNIX broker SHA-256 is `b73dfb18b3b0c929bd2710e49838cad9549a72e615cfca006b13ff9bd1541c03`, controller `1eddf68ecc039439341345cae4754abe533f753d9a8f4c473071ed8744c42fe6`. Its 24 unit checks passed. The quieter paired rehearsal loaded both graph revisions, matched all eight request hashes with no rejection, no oracle mount and zero spend. Discovery and proof response schema SHA-256 prefixes in wire order, using sorted Python JSON, are A b9354e8849, 9c2c360519, 2f1d05521f and B 5f049e2154 twice, 560adfd150, aaabadadd6, 2f9213dd5f. The rehearsal tests transport, isolation and admission. Hosted transport and native usefulness are unqualified.

| Exposed case and exact BASE → HEAD | Requests | Estimated input / reserved output | Ordinary / 30-minute write / 12-hour write USD |
|---|---:|---:|---:|
| A #2829 `88328fc8743d43566081d9f17acad5f5552f5a87` → `b5464b7e065bdfd952b1532880941f1be07e4e2b` | 3 | 27,168 / 3,600 | 0.090336 / 0.103920 / 0.171840 |
| B #2788 `380008389b32ca2b7de7c73f670a9eee1562004e` → `1787497713fa389435ed732c9b26274c3cdc458d` | 5 | 41,427 / 5,800 | 0.140854 / 0.1615675 / 0.265135 |
| Combined | 8 | 68,595 / 9,400 | 0.231190 / 0.2654875 / 0.436975 |

Pinned tariff estimates use one token per three serialized UTF-8 bytes rounded up per request and full output limits. These are conditional estimates, not actual token counts or current price quotes. The degraded A broker run required four requests and estimated 0.109682 ordinary. The original frozen RI-9 rehearsal estimated 0.230968 ordinary for the pair. A separate raw patch control with the same model, no tools, one 1,400-token response per case and untrusted diff instructions passed the offline broker request validator. Its two canonical bodies measure 2,084 and 3,123 bytes and estimate 0.015390 and 0.016082 ordinary. Keep raw claims separate from independently verified findings.

Proposed first authorization only covers the new combined A then B. Require fresh owner approval of a USD 0.70 aggregate maximum with hard case caps 0.30 and 0.40, current rate, available balance and model entitlement checks, gpt-6.2-sol low reasoning, storage and truncation disabled, 12 requests per case, 1,400 output tokens per request, 22k input characters, 300 seconds per review and 310 seconds per controller. Reserve before sending, no automatic retry. Stop on unknown usage, failed reconciliation, missing graph treatment, identity mismatch, denied admission, isolation failure or deadline. No approval or live run is inferred. Keep original reviewer and raw diff as separately authorized comparison arms. C and D stay sealed.

An independent evaluator matches hypotheses one-to-one by root cause, triggering input, revision attribution, applicable intent and consequence. Count correct, incorrect, duplicate and missed allegations including empty, partial and failed reviews. Track chosen tools, dependent actions, acquired and serialized evidence, essential obligations, proof attempts, candidates, verification, findings, advisories, false positives, actionability, elapsed time and reconciled input/output tokens and cost. A useful result needs a specific supported correction for the exposed regression and no unsupported allegation on the scoped control. Two exposed examples cannot establish general precision or recall.

## Historical results and acceptance

The final reviewer is frozen separately at `ri9b-reviewer-97238dc`. Both pinned and quieter harness commands above exited 0. These are offline observations. Source coverage does not score the reasoning quality of a native model.

| Click arm | RI-8 → RI-9A lines | Full windows | Queries | Captured / delivered now | Proof characters | Seconds / KiB now |
|---|---:|---:|---:|---:|---:|---:|
| A lexical + native | 68 → 71 / 146 | 3 → 4 / 9 | 4 → 5 | 7 / 7 | 21,933 → 21,927 | 3.54 / 66,384 |
| A combined | 68 → 71 / 146 | 3 → 4 / 9 | 4 → 5 | 6 / 6 | 21,898 → 21,865 | 8.77 / 91,704 |
| B lexical + native | 22 → 25 / 25 | 3 → 4 / 4 | 13 → 14 | 148 / 11 | 21,842 → 21,915 | 6.80 / 70,876 |
| B combined | 22 → 25 / 25 | 3 → 4 / 4 | 18 → 20 | 148 / 11 | 21,803 → 21,874 | 8.52 / 98,184 |

The table reports all four quieter replay arms. In the concurrent qualification, A combined degraded and fell back to 7/7 observations, 21,927 proof characters, 9.10 s and 70,868 KiB. The wire totals still matched. B combined loaded both graphs. RI-8 combined A/B timings were 12.34/12.30 s. Scheduling differs and no causal speedup follows. Both final profiles include native intelligence. Loaded Graphify contributed two and four retained graph-attributed observations, zero unique annotated lines and zero total query savings on A. B used six more combined queries than lexical. Unique native contribution cannot be isolated with native indexing shared by both arms. The generalized native-only controls establish functionality without the graph.

Every arm transmitted a proof. The extra witness in each case was a three-line HEAD release note in CHANGES.rst, lines 94–96 and 54–56 respectively. A retained two clipped and two ambiguous questions. B retained four fulfilled questions per arm, with five clipped, two ambiguous and one unresolved lexical, or four clipped, two ambiguous and two unresolved combined. There were seven unresolved and two available but uninspected obligations on A, fifteen and four respectively on B. One scripted hypothesis in A and two in B produced zero candidates, verification records, findings or advisories. This is a deliberate scripted abstention. Proof transmission does not demonstrate analytical success.

| Other exposed runs, lexical / default | Before and after | Complete windows | Queries each | Captured and delivered each | Seconds | Peak KiB |
|---|---:|---:|---:|---:|---:|---:|
| Falcon unassessed | 25/40 | 4/5 | 4 | 4 | 24.29 / 27.56 | 75,668 / 81,444 |
| Falcon admission | 25/40 | 4/5 | 5 | 5 | 20.43 / 24.72 | 76,008 / 81,232 |
| Metaflow unassessed | 66/165 | 3/5 | 14 | 8 | 8.30 / 9.95 | 66,432 / 75,548 |
| Metaflow admission | 48/165 | 2/5 | 15 | 7 | 4.71 / 7.91 | 66,628 / 74,732 |

All eight final cells had zero invalid observations. All default graphs degraded, so they measure fallback. Falcon's missing 15-line caller remained outside capture. Same-file unambiguous attribute construction does not cover arbitrary fixture ownership. Metaflow's 45- and 54-line caller and URL windows remained outside capture and admission also lacked the 18-line window. Nested registration and literal launch anchors do not suffice for an arbitrary process boundary. A live investigator can request explicit references, imports and line windows, but cannot infer registration, receiver dispatch or launch from an absent edge. Click A's additional lines reflect intent recovery only. Parser and required-validation operations still require better downstream seeding and selection. No historical witness total regressed on the frozen implementation. Added queries, unresolved roles and extraction degradation remain real costs.

### Learning checkpoint and handoff

* Why preserve a plausible caller? An attribute path can identify where to inspect an incompatible signature while leaving actual runtime dispatch open.
* Why did compact serialization initially hurt coverage? It changed which competing result fit first. Reserving the previous selection before using savings preserved the consumer and admitted documentation.
* What closes a verified claim? Independently reconstructed paired source, correct binding and a scoped unchanged requirement. A reviewer-selected span alone cannot establish a regression.

The engineering gates for the bounded slices passed. Broader dynamic relationships, applicability of informal or contradictory requirements, complete parser recovery and analytical effectiveness remain partial. Controlled local report-only use is appropriate. Public rollout and unattended decisions remain unqualified. No phase beyond offline RI-9B preparation was started.
