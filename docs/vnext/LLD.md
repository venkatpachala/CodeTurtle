# Low-level design — target contracts, not existing APIs
Inspect existing Pydantic models and evolve with migrations/compatibility; do not duplicate blindly. Use pure domain functions and Protocol ports; infrastructure adapters depend inward. Existing canonical ReviewResult is authoritative output; plan schema migration rather than incompatible overwrite.

## Domain and invariants
| Contract | Minimum fields / invariants |
|---|---|
| Snapshot | repo identity, BASE/HEAD/comparison-base, content/diff/config hashes; immutable source |
| SourceAnchor / SourceObservation | snapshot, side, revision, path, exact line range, file/excerpt hashes, completeness; validate against pinned source |
| ChangeUnit / SymbolChange | old/new paths, hunk, symbols, change kind, clipped flag; added/deleted/renamed explicit |
| ScopeItem | stable ID, planned/started/completed/failed/skipped/deferred, reason; fixed denominator |
| DependencyEdge | source/target IDs, directed relationship, snapshot side, extractor version, anchor, resolution exact/inferred/ambiguous/unresolved |
| ReviewBundle | changed units, required and optional observations, unresolved obligations, token budget |
| Hypothesis | stable ID, category, changed anchor, trigger, expectation/authority, observed claim, proposed severity, missing questions |
| VerificationObligation | hypothesis ID, scoped claim, required evidence, expected behavior source, selected method, deadline |
| CheckSpec | check ID, target, test artifact hash, expected authority, execution profile, timeout, required fixture |
| ExecutionResult | snapshot/check/environment hashes, outcome, exit, assertions, stdout/stderr artifact, duration, reached target, repetitions |
| VerificationRecord | method/rule version, exact observation IDs, check result IDs, assumptions, replayability, validation outcome |
| Finding | hypothesis, disposition, attribution, severity, anchors, evidence IDs, unresolved questions |
| ReviewResult | schema, run identity, snapshots, execution health, policy decision, manifest, findings, unresolved leads, metrics |

## Interfaces (illustrative)
```python
class RepositoryKnowledge(Protocol):
    def lookup_symbol(self, snapshot_id: str, qualified_name: str) -> LookupResult: ...
    def callers(self, snapshot_id: str, symbol_id: str) -> EdgeResult: ...
    def callees(self, snapshot_id: str, symbol_id: str) -> EdgeResult: ...
    def related_tests(self, snapshot_id: str, symbol_id: str) -> EdgeResult: ...
class SourceReader(Protocol):
    def read(self, snapshot_id: str, anchor: SourceAnchor) -> SourceObservation: ...
class Verifier(Protocol):
    async def verify(self, obligation: VerificationObligation) -> VerificationRecord: ...
```
Each result carries status (complete/partial/unavailable), exact side, limits, reason and provenance; no empty-list-as-proof. Graphify schema qualification in GRAPHIFY.md.

## Implemented 01.1 contract boundary

Canonical runtime output is schema2.5. `core/domain/finding_verification.py` extends the existing finding-verification records rather than adding another evidence store. `Outcome` retains its model-facing shape and is re-exported by `core/agent/semantic.py`. `BehavioralClaim` preserves raw trigger/expected/actual strings alongside optional authenticated structure and explicit unknowns. Concrete invocation inputs come from the existing bounded pure facts, not inference from ambiguous prose. New nested inputs use bounded canonical JSON text and reference tuples; `DomainRecord.frozen` alone does not freeze dictionaries. Existing `PureContractCheck` dictionaries remain compatible and are revalidated at source/serialization boundaries.

`DispositionAssessment` separates work completion/failure/deferral, reported model conclusion, protocol validation, evidence validation, bounded semantic checking and final disposition. A completed C02 proof exchange can remain semantically unestablished and unresolved. Invalid C01/C03 refutations remain invalid, never rewritten into support. Requirement response assessments are stage-local; the serialized run assessment reflects final adjudication. Existing status strings remain compatibility projections, not proof labels.

`VerificationAttempt` records actual invocations, including absent responses on provider failure. Returned text has full/retained hashes, length and clipping metadata at the existing16000-character retention cap. Deferral before an invocation creates no fake attempt. Current final model decisions must agree with their captured response and accepted attempt state; historical optional fields do not grant fresh eligibility.

