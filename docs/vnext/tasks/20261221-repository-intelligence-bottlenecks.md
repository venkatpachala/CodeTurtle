# RI-DIAG-20261221 — source navigation and missing-context diagnosis

**Inspection complete; further production implementation NOT STARTED.** Owner accepts the prior deterministic Graphify artifact, retrieval and packing repairs. Failed preferred-profile qualification is preserved. Graphify remains optional; no improved native defect detection is demonstrated.

Base HEAD `86c4e3ffcfe0936dea014bfe622504a8acfd12d4`, branch `vnext/01d-input-identity`; Codex, 2026-12-21. Accepted production/test hashes, inspected upstream files and lockfile are pinned in `.validation/repository-intelligence-bottlenecks-20261221/source-manifest.json`. Production and test files are unchanged. Scope is inspection, existing-API capability probes and a proposal, not a new review benchmark or resolver implementation.

## Result

The remaining bottleneck is **source-reference navigation and budget allocation**. Existing AST/import/capture primitives expose constructor assignments and callback references independently of Graphify, but current role selection does not join those facts into receiver relationships. Valid missing-context assessments without hypotheses trigger no exploration.

Existing-API source views expose **3/5 complete physical frozen windows**: both changed operation windows and HEAD command dispatch. This is **not serialized request recovery**. Historical SDK requests remain **0/5 complete, 2/5 partial**, with zero delivered authenticated required-observation objects. Public caller and URL/root-contract windows remain absent from the capability views. The proposed resolver is unimplemented and its prospective gains are unmeasured.

## Complete measured comparison and exact windows

Exact BASE: `a7e34cbc95bb6055e9f10d97c1d646bca37ac5fa`. Exact HEAD: `dab31a7ccf2cb64b46970713ec4c70fbce49c462`. Frozen annotations, revision-qualified source and historical wire hashes were rechecked without modifying them. The lexical control is the preserved pre-repair request, not a fresh same-code graph-off run. Graph-assisted uses corrected retrieval/prior packing; combined uses corrected retrieval/evidence-aware packing. This does not causally isolate Graphify.

Exact window contents and identities (private validation artifact retained locally) include Git blob IDs, full-file SHA256, separate window SHA256 and all 165 source lines. The adjacent JSON is machine-readable. Neither window locations nor expected callers were mounted in the probes.

| Window | Exact source scope | Lexical SDK retention | Graph-assisted SDK | Combined SDK | Capability source views only |
|---|---|---:|---:|---:|---:|
| W1 | HEAD `metaflow/plugins/datatools/s3/s3op.py:578–605`, `S3Ops.list_prefix` | 582–604: 23/28 | 23/28 | 23/28 | 28/28 |
| W2 | BASE `metaflow/plugins/datatools/s3/s3op.py:578–597`, `S3Ops.list_prefix` | 582–592: 11/20 | 11/20 | 11/20 | 20/20 |
| W3 | HEAD `metaflow/plugins/datatools/s3/s3.py:707–751`, `S3.list_recursive` | 0/45 | 0/45 | 0/45 | 0/45 |
| W4 | HEAD `metaflow/plugins/datatools/s3/s3.py:602–655`, `_url` / `_url_and_range` | 0/54 | 0/54 | 0/54 | 0/54 |
| W5 | HEAD `metaflow/plugins/datatools/s3/s3op.py:848–865`, `lst` | 0/18 | 0/18 | 0/18 | 18/18 |

All 34 retained SDK source lines above come from diff excerpts. First-120-line file previews do not contain the missing operation windows. All 21 required question records had empty observation refs before packing; no complete required source objects were available for the packer to preserve in these runs.

| Actual runtime/wire measurement | Lexical control | Corrected graph-assisted + prior packer | Corrected combined |
|---|---:|---:|---:|
| BASE / HEAD artifacts loaded | 0 / 0 | 1 / 1 | 1 / 1 |
| Graph / lexical backend queries | 0 / 4 | 2 / 2 | 2 / 2 |
| Graph caller leads returned | Not queried | 0 | 0 |
| Admitted spans / retrieval characters | 20 / 15,242 | 0 / 0 | 0 / 0 |
| Required question records / retained SDK packets | 21 / 17 | 21 / 16 | 21 / 21 |
| Recorded source observations / delivered required objects | 24 / 0 | 4 / 0 | 4 / 0 |
| SDK impact-context JSON characters | 13,549 | 13,644 | 11,414 |
| Final prompt characters | 21,995 | 21,834 | 21,915 |
| Wire bytes including schema | 27,759 | 27,574 | 27,571 |
| Source reads / bytes | 307 / 2,931,148 | 838 / 7,052,777 | 838 / 7,052,777 |
| Wrong-side/invalid delivered required objects | 0 | 0 | 0 |

