# Original 03A — change-directed context questions

Status: IMPLEMENTED and deterministically evaluated with limitations; owner implementation acceptance pending. Base `271b7cc895889c2eeededb72844de07d9cbf3fcf`, branch `vnext/01d-input-identity`. Codex, 2026-12-18. Approved scope: [original design](03A-20261218-context-selection-design.md). Qualification artifacts: `.validation/03a-implementation-20261218/`.

## Problem and source trace

The accepted pipeline computed qualified AST owners but selected the first two raw hunk names and incoming HEAD callers. Removed definitions lacked BASE selection; changed invocations lacked an outgoing contract question. A raw callee lead authenticates the call site, not the target contract. A definition-only lexical match can be an authentic lookup result without answering a caller question. Original inspection preserves five 03A workflow failures and the separate 03B line-projection failure.

## Implementation and execution flow

| File / API | Contract and execution |
|---|---|
| `core/intelligence/changes.py:compare_python`, `_calls`, `SymbolChange` | Adds BASE/HEAD end ranges and multiset-differenced syntactic call hints. Never imports source or resolves runtime targets. Nested bodies are owned separately. |
| `core/review/context_selection.py:ContextQuestion`, `plan_context_questions` | Frozen identity binds snapshot, revision, admitted unit, path, qualified owner, side, direction, evidence role and changed call span. Innermost owners use actual added/removed lines. Signature/addition/removal asks for callers; changed calls ask for callee source; other edits retain bounded generic caller context and an unresolved unsupported-rule obligation. |
| `core/input/tools.py:SnapshotBundleTools._graph_leads`, `dispatch` | Carries side/path through native requests and accounting. Seed path constrains the changed identity, not cross-file caller eligibility. |
| `core/repository_knowledge/snapshot_graph.py:SnapshotLeadRetrieval.query` | Optional `lexical_symbol` supplies a callee leaf candidate while graph queries retain qualified owner/direction. Existing four-query/20-span/16,000-character/30-second shared admission and cache remain. Disabled mode creates no graph provider. |
| `context_selection.py:retrieve_context_questions`, `_capture` | Rechecks seed, side and current call span; filters contextual leads through narrow import/local syntax; abstains for shadowed or ambiguous bindings. Outgoing graph rows must match the edited call site. One relevant syntactic witness per question is read from the snapshot and charged against the same budget, including serialized observation metadata. Canonical observation metadata reuses the existing window representation. |
| `core/agent/semantic.py:run_semantic` | Plans after existing unit admission, initializes every question, retrieves selected batches and transports observations in discovery/proof contract packets. Source windows stay auxiliary contextual leads; they do not become complete-file verification requirements. Existing explicit requirement capture remains. |
| `context_selection.py:packet_for_request`, `mark_request_delivery` | Newly selected source is retained or explicitly clipped in the persistent ledger. Compact omission metadata also consumes space and cannot evict an admitted witness. Delivery is recorded only after a successful completion boundary with matching canonical observation bodies. The evaluation separately inspects actual SDK messages. |
| `core/agent/bundle_agent.py:AgentRunResult` | Persists full question records and observation references only when present. Existing schema version remains2.6. |
| `core/review/context_health.py:context_obligations`, `replay_context_work` | Projects role obligations independently of successful low-level lookups. Checks complete question identity; role-bearing checkpoints deliberately recapture under current admission rather than trusting recorded delivery. |
| `core<isolated-runtime>/review_runtime.py:ReviewRuntime.run`, `finding_context_paths` | Shares one native retrieval facade across bundles. Recaptures question-bearing checkpoints without resetting budgets. Newly captured role windows do not widen final verification into uncharged complete BOTH-side file capture. Existing explicit requirements and verification gates remain. |

A changed `process` invocation can ask for the unchanged `normalize` function while excluding an unchanged `audit` invocation in the same owner. BASE and HEAD questions are separate even when their source text matches. A qualified `Packet.Encoder.encode` seed is distinct from another `encode`; cross-file callers remain eligible. The syntax filters only reject irrelevant candidates; they do not manufacture missing Graphify edges or establish runtime dispatch.