`FindingVerificationRecord` binds the claim fingerprint, snapshot, exact observation membership, behavior/origin references and method-specific payload. Model support is `source_supported`; narrow replayed rules are `bounded_source_rule`; bounded transitions with model-interpreted expectations are `bounded_transition_model_contract`; authenticated boolean shortcuts remain `source_heuristic`, not deterministic semantic proof. Duplicate-definition/external-CLI signal origins currently lack the required authenticated contract, so their unchanged predicates cannot produce a new promoted finding through the record adapter. They retain explicit unresolved/unsupported provenance. No runtime-confirmed producer is added.

`SourceFindingVerifier` owns the existing record collection. Its compatibility verdict return stays VERIFIED/DISPROVED/UNCERTAIN. `verify_candidates` retains its survivors/drops interface and gains a method recorder for existing shortcuts. Every newly promoted product finding requires exactly one matching authenticated final record; candidate/verification ownership is one-to-one. `ReviewResult` checks both directions, method strength, claim identity and source references on construction/access/serialization. Pure replay also binds the signed trigger to its structured inputs through the existing bounded keyword-call parser. A valid quotation establishes authenticity, not semantic entailment.

Historical schemas2.0–2.4 retain their versions, claims and display values; missing new provenance stays unknown. They are inspectable but not fresh product findings, publication plans or worker completion/recovery evidence. CLI incremental review carries them only as leads requiring revalidation. Schema2.5 cannot bypass its checks with a supplied legacy/migration flag. No historical predictions or scorer outputs are rewritten.

Model-facing schemas, prompts,24 frozen request payloads, claim/finding fingerprint algorithms, verification predicates/budgets and deterministic policy remain compatible. The00D diagnostic sidecar remains optional, separate and nonauthoritative. This boundary prepares method-specific evidence for future verification; it adds no target-code execution, risk activation, retrieval redesign or provider change. Implementation evidence and intentional output changes: [01.1 task record](tasks/01.1-20261217T121837Z.md).

## Implemented 01.2 transport boundary

Current output is schema2.6; the01.1 section above describes that task's2.5 boundary. Historical2.0–2.5 remain historical-only. `EvidenceContext` contains immutable scoped requirement/source/fact/origin refs and required paths. `EvidenceView` resolves against current explicitly loaded intent and pinned observations, never prior model verdicts. Authority and path applicability are independent checks. Every applicable original criterion must survive, including opposing criteria; source identity is not semantic support.

`SnapshotBundleTools` registers strict canonical captures separately from its unchanged tool projection. `run_semantic` adds original resolved evidence only to proof. `SourceFindingVerifier` reauthenticates before all routes; the neutral challenge uses authenticated original criteria without changing its anonymous package. Generic final verification adds the bounded evidence packet. Required omissions/overflow retain typed gaps and prevent promotion. Character caps include serialization overhead but are not token-level guarantees (Phase03 limitation).

Existing checkpoints persist capture bodies for cold reconstruction; canonical results store source bodies once and agent records retain refs. Producer membership, source bytes and fact inputs are reauthenticated after cache loss. Checksum validity alone grants no authority. Schema2.6 promotion also validates origins, all applicable criteria, required-path coverage and bounded fact identity against complete canonical file captures. Missing/forged refs cannot be recovered by a legacy marker.

The existing bounded interpreter is unchanged; its optional status path distinguishes unsupported/unavailable/incomplete from no_sampled_difference. Cross-file source/import text can be transported; general call-target resolution, dynamic Python semantics, executable verification and defect-recall improvements are not established. [01.2 implementation and validation](tasks/01.2-20261217-implementation.md).

## Implemented 01.3 qualification boundary

`qualify_finding` admits complete observable allegations; it does not refute from guard/error keywords in mixed BASE/HEAD text. Verify-loop legacy snippets/graph/test text are hints, and bare DISPROVED remains unresolved. Only `SourceFindingVerifier.validated_refutation` can authorize disproved: it reuses the producer's current snapshot, exact observations, context/authority and record validation. Source_heuristic positive predicates cannot be inverted into refutation; source-based model reasoning retains its actual nonformal strength.

Reflection accepts unchanged witnesses only from an exact backend-selected/authenticated path allowlist. Missing selected captures can be recollected through the existing bounded collector; invalid refs never grant access. Finding file/bundle/line/grounding remain separate exact-path gates; basename similarity is not path identity. Rejected or unavailable witness work remains uncertain/unresolved and degrades context health. Existing promotion ownership, source rules, schema2.6, budgets, prompts and policy remain. [01.3 implementation](tasks/01.3-20261218-implementation.md) documents supported domains, red/pass evidence and limitations.

