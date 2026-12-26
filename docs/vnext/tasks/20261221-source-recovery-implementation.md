# RI-IMPL-20261221 — scoped source navigation and missing-context recovery

**Status: PARTIAL evidence recovery; implementation and deterministic qualification complete, owner review pending.** Native reasoning/defect detection remains unqualified. Graphify remains optional; its failed preferred-profile qualification is preserved.

Base HEAD `86c4e3ffcfe0936dea014bfe622504a8acfd12d4`, branch `vnext/01d-input-identity`; Codex, 2026-12-21. Scope is the three owner-approved corrections following [the source diagnosis](20261221-repository-intelligence-bottlenecks.md). Existing unrelated changes and accepted repairs are preserved. Exact candidate hashes/patch and the clean source projection are under `.validation/source-recovery-20261221/`.

## Result

Actual serialized provider requests now deliver **3/5 complete frozen Metaflow witness windows**, up from **0/5**. The first request delivers both complete changed-operation windows; one scripted reassessment additionally delivers the command-dispatch window. The public caller and URL/root-contract windows remain absent.

Both corrected lexical and optional Graphify-plus-lexical runs recover the same three windows. Graphify still returns no relevant incoming edges; this is source/lexical recovery, not evidence of a Graphify or native defect-detection improvement. Both reviews remain PARTIAL under scripted unassessed responses. No actual model reasoning, native findings, target execution or paid usage is measured.

## Source trace and implementation

The previous canonical requests contained partial diff windows but no authenticated required source objects. Existing `capture_excerpt` could expose changed operations, while `_refers` lacked a constructor-to-local-instance relation and caller selection ignored function-valued callback references. Schema-valid assessments with missing evidence and no hypothesis ended discovery without exploration. All corrections reuse current snapshot readers, AST helpers, source observations, packing, provider stages and budget objects.

Responsibilities across four production files:

1. **`core/agent/semantic.py`** — `_authenticate_changed_files` preserves applicable complete small-file captures for existing binding facts, then focuses admitted production-source operations through existing qualified AST reads. Each side resolves its own declaration; missing/asymmetric scopes, fragment omissions and admission failures are recorded. Changed test diffs remain in the existing unit/test context; test-body focus does not displace production source. Focus observations are cached by path/side/symbol, deduplicated and charged to the existing shared span/character allowance. Source JSON is charged once: raw text plus metadata excluding those already counted source characters. Newly registered focused captures rejected by admission are removed from canonical/view registries. Focused windows do not become full-file argument-binding proof.
2. **`core/review/context_selection.py`** — `_constructor_member` recognizes a unique preceding unconditional local constructor assignment, optionally one ordered local alias. It reuses `_imports`, `_refers`, `_function`, `_shadowed` and AST scopes. Parameters, competing/deleted/conditional/comprehension/exception bindings, dynamic class rebinding/decorators, unsupported inheritance/metaclasses/magic lookup, declared member mutation and property targets remain unsupported. The method declaration must uniquely match the nominated source class. `runtime_dispatch='unestablished'` remains explicit; constructor syntax is not runtime type, invocation or CLI/process reachability proof.
3. **Same context-selection module** — `_role_candidates` separately nominates explicit imported `functools.partial(helper, ...)` references, retaining the enclosing source operation and decorator context when it fits. Callback references are recorded as `callback_reference`, not direct invocation. Arbitrary command strings do not create caller edges. Semantic retrieval ranks and captures fitting graph/lexical windows before consuming preview capacity, with exact source reuse and the existing facade. Non-semantic adapter behavior retains its previous accounting.
4. **`core/repository_knowledge/snapshot_graph.py`** — carries backend-generated source-navigation metadata through the existing selector boundary; no new Graphify edges, extractor, index or provider is introduced.
5. **`core/review/budget.py`** — a synchronized `reserve_source_exploration` flag admits at most one executed source-exploration attempt across all bundles in the same review. It uses the existing lock/deadline/cancellation mechanism and resets with the existing per-review budget object. It does not add model calls, retrieval queries or another resource pool.

The list above separates the two responsibilities in context selection; there are **four distinct production files**, plus new `tests/test_source_recovery.py`.

## Bounded recovery workflow

`run_semantic` accepts and preserves the first valid assessment. If it reports missing evidence without a hypothesis, source questions supply the exploration seed; model gap text supplies no paths, symbols, commands or execution authority.