## Outcomes that remain distinct

1. Lookup success: the bounded backend returned usable hits.
2. Relevant witness: pinned source is syntactically related to the requested role.
3. Fulfilled role: the selected witness reaches the intended completion packet with canonical references.
4. Sufficient analytical context: unestablished by this mechanism.
5. Verified semantic correctness: not established; existing independent verification and promotion still apply.

Unsupported rules, dynamic targets, uncertain aliases/shadowing and unavailable identities remain unresolved. Missing edges never prove absence or irrelevance. A source window is truthfully `truncated` at file scope even when it contains the complete selected syntactic witness.

## Validation and evaluation

All execution uses the existing read-only Bubblewrap qualification profile, cleared credentials, private network namespace and local fake SDK endpoint, frozen offline dependency environment and bounded supervisor. Synthetic target modules are committed inert text and never imported/executed. No model inference, upstream extraction, dependency/model installation, external transmission or Git mutation.

Trusted command pattern:

```text
/usr/bin/python3 -I -S -B .validation/03a-implementation-20261218/validate.py <unique-label> <pytest-selection>
```

`red`: five intended 03A failures, two controls passed. `workflow-v2`:70passed/two strict expected failures preserving03B. `questions-v5`:13passed including real native proof callback with EvidenceView. `regressions-v2`:83passed/two expected03B failures, child0. Failed setup (nonexistent selected test path), initial workflow, proof fixture and earlier full-suite attempts are retained; they are not silently retried or removed. Final source and evaluation receipts follow below. Qualification crossed into2026-12-19UTC; the task/run identifier retains its original20261218 date.

Historical six-case replay explicitly projects the pre03A structural input shape before selection so archived replies are never treated as responses to changed requests. That control checks frozen requests, results and diagnostic off/on/failing noninterference; it is not an evaluation of new03A quality. New03A requests are measured independently. The historical negative result remains zero of three defects promoted.

## Independent review

Read-only implementation review identified and corrected module/local/enclosing import shadowing, uncharged omission metadata, proof admission ordering, accidental complete-file requirements from windows, canonical observation metadata collisions, generic-context loss and uncharged verifier expansion. Source review receipts and exact hashes are retained separately. Independently authored fixtures/gold/leads are frozen before treatment. A separate evaluation auditor checks protocol, denominators, SDK retention and source identities.

## Limits and learning checkpoint

The AST is a syntax tree: it can locate the owner of a changed line and identify a changed call expression without knowing the runtime callee. Imports offer narrow candidate relevance, but monkey patching, decorators, inheritance, re-exports, dynamic receivers and flow-sensitive binding remain outside the qualified domain. Conservative shadowing checks can abstain on legitimate calls. Multiset call comparison does not establish behavior or precise correspondence of repeated/moved sites. One witness per role is a bounded sample, not all callers/tests.

The disabled lexical route previously lacked the facade's four-query ceiling. Adding role capture to that ceiling can starve later questions; this is explicitly measured rather than hidden by increasing limits. Checkpoint recapture can repeat discovery/proof calls and consume current review budgets. Deadlines are checked between bounded operations and inside relevance loops; existing Git subprocess timeouts remain, without hard in-flight cancellation.

Characters, UTF-8 bytes, fake SDK usage counters and process RSS are different quantities. Actual token consumption is unknown; original03C must add real token admission. General mandatory-first packing, broad serialized deduplication and historical240/300/420-character projection fixes remain03B/03C. Graphify is optional/default-off; pins and Phase02 failed gates remain. Docker, lock/platform and local historical-artifact dependencies remain unqualified. No defect-recall, general completeness or production-readiness improvement is claimed.

Interview questions: Why bind a question to both side and qualified owner? To prevent a HEAD or coincidental leaf-name hit answering a BASE contract question. Why separate role fulfillment from lookup? A definition match is not caller source, and retrieved source can disappear during packing. Why recapture checkpoints? A checksum authenticates saved bytes, not current admitted work or delivery.

## Acceptance boundary