## Original 01C — independent verification work accounting

`ReviewBudget` owns the shared candidate-attempt and verification-survivor ceilings (both default3), alongside existing12 model reservations/120000 prompt characters/300s between-call wall admission. `verify_candidates` counts a qualification-admitted candidate in `verification_work.admitted` before quota admission. This is the eligible queue count, including candidates later deferred. `attempted` increments immediately before any graph/verifier/shortcut work; failure, unresolved output and authenticated refutation consume the attempt. Later batches sharing the same budget cannot restart the quota. Survivor exhaustion independently defers remaining eligible work. These are verification-loop survivors, not final promoted findings: canonical authentication and deterministic policy still follow.

One started candidate attempt finishes as survivor, refuted, unresolved, failed or exhausted. `verified` separately counts positive verifier returns before post-verification qualification. `deterministic` counts attempts containing a source-rule/heuristic/pure calculation; it does not assert semantic proof or exclude an accompanying neutral model challenge. Deferred-before-start work increments `deferred`, while exhaustion inside a started attempt increments `exhausted`. Incomplete/hedged/out-of-scope inputs rejected before this boundary consume no attempt. Failed graph lookups consume the existing4-call graph quota too.

Each native completion reserves the existing shared model budget; each existing protocol repair reserves separately. `AIGateway.generate` accepts that budget, checks provider admission immediately before invocation and reserves again for an existing gateway retry. `calls` counts model-work reservations, not guaranteed HTTP requests. `provider_attempts/successes/failures` count provider-function invocations and returns/errors; `gateway_failures` separately counts post-return failures. A returned response is not necessarily valid JSON or sound reasoning. Injected deterministic callbacks can consume a reservation without a provider invocation. Provider-internal HTTP activity is not newly instrumented.

Budget denial before a response is deferred, not a fabricated provider failure. `VerificationAttempt` allows an absent response only for actual failed/provider work or explicitly deferred/budget work, with no fabricated capture hashes. Both remain ineligible for promotion. Existing sidecar events reconcile starts, finishes, deferrals and provider calls; candidate IDs take precedence over ambiguous file/title matching. Diagnostics remain separate and nonauthoritative. No schema version, model instructions/settings, source predicates, evidence gates or policy changes.

Wall limits are admission checks, not cancellation of in-flight work; character ceilings are not token-level guarantees. Strict cancellation/transport accounting and token admission remain later hardening concerns. Implementation and deterministic evidence: [01C record](tasks/01C-20261218-implementation.md).

## Original01D — authoritative remote input and reviewer identity

Remote API descriptors are a nonauthoritative acquisition channel. The existing Git snapshot seals the complete merge-base-to-HEAD comparison; target BASE remains distinct. Bounded NUL-delimited raw/numstat inventory records path/status/blob/mode/binary facts. API counts, paths, statuses, rename, available blob/stat fields and acquisition failures are reconciled explicitly; API patch formatting is never required to equal Git text.

Preparation keeps `(provider,snapshot,report)` and one canonical diff body in pipeline context. Snapshot configuration binds the captured remote target, API/inventory hashes, exclusions and preparation version. Complete canonical inventory/diff is separate from admitted paths. Existing ignores and nonsource binary exclusions are explicit; unsupported material source/paths cannot disappear from completeness accounting. Facts/units are reconstructed from canonical input while original untrusted PR title/body metadata survives.

Runtime authenticates target, canonical input, inventory and scope before inference, and derives health gaps from the authenticated report rather than only mutable pipeline omissions. Missing authoritative input fails before agent work; all-ignored scope skips. Publication independently reopens pinned Git, checks current input/reviewer bindings and preserves all prior finding/diff/live-tip guards. Unsupported patch/source types remain inventoried or explicitly unavailable, not semantic proofs.

Existing `reviewer_identity()` now hashes versioned framed path/SHA256 records via existing canonical JSON digest. Scope is application Python under core/cli plus config.py; it includes untracked/ignored source but is not dependency identity or loaded-code attestation. Bounded regular-file/no-follow/nonblocking reads avoid special-file blocking. Source-root Git metadata requires matching show-toplevel and checked exits; unknown metadata never means clean. Scoped tracked membership also detects ignored source differing from a commit despite Git dirty=False.

