# R13A — Context admission and evidence delivery

Status: PARTIAL at owner acceptance boundary. The deterministic implementation and supported mechanical paths are qualified; historical witness completeness, exhaustive per-observation attribution and native analytical quality remain unqualified. No paid evaluation is authorized.

Base: published `503e418d14592c6e0d35f846576a63cd97455ab6`. Branch: `feat/context-evidence-delivery`, separate worktree. Implementation checkpoint: `20801c2` with prompt identity `semantic-contract-v12-context-delivery`. Author: Codex, 2026-12-28. Original R13 remains frozen on the published reviewer; this is a separate engineering comparison.

## Problem, contracts and diagnosis

The immutable original manifest has SHA-256 `f74f2250f54a947f2d770bd5d2e29907a2b9115ac21458e79b27e6b75fc2b99a`. All 21 sealed members were rechecked. No historical result was overwritten. Original four-cell replays and engineering variants are distinct directories under the private canonical checkout's `.validation/r13a/`; evaluator annotations never enter reviewer mounts.

Two Click #2829 cells reached operation admission but rejected a mandatory 23,265-character prompt against 22,000, an excess of 1,265. The prospective provider body is 27,196 UTF-8 bytes. Response schema is outside that prompt gate (2,488 canonical schema JSON characters measured separately). These measurements are ASCII, so characters equal bytes. Exact rejected bodies are retained privately.

| Mandatory category | Characters / bytes |
| --- | ---: |
| BASE operation source | 4,974 |
| HEAD operation source | 4,980 |
| Repeated citation source | 861 |
| Source metadata and span catalog | 2,750 |
| Evidence IDs | 550 |
| Obligation records | 1,185 |
| Hypothesis text | 50 |
| Requirement field | 8 |
| Other metadata | 1,425 |
| JSON structure | 4,381 |
| Instructions and package delimiter | 2,101 |
| Total | 23,265 |

No caller, callee, relevant test, documentation or counterevidence source body was present in that mandatory packet. The eight-character requirement field is a representation, not established compatibility authority. Category counts partition escaped JSON values and structure; they are not independent tokenizer measurements. Instructions are a single provider input string, rather than separate system/developer messages. The schema belongs to the serialized body but not the production character gate.

The independent gates remain distinct: the default per-request character limit is 22,000; review aggregate is 120,000 characters; shared default generation limit is 12 and wall limit is 300 seconds. Provider body includes schema and framing. OpenAI's existing verified-model capacity check and byte-based input estimator are estimates, not a tokenizer proof. Ollama retains its separate context/token-count contract. Financial admission prices the prepared body and reserves through the existing ledger; context allocation grants no spending authority.

Each Click #2788 cell registered 257 unique observations: 254 windows and three function-scoped records, all marked truncated. Four reached a wire request; 253 did not. The historical registry has no exact duplicate identities or overlapping ranges. The source was fragmented because class-level source collection fell back to arbitrary module statements when a class had no fitting function excerpt. Discovery dry runs created 228 class fragments before proof, not after discovery. Repeated binding-gap metadata and hundreds of source references then crowded a separate 16,000-character evidence transport limit. Four retained observations cannot be interpreted as 253 relevant operations lost. Historical timestamps, relevance scores and exact omission decisions are absent for many registry entries. The audit reports these as unknown rather than reconstructing an invented ranking.

Graphify had indexed the selected files but construction calls targeted class nodes, whereas questions seeded the initializer node. File indexing therefore did not imply useful initializer relationships. The original B graph observations described real navigation outside the annotated witness windows. Source ranking cannot turn those into relevant witnesses by relabeling them.

## Implementation and data flow

`core/review/proof_context.py:compact_proof` constructs only the model-visible projection. It reauthenticates each directional operation against `EvidenceView`, snapshot, revision, path, range and exact packet membership. A short selectable span becomes a stable reference only when its source identity and bytes match an operation already present in that request. The original selectable span catalog, ledger, required flags, unresolved dependencies, independently differing dependency metadata and final response resolver are preserved. Repeated operation identity and trace-only obligation IDs need not be retransmitted. Conflicting identities are not merged. Incomplete source remains incomplete.