No automatic commit or next-task transition. Stop at original03A owner acceptance; do not start03B/03C.

## Final qualification receipt

`sealed-final`:1,089collected,1,082passed,zero failures/errors,five existingDocker skips,two strict expected03B failures,child0. Exact command: `validate.py sealed-final tests --ignore=tests/test_03a_evaluation.py` under the trusted invocation above. Dedicated evaluation module is intentionally excluded because its frozen mounts and source selection are separate. Final production bytes match this705-entry projection. A subsequent test-only strengthening replaced the injected proof callback with the actual normal SDK/fakeHTTP path: `validate.py final-sdk-proof tests/test_context_questions.py`,17passed/zero failures/skips,child0, retaining both SDK requests. Its705-entry projection is current. Two test-only differences exist against the full-suite projection: that strengthened proof test and the subsequently finalized dedicated evaluator module (explicitly excluded from that suite). Only the proof-test change differs from the frozen evaluation projection. No production changes followed the freeze.

Frozen evaluator commands, all exits0:

```text
/usr/bin/python3 -I -S -B .validation/03a-implementation-20261218/evaluate_supervisor.py freeze
/usr/bin/python3 -I -S -B .validation/03a-implementation-20261218/evaluate_supervisor.py execute
/usr/bin/python3 -I -S -B .validation/03a-implementation-20261218/aggregate_evaluation.py
```

ProtocolSHA256 `e8aae71987ea35c3acf8cce306c645387a856d9ed8aace8fdaf212e0d4ad31c0`;9independently annotated synthetic BASE/HEAD pairs,18trees,48side-files,19required-role labels,16supported witnesses,three unsupported/ambiguous role labels and nine excluded wrong-role candidates. Gold, lead and source membership hashes remain unchanged. The actual accepted701-entry source is selected before any application import in separate legacy processes; all four arms have identical snapshot IDs per case. Four arms×nine executions allpassed/zero failures/skips. These are deterministic transport runs, not inference or extraction quality tests.

| Arm | Relevant witnesses retrieved /16 | Retained in actual SDK /16 | Role-linked SDK witnesses /16 | Lookup samples | Median /p95 ms | Process high-water KiB | Message characters |
|---|---:|---:|---:|---:|---:|---:|---:|
| Accepted plain lexical, no facade ceiling |6|6|0 (no role records)|11|33.81 /75.80|86,476|38,563|
| Accepted selection with matched facade |7|6|0 (no role records)|11|59.34 /200.97|87,368|41,613|
| New graph-disabled lexical |10|10|10|16|56.69 /105.49|87,552|51,150|
| New manual graph-lead plus lexical control |10|7|7|16|30.39 /135.34|88,256|48,415|

P95 uses nearest rank across all observed lookup samples. Each arm has ten SDK requests; schema characters total47,926. These fixtures are ASCII, so message UTF-8 bytes equal message characters. Context-stage wall sums were1.928/1.899/2.585/2.448seconds respectively; full isolated arm wall times11.927/8.529/10.419/9.249seconds include pytest startup/fixtures. Snapshot reads22/46/113/100 and bytes2,193/4,508/13,188/11,612 respectively. RSS is cumulative high-water of each arm's pytest process, not independent per-case memory. Actual tokens are unknown; scripted usage counters are ignored. Raw SDK JSON, schema/options, read timings and physical budgets are retained per case.

No wrong-side or wrong-role observations were delivered by the new role packets. Their side-bound duplicate-span count iszero; accepted and matchedbaseline requests each have three duplicate-span instances. New lexical packets repeat763identical-text characters across separate BASE/HEAD identities; this is reported, not deduplicated across source sides. Manual-control packets repeatzero; baselines repeat163. Lookup spans not covering gold are18/17/16/13; SDKcontext spans not covering gold18/17/0/0. These are bounded annotation-relative counts, not claims that every other span is globally irrelevant. Baselines have no role records, so zero role-error counters do not establish role correctness.

### Individual failures, unsupported cases and starvation