Zero invalid-object counts have zero delivered-object denominators; they are not accuracy successes. Each runtime arm retains 4 queries, 20 spans, 16,000 retrieval characters, 30 retrieval seconds and 22,000 prompt characters. Wire bytes are not tokens. Both graph artifacts authenticate 200 selected files within 2 MB; source omissions/quarantined placeholders remain explicit. Separate provider diagnostics return 0 callers, 4 callees and 13 import leads per side; those leads were not delivered in these requests and were not extra runtime query admissions.

Raw request SHA256, prompt SHA256, exact retained line ranges, packing omissions and all preceding measurements are in `.validation/repository-intelligence-bottlenecks-20261221/evaluator/comparison-and-capabilities.json`. Original accepted receipts remain untouched under `graphify-primary-20261221/`.

## Why the relationships are missing

**Pinned Graphify intentionally omits local instance typing.** Installed `graphify/extractors/engine.py:5439–5464` documents the recall trade for `x = Thing(); x.method()`: non-`self`/`cls`/`super` member calls defer rather than bind by bare method name and collide with unrelated symbols. `extract.py:_resolve_python_member_calls` at 2924 supports class-qualified and imported-module receivers. A lowercase locally assigned instance is neither. Upstream identity remains graphifyy 0.9.50 / `43d54acbfa9e731f7a592bb582c1f4b9d48ed73e`. The actual raw graph lacks the edges; this is not merely adapter rejection.

**The source facts are available without Graphify.** From diff-derived `S3Ops.list_prefix` questions, lexical search finds the source file. Existing AST enumeration shows:

- HEAD `s3op.py:642–643`: `s3 = S3Ops(s3config)` then `s3.list_prefix(prefix)` in `op_list_prefix`.
- HEAD 647–648: the same constructor then `s3.list_prefix(prefix, delimiter="/")` in `op_list_prefix_nonrecursive`.
- BASE counterparts: 630–631 and 635–636, bound to their separate source revision/hash.

`context_selection._refers` accepts direct same-file names or explicit imports; `s3.list_prefix` does not equal `S3Ops.list_prefix`. `_same_class_receiver` handles a method's first parameter inside its own class, excluding these module-level wrappers. `_role_candidates` parses the calls but rejects them without receiver binding.

`call_binding.binding_facts` is not a substitute navigation engine: it requires authenticated full-file capture, indexes module functions rather than methods, marks class-containing modules uncertain, and rejects text above 64,000 characters. HEAD `s3.py` is 67,182 bytes/characters; `s3op.py` is 48,261. Capturing a method window cannot convert it into full-file binding proof. Keep these gates unchanged.

**Reference discovery is distinct from call discovery.** Lexical search returns one best hit per file, often a definition. Whole-file AST Name-load inventory finds `partial(op_list_prefix, s3config)` at HEAD 861/1148 and `partial(op_list_prefix_nonrecursive, s3config)` at 863. The explicit import binds `partial` to `functools.partial`. These are callback/dispatch references, not helper execution at that statement. Current caller selection examines `ast.Call.func`, so it does not treat function-valued arguments as relevant references.

**The public path crosses a process protocol.** `S3.list_recursive` invokes `_read_many_files("list", map(self._url_and_range, keys), recursive=True)`. Other helpers construct a subprocess command from `s3op.__file__` and a mode string; CLI decorators dispatch to `lst`. Constructor typing cannot soundly invent an ordinary call edge across that boundary. The changed test already contains the member spelling `list_recursive`; that can seed uncertain definition navigation, but its receiver is not a proved imported-function binding.

## Offline capability observations

Two one-shot probes use existing APIs plus small AST inventories, not a new resolver or canonical review run. Bubblewrap mounts only read-only minimal runtime, source-only inputs, frozen Git objects and isolated output/scratch; no evaluator, expected caller locations, private configuration or network. Limits: 2 GiB address space, 60 CPU seconds, 120 wall seconds, bounded processes/files. Target modules are not imported or executed. Fixture Git commits exist only in disposable sandbox scratch.

Commands and outcomes:

- `python3 .validation/repository-intelligence-bottlenecks-20261221/run_probe.py` — exit 0; eight source fixtures and diff-derived frozen-source API navigation.
- `python3 .validation/repository-intelligence-bottlenecks-20261221/run_reference_probe.py` — exit 0; Name-load inventory of already discovered wrapper names and existing excerpt calls.
- `python3 .validation/repository-intelligence-bottlenecks-20261221/evaluator/evaluate.py` — exit 0; labels read only after probes finish, source/text/hash and wire retention verified.