`core/agent/semantic.py:_capture_changed_files` handles class-level changes as changed class headers, contracts or declarations, instead of capturing arbitrary module fragments. Python test operations are eligible for authenticated changed-source capture. It records omissions when bounded captures cannot fit. This reduces unnecessary collection; it does not establish repository-wide completeness.

`core/review/context_selection.py:pack_request_context` deduplicates identical unsupported binding records without merging distinct anchors, sides or claims. Required directional bodies remain atomic. Requested tool feedback precedes automatic relationship rows, which precede optional metadata. Where a role and requested tool share the same authenticated observation, one body satisfies both references while graph and lexical/AST provenance remain in their original records. Full registered navigation packets and canonical source equality still govern delivery. New packing receipts include retained observation IDs, owning hypothesis and observation IDs on source omissions. These are stage priorities, not an invented numeric relevance score.

`core/review/context_budget.py:proof_overflow_limit` adds an opt-in OpenAI proof ceiling configured by `Settings.openai_proof_character_limit` (unset by default, maximum 44,000). It borrows only enough unused aggregate capacity for mandatory proof context. Optional context cannot consume borrowed capacity. The locked `ReviewBudget.reserve` remains authoritative after packing, so concurrent workers cannot double-spend a shared estimate. Discovery and Ollama receive no overflow allowance. Worker configuration identity includes both new settings.

`core/review/proof_packets.py` provides an opt-in two-question directional fallback (`proof_decomposition_enabled=False` by default). It accepts only dependency-free, uniquely reconstructed top-level operations. Both packets must fit before any call. Each carries the original directional source, claim, trigger, authority information, assumptions and outstanding obligations. It rejects method/receiver closure, external dependencies and joint opposing evidence. Missing or unknown outcomes, assumptions and incompatible properties prevent combination. Compatible original-source selections pass through the existing span resolver, transition checks, investigation closure, candidate qualification and independent verifier; summaries never become verification evidence. A partial second-call budget/provider failure preserves the first attempt and cannot form a combined answer. Unsupported or oversized work retains `proof_context_unavailable` and its reason.

`SnapshotGraphProvider.query` seeds incoming initializer lookups with the uniquely authenticated directly declaring class as well as the existing initializer. The actual class endpoint and upstream edge remain unchanged. Lexical caller search also uses that class name. Calls remain `class_invocation`, with `runtime_dispatch=unestablished`; decorators, metaclasses, custom `__new__` and subclasses do not become proven dispatch. Duplicate identities and inherited-only initializers do not acquire invented edges. A missing/conflicting initializer graph node still prevents this bridge. No extractor, dependency, database, source-authentication or verification-policy change was made.

The smallest alternative was a blanket budget increase. It was rejected: redundant context and class capture caused avoidable loss, and higher limits alone would not establish missing authority or dependencies. The chosen trade-off adds a compact projection and conservative opt-in allocation/decomposition, while keeping full audit artifacts and fixed defaults.

## Mechanical comparisons

All figures below are exposed development diagnostics, not held-out or native model scores. Fixtures use request contents alone and abstain on behavior. Reviewers mount only their source projection, exact two-commit Git inputs and a fresh per-cell output directory. They have no network or evaluator mounts. Actual restricted Graphify extraction is enabled in combined cells. Synthetic token counters are not reported as real usage.

| Cell | Registry observations before → after | Retained before → after | Witness lines before → after | New proof prompt / provider bytes | Queries before → after |
| --- | ---: | ---: | ---: | ---: | ---: |
| Click #2829 lexical | 2 → 5 | 2 → 3 | 64/146 → 64/146 | 21,350 / 25,107 | 3 → 3 |
| Click #2829 combined | 2 → 4 | 2 → 3 | 64/146 → 64/146 | 21,934 / 25,757 | 5 → 3 |
| Click #2788 lexical | 257 → 10 | 4 → 7 | 7/25 → 11/25 | 21,275 / 25,759 | 12 → 11 |
| Click #2788 combined | 257 → 10 | 4 → 8 | 7/25 → 11/25 | 21,497 / 25,997 | 18 → 17 |