- Semantic context retrieval reserves one of the existing four query admissions for possible source exploration. Deferred original questions retain explicit `reserved_source_exploration` reasons; failed graph work remains charged. The shared cap remains four, not four plus a follow-up.
- `explore_missing_context` attaches an explicit immutable `ContextQuestion` beneath an existing question record, with its parent ID, snapshot, revision, side, source-derived seed and evidence role. It preserves the original question set and outcome. An observed caller operation can seed one bounded reference lookup. It never clears `attempted`, replaces the retrieval budget or creates an unrestricted investigator loop.
- The attempt records status/reason, original assessment, new observation IDs and source-navigation provenance. No capacity, no newly authenticated source, time exhaustion or an already-used review attempt preserves an unresolved/deferred obligation without another provider request.
- A reassessment is queued only for the affected unit. Immediately before transmission, the exact packed package must retain all new observation IDs. If packing omits them, no reassessment is sent. The existing `semantic_discovery` stage charges `discovery_attempts`, `agent.max_steps`, review/provider and financial admission; no new retry lane or limit is introduced.
- At most one reassessment follows. Malformed/failed reassessment preserves the first valid assessment and never invokes a third schema-repair call for that reassessment. Schema repair of an initially missing sibling completes before a pending valid unit's recovery is scheduled; valid siblings are not regenerated.
- Question-only legacy checkpoints cannot attest the additional charged exploration history: `validate_question_records` rejects reuse of records containing exploration, requiring current-run recapture. Durable cross-process exploration replay is not newly qualified.

`pack_request_context` reauthenticates `changed_source` against canonical source observations and selected unit paths. Mandatory changed operations, then complete role evidence, precede optional/verbose context under the same 22,000-character prompt limit. BASE and HEAD objects remain separate. No new allegation is created merely because context is missing.

## Frozen Metaflow serialized-request comparison

BASE `a7e34cbc95bb6055e9f10d97c1d646bca37ac5fa`; HEAD `dab31a7ccf2cb64b46970713ec4c70fbce49c462`. Frozen five-window annotations retain SHA256 `f876d13f5e0f68eeb9fdcf9f6696862149223494a25fff0c50e47c3fc17e98c8`. They are read only by the evaluator after reviewer exit. Reviewer mounts contain minimal authenticated runtime, the frozen Git object store, existing graph artifacts and per-arm output; no annotations, expected witness locations, future fixes or real credentials. No production path/symbol/search term is hardcoded for Metaflow.

| Frozen window | Preserved lexical control | Corrected first request | Corrected source reassessment |
|---|---:|---:|---:|
| HEAD `s3op.py:578–605`, changed operation | 23/28 lines, partial diff | 28/28 | 28/28 |
| BASE `s3op.py:578–597`, changed operation | 11/20 lines, partial diff | 20/20 | 20/20 |
| HEAD `s3.py:707–751`, public caller | 0/45 | 0/45 | 0/45 |
| HEAD `s3.py:602–655`, URL/root contract | 0/54 | 0/54 | 0/54 |
| HEAD `s3op.py:848–865`, dispatch | 0/18 | 0/18 | 18/18 |
| **Complete physical windows** | **0/5** | **2/5** | **3/5** |

Paths above are relative to `metaflow/plugins/datatools/s3/`. Exact source-window identities/contents remain in the prior evaluator-only window record (private validation artifact retained locally). Both corrected profiles have the same coverage vector. This table describes actual individual requests; 3/5 is not a union-only result.

| Measured work | Preserved lexical control | Corrected lexical | Corrected optional graph + lexical |
|---|---:|---:|---:|
| Offline serialized requests / native requests | 1 / 0 | 2 / 0 | 2 / 0 |
| Actual retrieval queries | 4 | 4 | 4 |
| Admitted spans / characters | 20 / 15,242 | 5 / 14,254 | 4 / 13,517 |
| Prompt characters, request 1 / 2 | 21,995 / — | 21,802 / 21,915 | 21,948 / 21,990 |
| Authenticated source objects, request 1 / 2 | 0 / — | 4 / 5 | 3 / 4 |
| Unique source text characters, request 1 / 2 | 0 / — | 5,360 / 6,909 | 5,231 / 6,780 |
| Snapshot reads / bytes | 307 / 2,931,148 | 464 / 3,627,738 | 637 / 6,350,618 |
| Actual graph artifact load attempts successful | 0 | 0 | 2 |
| Wrong-side/unauthenticated delivered objects | 0 | 0 | 0 |

Every corrected source object and actual diff line was checked against exact Git bytes, revision, range and hashes. The old control is byte-preserved historical evidence, not a fresh same-code ablation; counts and changed orchestration do not isolate Graphify causally. Both corrected arms use actual canonical runtime/provider serialization with a scripted unassessed response, not a fresh native model. Synthetic usage counters are not actual token/cost measurements; new paid spend is zero.

Graph incoming queries still return no leads. The extra dispatch source is obtained through a constructor caller and its callback reference; it does not prove CLI invocation or subprocess protocol reachability. The public caller and URL/root contract remain missing. Graphify is not promoted to preferred; no model precision, recall or defect-detection gain is claimed.