- Aliased unchanged caller: graph-disabled lexical lookup omits the aliased import/call spelling, leaving both signature roles unresolved. The manual directional lead retrieves that caller but BASEcapture isdeferred after graph+lexical costs. No custom resolver was added.
- Removed BASE definition: newselection retrieves and retains its unchanged caller; both oldbaseline arms miss it.
- Nested owner: newlexical retains BASE andHEAD callers; manualcontrol retains HEAD and defers BASEcapture.
- Edited outgoing boundary: newlexical retains both target contracts and excludes unchanged audit helper; manualcontrol retainsHEAD and defersBASE. Legacy has one coincidental matching witness, without role-directed target capture.
- Ambiguous receiver: both sides explicitlyambiguous; no witness or dependency-absence claim.
- Dynamic lookup: frozen expected `none/unsupported_change_context` role has no exact schema match. Actualplanner emits two BASE/HEADcallee-contract questions with `<dynamic>`, both explicitlyunresolved. Preserve the unmatched expectedrole and two unmatched actualquestions; do not relabel the frozen denominator or claim19/19strict role-schema alignment. Other18expectedroles match. Each newarm records21actualquestions:18matched plus two dynamic questions and one additional BASE `token.strip` callee question from the removed function, conservativelyambiguous because `token` is a parameter. These three extraactualquestions remain outside the fixed19label score. This is an accounting-label mismatch, not successful semantic resolution.
- Six-role pressure: oldplain andmatched selection retain three HEADwitnesses. Newlexical spends four admissions on alphaHEAD/BASE lookup+capture, retains2/6 and defers fourbeta/gamma roles. It loses two previously retained HEADwitnesses while adding oneBASE witness, net3→2; manualcontrol retains1/6. This is a measured graph-disabled regression caused by comparison/capture priorities under the fixed ceiling, not evidence that the ceiling alone caused all loss. No budgets were increased.
- Long contract: matchedbaseline retrieves a full canonical witness but drops its required suffix in SDK projection; newlexical retains both full role witnesses. Original03B general packing-loss reproducers remain strict expected failures.
- Added counterpart: newselection retains the unchanged HEADcaller.

All actual planned questions retain an outcome, including deferred/unsupported work. Strict schema alignment is18/19 against frozen role labels; actual dynamic records remain separate. Supported success paths reach actual discoverySDK and the separate proofSDK test, but retrieval coverage is not complete. Manualcontrol is not aGraphify accuracy measurement and is worse than newlexical finalretention under these budgets. These trade-offs require owner acceptance; there is no claim that allqualification criteria or every relationship case succeeded.

Independent source and evaluation review receipts, source manifests, artifact integrity and preservation results reside beside `evaluation-summary.json`. No checkpoint proposal or commit is authorized by this task.

Integrity preflight initially rejected an incorrectly narrow expected test-only delta; the preserved `integrity-attempt-1.json` identifies both evaluator finalization and SDK proof strengthening. Current source verification uses the final SDK-focused projection and separately verifies frozen evaluator/protocol hashes. No production or historical artifact mismatch occurred.

Final independent evaluation reconciliation: the separate auditor re-parsed actual SDK PACKAGE bodies across all36runs and independently recovered retained counts6/6/10/7, with unchanged raw counts6/7/10/10, equal snapshots and protected freeze hashes. Fixed19roles/16witnesses and21actual questions/18matched/one unmatched expected/three extra actual questions per newarm reconcile. Audit found an auxiliary metric defect: `required_text_anywhere_in_messages` compares literal multiline source against JSON-escaped message text, producing false negatives. Preserve that raw field and frozen scorer; it is not used for retrieval/retention totals, decisions or claims. Canonical parsed-packet scoring is the reported metric. See `evaluation-audit-final.md` and `implementation-review-final.md` with reviewed hashes.

Final integrity revalidates705current source entries, eight reviewed production members, unchanged accepted HEAD/branch and emptyindex;24,581entries across five historical manifests remain exact. `implementation-members.json` lists17implementation/test/document members with exact hashes; this is an inventory, not checkpoint authorization. `final-integrity.json` and `seal-receipt.json` bind the local handoff artifacts. No staging, commit or push occurred.