The corrected fixed-limit cells each transmit one proof request, versus zero originally. All remain analytically partial and produce no verified finding or advisory from the abstaining fixture. A retains three complete annotated windows out of nine. B retains two of four. Remaining A parser/processing witnesses and B environment-path witnesses are not recovered completely. Increased raw observation count for A is not a quality score.

A/B/C/D comparison: A is the preserved fixed historical implementation; B is corrected evidence collection/compaction with the same 22,000 cap; C enables a 44,000 proof ceiling inside the unchanged aggregate; D enables bounded directional decomposition. B/C/D produce the same Click witness coverage and request counts (Case A four total requests; Case B five). C borrows no capacity on these fitting packets; D performs no split on them. There is no additional historical improvement to attribute to either feature. A real oversized pure-operation fixture demonstrates two fitting original-source questions; dependency/receiver/opposing-evidence controls reject unsafe splits. Mechanical supported and negative verification fixtures test the downstream path separately.

Graphify loads both sides for A (61 files each) and B (60 each), with no file omissions. Coverage remains partial or unknown: A records 1,252 invalid entries and four conflicts per side. Conflict quarantine is preserved. A now returns two relationships and retains one graph-attributed observation; B returns six and retains four. Both contribute zero additional annotated witness lines. Graphify remains canonical, with lexical fallback. A combined wall time is 6.55 seconds versus 3.01 lexical; peak RSS is 94,832 versus 65,656 KiB. B is 6.70 versus 5.14 seconds and 87,904 versus 69,380 KiB. Single runs do not establish stable performance effects. New cold graph preparation is 1.47–1.67 seconds per revision; authenticated exact-artifact reuse is 0.058–0.063 seconds. Cache artifacts match their original identities.

Falcon and Metaflow have separately frozen unassessed and mechanical-admission modes, each with lexical/combined arms. Falcon retains 25/40 witness lines and four complete windows; Metaflow retains 66/165 and three windows in unassessed mode. In the admission mode, Metaflow retains 48/165 and two windows, both before and after. The modes have different fixture-driven schedules and must not be pooled. Both already transmitted proof in admission mode; no historical witness improvement is claimed. Unchanged Metaflow caller bodies remain missing. All attempts, earlier development builds, failures, partial results and raw captures remain preserved.

## Tests, independent review and exact receipts

The committed implementation checkpoint `20801c2` passed **1,756 tests, zero failures and 21 existing skips**, in 141.02 seconds, versus the accepted 1,711/21 baseline. Forty-five added tests account for the increase; no existing tests were removed. The existing prompt identity assertion now expects v12. An overlapping focused selection passed 136 tests; a later compaction/decomposition selection passed 17. Targeted benchmark identity checks passed seven after qualification metadata was restored.

Exact command: `python3 /path/to/CodeTurtle/.validation/r13a/validate.py /path/to/CodeTurtle/.validation/r13a/source-20801c2 -q`, exit 0. The trusted wrapper runs the locked environment under Bubblewrap, clears the environment, removes network, mounts source and Git metadata read-only, uses fresh per-run outputs and bounds CPU, address space, descriptors and wall time. Full log: `.validation/r13a/full-20801c2.log`; exact argv receipts are `test-command-*.json`. Original evaluator records are outside the writable test mount. Tests use controlled inert repositories; external target code is never imported or executed.

New regressions cover large constructors, duplicate metadata, class declarations, changed test capture, imported constructor aliases, duplicate/inherited/decorated/metaclass/custom-new identities, stable span references, forged source/revisions, requested feedback overlap, default/local/aggregate/financial limits, concurrent reservations, compatible and unsupported directional questions, real oversized source pairs, missing authority and intentional opposing evidence. Existing cross-file processing, overload, callback, required-parameter, policy, CLI/MCP, package and source-verifier suites remain in the full regression. This is not a claim that every conceivable fixture family has fresh independent semantic annotation.

Three independent reviewers covered proof/context safety, retrieval/Graphify and evaluation/verification. They found two integration defects: re-compacting an already projected packet could raise `KeyError`, and role delivery ignored a shared body located only in a navigation result. Both were fixed and given regression tests. A legacy `None` changed-source projection and typed discovery-overflow classification were also corrected. Review rechecks found no remaining blocking issue in those inspected paths. No review claims formal verification or broad language completeness.