One initial launch failed before execution: applying a process-count limit outside the namespace prevented namespace creation. The failed log/receipt is retained; applying the same limit inside the isolated process succeeded. Two completed capability probes, one failed launch, zero model/review-benchmark attempts. No proposed resolver guards are claimed tested.

| Generalized fixture | Existing caller roles BASE / HEAD | Resolved argument-shape facts | Meaning |
|---|---|---:|---|
| Same-file constructor receiver | unresolved / unresolved | 0 | Constructor join absent |
| Imported constructor alias | unresolved / unresolved | 0 | Import support alone is insufficient |
| Module-qualified constructor | unresolved / unresolved | 0 | Same receiver gap |
| One local instance alias | unresolved / unresolved | 0 | Alias propagation absent |
| Reassigned receiver | unresolved / unresolved | 0 | Preserve this uncertainty |
| Conditional constructor | unresolved / unresolved | 0 | Do not choose a branch |
| Explicit class-qualified reference | retrieved / retrieved | 0 | Context works, method proof remains unsupported |
| Direct imported function alias | retrieved / retrieved | 2 | Existing direct-function binding works both sides |

These are capability observations, not an eight-case defect benchmark or qualification of an unimplemented mechanism.

Metaflow seeds come exclusively from planned production caller questions. Each side independently performs four lexical API searches: the changed symbol, two wrapper names obtained from returned AST source, then the changed module's filename stem. That stem locates neighboring `s3.py`. No gold window/path, expected caller or defect phrase enters navigation. **BASE and HEAD have separate diagnostic four-query budgets**, not one shared runtime treatment.

Existing focused capture exposes BASE 571–617 (2,192 raw characters) and HEAD 571–629 (2,910), covering W2/W1. `capture_excerpt` on reference owners exposes `lst` BASE 807–864 and HEAD 819–876 (1,549 each), covering W5. Decorators, lexical dependencies and fragmented scopes remain explicit; no runtime dispatch or semantic proof follows.

Selected focus/reference views contain **13,968 raw characters across 104 physical fragments**. That exceeds the canonical 20-span cap. The character count excludes additional `excerpt_capabilities` emitted by navigation and is not total source read/capture work, serialized metadata or canonical admission. W1/W2/W5 alone occur in three views with 6,651 raw characters; their query allocation, metadata and final packing still require qualification. W3/W4 remain absent. **3/5 physical capability is not 3/5 SDK delivery**, a preferred profile or a native detection gain.

## Smallest justified proposed scope — not implemented

**A. Focus existing changed-source capture.** Refine `core/agent/semantic.py:_authenticate_changed_files` to pass known changed operation scopes to existing `collect_observations`/`capture_excerpt`, rather than unrelated first-120-line prefixes for large files. Preserve full small-file captures for existing binding facts. Multiple owners, renames and asymmetric sides need explicit coverage/omission handling: do not overwrite owners in a one-symbol-per-path map. This is the smallest measured source-capability opportunity: W1/W2 fit today's API.

**B. Bounded source-navigation relations beside current role selection.** Reuse `_imports`, `_module`, `_function`, `_shadowed`, `_call_name`, existing AST scopes and excerpts in `core/review/context_selection.py`:

1. Resolve a constructor spelling to one local or unambiguously explicitly imported class declaration. Keep ambiguous src/non-src module roots unresolved. Handle qualified import aliases without treating clipped search uniqueness as repository-wide uniqueness; existing unaliased dotted imports need care.
2. Recognize a preceding unconditional local `receiver = Class(...)`, optionally one same-scope alias. Require a unique relevant binding, no parameter/global/nonlocal/delete/rebinding, no conditional/loop construction, no comprehension shadowing. Match only a uniquely declared method of that source class. Unknown factories, destructuring, arbitrary attribute chains and inherited-only targets remain unsupported.
3. Preserve constructor, assignment, import, member-call and declaration anchors with snapshot/side/hash provenance. This is a **source constructor/member lead**, not resolved runtime type, dispatch, reachability or argument compatibility. Decorated targets retain wrapper uncertainty: Metaflow's `@aws_retry` does not disappear. No proof claims for metaclasses, custom `__new__`, descriptors, dynamic attributes or monkey-patching.
4. Admit explicit Name-load references separately from calls. A validated `functools.partial(helper, ...)` can nominate its enclosing dispatch operation as context, not an executed helper call. CLI/subprocess or generic callback protocol resolution remains out of scope.
5. Member spellings already present in admitted source/tests may nominate bounded uncertain source-definition candidates without fabricating receiver identity. This is a prospective route toward the public contract, not measured W3/W4 recovery.
6. Select relevance before both graph and lexical capture; reuse a fitting selected window in its admitted lookup where supported. The existing `SnapshotLeadRetrieval.query` callback already accepts either provider. Charge all real provider/capture work and fragments; stop before exceeding the unchanged four-query/20-span/16,000-character/30-second bounds. Graphify remains optional, source-verified, with lexical fallback.