Runtime captures start/end identity and records stable/drifted/unavailable. Drift prevents approval. Jobs/checkpoints reuse the framed helper; current worker normal/recovery completion requires matching queued identity. Old IDs miss/resubmit; old results remain readable but cannot acquire current eligibility by omitting new metadata. Schema stays2.6; no policy, prompt, model, context, budget, dependency or analyzer redesign. Final deterministic evidence and supported limits: [01D implementation](tasks/01D-20261218-implementation.md). Phase01 closure remains owner-gated.

## Orchestration
1. Validate request, capture sealed snapshots, reconcile diff inventory; freeze scope before filtering. Avoid dirty source capture until atomicity tests exist.
2. Compare Python AST definitions/module statements; classify signature/return/predicate/exception/async/resource/unknown. Renames and dynamic dispatch unresolved when ambiguous. Map risk to required dependency questions.
3. Retrieve mandatory changed/base source and direct relevant contracts; resolve graph paths; exact/lexical fallback. Rank optional graph/lexical/semantic context, dedup by snapshot/path/span, budget tokens using provider tokenizer or conservative bound. If mandatory context cannot fit, split or record omission. No fixed top-k as sole scope authority.
4. Rules produce typed diagnostics, structural leads or verified records depending on strength. Native semantic agent consumes leads with tracked admission; use structured hypothesis schema. Bounded tools, rounds, output, retries and deadline. Preserve valid rows on partial failure; separate attempt/survivor budgets. Keep raw hypotheses in opt-in sanitized trace.
5. Investigation builds evidence questions; seek supporting and opposing reachable paths. Use exact HEAD for refutation and BASE for attribution. Source citation integrity != semantic entailment. LLM interpretation may be SOURCE_SUPPORTED but not automatically confirmed. Refute only scoped claim with valid counterevidence; passing test alone not refutation.
6. Choose cheapest sound verifier: parser/rule/type/schema, bounded pure interpreter, independent targeted test. Derive boundary inputs from constants/predicates (e.g. 17/18/19), only supported semantics. Generated test needs justified expectation and actual target reach; identical spec across base/head, clean isolated state. Setup/collection errors or flaky checks inconclusive.
7. Classify disposition: HYPOTHESIS, SOURCE_SUPPORTED, STATIC_CONFIRMED, RUNTIME_CONFIRMED, REFUTED, UNVERIFIED. Attribution: INTRODUCED, PRE_EXISTING, INTENDED_CHANGE, UNKNOWN. Separate severity. No verified record may be minted by LLM. Validate stored observation membership and hashes; authenticate from source where necessary.
8. Policy: independently established introduced blocking finding -> BLOCK (even if other work partial, preserve status separately); failed required execution without blocker -> INCONCLUSIVE; missing required coverage/material concern -> NEEDS_REVIEW; otherwise NO_BLOCKERS_FOUND. Existing MERGE/COMMENT compatibility must be migrated/tested; never interpret no blockers as proof safe. Explicit user authorization for publication; verify live SHA.

## Lifecycle and persistence
Run: CREATED -> SNAPSHOTTING -> INDEXING -> PLANNING -> DISCOVERY -> INVESTIGATION -> VERIFICATION -> EVALUATION -> PERSISTED; terminal COMPLETE/PARTIAL/FAILED/CANCELLED. Task: PENDING/RUNNING/COMPLETED/FAILED/DEFERRED/CANCELLED. Terminal reasons required; preserve evidence before updating state. On restart, interrupted tasks marked incomplete; only reuse keyed by exact input/config/reviewer/check/environment hashes. Existing durable worker/checkpoint implementation first; SQLite if needed: runs, scope, tasks, hypotheses, findings, evidence, checks, executions, events, artifacts, policy_decisions. Foreign keys/unique IDs/transactions, append-only events, bounded content-addressed blobs. Model/graph caches include provider version and config; never cross snapshot reuse without validated invalidation.

## API/CLI target
CLI review committed/local/remote, explain/reproduce ID, doctor, JSON. Exact flags from current `--help`. Optional POST /v1/reviews -> 202 run ID; GET status/findings/coverage/report/events; POST cancel/reproduce; idempotency key bound to request identity; loopback/auth and registered workspace allowlist. MCP review_changes/get_status/get_findings/explain/reproduce, no arbitrary path or shell. Exit semantics target 0 complete no blockers, 1 block, 2 needs review, 3 inconclusive; document compatibility before changing. Treat canonical health as source of truth in harness, not exit code alone.