A first evolving-tree run had four failures; its records remain. A subsequent committed export had two failures and two setup errors because benchmark identity tests require `.git` metadata; 1,751 tests otherwise passed. The restored immutable export passed the seven affected tests and the full 1,756-test suite. Missing metadata was a qualification setup failure, never counted as a passed review. The historical skip groups remain five Docker and sixteen historical/frozen-mount cases. Final documentation-tree validation is recorded separately in the private final receipt.

Local commit inventory: `8436875` reproduction; `0a83e50` constructor query seeding; `033f89b` compact context, bounded admission and regression controls; `20801c2` real oversized-packet qualification and repeated-identity projection. Documentation checkpoint is `5ea4930`. A final routing correction classifies `semantic_proof_directional` in the investigation lane for both reservation and native gateway accounting, instead of consuming discovery capacity. Its new filled-discovery-lane regression and overlapping budget selection passed 32 tests. Independent source recheck found no further issue. The resulting complete-tree count and exact final commit are recorded in the private final qualification receipt. No push, main update or publication is part of R13A.

## Native feasibility and remaining limits

Using the pinned historical pricing table, exact serialized engineering bodies and the existing non-exact byte estimator, A combined's four observed requests reserve an estimated $0.109174 ordinary, $0.1247175 with 30-minute writes, or $0.202435 with 12-hour writes, at full output allowances. Adding the historical independent-verifier proxy gives $0.131980 / $0.149725 / $0.238450. The proxy is not a measured Click verification call. B's observed route plus the same proxy is $0.167214 / $0.1910175 / $0.310035. Native prompts, investigation turns and verification routes can differ. Advisory classification itself adds no generation call. Stage-by-stage body sizes, estimated tokens and reservations are in `.validation/r13a/financial-20801c2.json`.



| Case A combined stage | Estimated input tokens | Ordinary / 30-minute / 12-hour full-output estimate |
| --- | ---: | --- |
| Initial discovery (two requests) | 13266 | $0.0485320 / $0.0551650 / $0.0883300 |
| Follow-up discovery | 9235 | $0.0294700 / $0.0340875 / $0.0571750 |
| Investigation proof | 8586 | $0.0311720 / $0.0354650 / $0.0569300 |
| Independent verification proxy | Not measured for Click | $0.022806 / $0.0250075 / $0.036015 |
| Advisory classification | 0 | $0 / $0 / $0 |

The former $0.20 proposal is not authorized and cannot conservatively promise A through verification on these measured bodies. Current credit and entitlement are unconfirmed. A later native request must name this new reviewer and protocol, confirm funding and model access, qualify the broker, authorize an explicit ceiling and estimated-cost uncertainty, and accept partial outcomes if admission stops. No live balance lookup, credential change, paid inference, external target execution, real PR comment or R14 implementation occurred.

Limits: exact historical per-observation omission attribution is unrecoverable from missing telemetry; numeric relevance and operation completeness are not inferred from raw counts. Broad relevance ranking and witness recovery remain open. Multi-packet decomposition is deliberately narrow and opt-in, may duplicate shared metadata and may exhaust the existing call/aggregate/financial allowance. Final verification receives its existing independent evidence path, rather than a newly generalized verifier-specific packer. Native quality, exact token guarantees and production readiness are unqualified. These limitations keep the task PARTIAL at its acceptance boundary rather than silently expanding scope or weakening gates.

## Learning checkpoint

Explain the difference between authentication, operation coverage, model-visible delivery and semantic truth. A valid source hash answers where bytes came from; it does not establish reachability or compatibility authority.

1. Why can a graph index every file and still return no initializer callers? Calls may target the class node; missing or ambiguous symbol identity is separate from file indexing. The bridge preserves a navigation lead, not dispatch proof.
2. Why are packing estimates not reservations? Two workers can observe the same remaining allowance. Only the shared locked reservation owns consumption; later admission can legitimately fail.
3. Why cannot two model summaries verify a regression? Directional outcomes must resolve to original authenticated spans and satisfy existing candidate and independent-verifier contracts. Unknown dependencies, assumptions or opposing evidence retain an unresolved disposition.

Next action is owner review of the bounded engineering checkpoint and its explicit gaps. Paid evaluation and any publication require separate authorization.