Keep `call_binding.binding_facts` and `EvidenceView.complete_capture` proof gates unchanged. Do not create circular imports: `call_binding` already imports context-selection helpers. A small helper beside existing selection is narrower than a shared universal resolver, persistent graph or broad extraction refactor.

**C. One missing-context resolution attempt without an allegation.** The native CU-001 assessment was `fix_consistent`, `hypothesis=null`, with the gap “Bucket-root listing behavior and directory-marker semantics are not shown.” It was not the offline fixture's `unassessed` response. CU-002's missing test-execution evidence must not authorize execution.

`run_semantic` accepts valid rows, removes their IDs from `pending`, preserves gaps as incomplete, and investigates only non-null hypotheses. `assessment_repair` repairs malformed/missing rows. No hook explores valid missing-context rows. Calling `retrieve_context_questions` again returns already-attempted records.

A narrow proposed hook would select at most one unresolved existing source-role question for an admitted unit with gaps and no hypothesis. Treat model gap text only as an insufficiency signal; derive paths/symbols/exploration from authenticated source. Unsupported gaps stay unresolved.

Record one additional backend-owned attempt inside that existing question's bounded ledger, retaining its original identity/outcome, prior work and refs. Do not clear `attempted`, append arbitrary model-requested questions or reset budgets. `validate_question_records` re-derives the exact planned set; preserve that invariant and validate added attempt provenance on replay.

Reuse `_read`/`_capture` for immutable cross-file source, not broader model-facing `read_source` access (currently bundle-restricted). Permit at most one reassessment of the affected unit only when genuinely new authenticated material survives actual request packing. Preserve the first raw assessment and valid sibling rows. Reuse existing `semantic_discovery` accounting so `discovery_attempts`, `agent.max_steps` and shared review/provider limits all charge the call. No new source, clipped evidence or exhausted budget means no new model request.

The accepted arms already spend **4/4** queries, so such a hook currently defers. Initial allocation must reserve/reallocate inside four admissions or merge relevant lookup/capture; a fresh budget is prohibited. Any future model reassessment remains separately financially gated. No such call is authorized here.

## Proposed files, tests and remaining limits

Likely production scope is `core/agent/semantic.py` and `core/review/context_selection.py`. Existing hooks in `core/repository_knowledge/snapshot_graph.py` and `core/input/tools.py` should be reused; edit them only for a concrete capture-accounting need. Keep attempt records in existing bounded question/artifact structures. No new agent protocol, scheduler, database, dependency or proof-policy relaxation.

Future tests: constructors/import aliases/qualified names; one alias versus competing assignments; conditional/loop/closure/comprehension shadowing; ambiguous layouts; decorated/inherited/metaclass/dynamic cases; reference versus invocation; both revision roles; multiple changed scopes; query/span/time exhaustion; irrelevant/injected gap text; duplicate/no-progress attempt; source retained versus omitted by packing; preserved siblings/first assessment; malformed reassessment; checkpoint replay. These tests are proposed, not claimed run. Accepted prior 150-focused/1,434-clean passes remain historical validation; no new suite or benchmark was run.

Constructor typing alone cannot recover the full public-contract chain through callbacks, CLI dispatch and subprocess mode strings. The two unexposed windows remain a real limitation. Measure actual final serialized evidence before any paid rerun or profile promotion.

## Independent review and owner boundary

Two read-only source audits confirmed the pinned upstream omission, source-binding restrictions, null-hypothesis control flow and replay/budget constraints. An independent evaluation audit verified frozen hashes, source-derived seeds, oracle exclusion and the 0/5 SDK versus 3/5 capability distinction, including the separate budgets and 104-fragment caveat. Root reconciled reviews against source. No speculative resolution was promoted to proof.

Only this report, STATE and analysis receipts are written. No production/test edits, dependency installation, paid/local model inference, Metaflow execution, new benchmark review, staging, commits, push or profile activation. Stop before further implementation or benchmark execution.

Learning checkpoint: constructor syntax is not runtime dispatch; callback reference is not invocation; source availability is not admitted or serialized evidence. A missing-evidence string supplies neither source identity nor additional budget authority.