## Generalized regressions and scripted workflow qualification

New `tests/test_source_recovery.py` contains **25 parameterized test cases** over independently constructed inert Git repositories/source. They cover local/imported/module-qualified constructors and an ordered alias; reassignment, conditional/exception binding, dynamic class decoration/rebinding and member mutation; explicit partial references versus shadowed factories and command strings; focused operations beyond a large unrelated prefix; rejected capture cleanup; successful, malformed and provider-failed reassessment; no-step-capacity deferral; actual packing omission; sibling schema repair; hostile gap text; and one exploration shared across review bundles.

Existing focused selections additionally cover stale/foreign/ambiguous graph data, canonical observation forgery, exact selection/capture reuse, per-side roles, packing, runtime budget cancellation and OpenAI usage accounting. These overlap the full suite; counts are not additive. Mechanical providers establish control flow and wire retention only. They do not establish actual model reasoning, semantic completeness or runtime-confirmed defects.

Validation:

- Fail-before on accepted source: **4 failed / 5 passed**, the constructor/reference controls fail for the intended missing behavior.
- Final focused selection: **165 passed**, exit 0. Command: `python3 .validation/source-recovery-20261221/run_isolated.py test tests/test_source_recovery.py tests/test_context_questions.py tests/test_03c_admission.py tests/test_03b_packing.py tests/test_semantic_review.py tests/test_graphify_primary.py tests/test_runtime_reliability.py tests/test_openai_usage_accounting.py -q --disable-warnings --junitxml=<artifact-directory>/focused-sealed.xml`.
- Exact **777-entry clean projection: 1,459 passed / zero failed or errors / 21 unchanged skips**, exit 0, 129.42 seconds. Command: `python3 .validation/source-recovery-20261221/run_isolated.py test -q --disable-warnings --junitxml=<artifact-directory>/full-sealed.xml`.
- Canonical offline comparison: `python3 .validation/source-recovery-20261221/compare.py`; both arm exits 0. Evaluator: `python3 .validation/source-recovery-20261221/evaluate.py`, exit 0.
- Earlier focused/full/comparison attempts remain recorded, including a low-level query-accounting regression fixed before final validation, an initial double charge in new focused-capture accounting, and one nonexistent-test-path selection that ran zero tests. No failed attempt is relabeled a native analytical result.

The projection starts from accepted 776-entry source, changes exactly four production modules and adds one test module. It excludes six closed-investigator worktree tests and unrelated Phase09/user work. The 21 skips are the same five gated Docker, three dedicated historical collection, six missing replay mount, one missing preimplementation source and six missing frozen diagnostic cases. No dependencies were installed. Tests and static target analysis use the existing no-network Bubblewrap profile, read-only source/Git metadata and isolated scratch. Metaflow is never imported or executed.

## Independent review and limitations

Independent read-only review found and verified fixes for mixed-validity scheduling, dynamic class bindings and rejected focused-capture registry cleanup. Root added conservative receiver/member mutation controls, decorator-preserving callback windows, and a synchronized review-wide guard. Final independent source recheck found no further blocking issue. It was a source review, not independent test execution.

Remaining limits: one reserved initial query can reduce up-front breadth when no gap is reported; explicit deferrals remain and are not silently called complete. Public-contract evidence is still absent; supported constructor/alias shapes are deliberately narrow; callback references do not resolve command/process protocols; focused scopes do not establish complete-file argument facts; old question-only checkpoints cannot reuse exploration; token/server-template qualification and existing financial safeguards remain as previously documented. No new paid/native experiment is authorized by these deterministic results.

## Proposed commit boundaries and owner gate

Nothing is staged or committed. Preserve separate earlier proposals for the accepted accounting correction, accepted Graphify artifact/retrieval/packing repairs, and unrelated Phase09/investigator work.

This task is best one coherent checkpoint: `core/agent/semantic.py`, `core/review/context_selection.py`, `core/repository_knowledge/snapshot_graph.py`, `core/review/budget.py`, `tests/test_source_recovery.py`, this report and the new STATE entry. Operation admission, reservation, exploration and reassessment gates are coupled; splitting them without their guards would leave intermediate behavior misleading. Use saved patches/member hashes against the accepted source projection rather than staging whole dirty files against HEAD.

No preferred-profile activation, commit, push, model change, new dependency/database/agent architecture, privilege expansion, target execution, native inference or publication occurred. Stop for owner review before the next native Metaflow evaluation.

Learning checkpoint: why is a declared constructor/member relation weaker than runtime dispatch? Why must new source survive exact request packing before reassessment? Why does one review-wide reservation belong in the existing atomic budget rather than a new investigator loop? Explain these with the retained first assessment, explicit follow-up question, four physical query admissions and immutable per-side source objects.
