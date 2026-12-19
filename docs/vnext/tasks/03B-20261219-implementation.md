# Original 03B — source-preserving mandatory-first packing

Status: IMPLEMENTED and deterministically qualified with documented limitations; owner acceptance pending. Author: Codex,2026-12-19. Approved scope: [packing design](03B-20261219-packing-design.md). Run `.validation/03b-implementation-20261219/`. Implementation parent `bec67afd9e949498feec1bef718a6e2e70876764`.

## Authorized 03A checkpoint

The exact approved20-member proposal was revalidated before staging: saved bytes/modes/Git blobs,705accepted source entries in the prospective tree,1464disclosed dependencies, expected parent/branch and emptyindex. Commit `bec67afd9e949498feec1bef718a6e2e70876764` has parent `271b7cc895889c2eeededb72844de07d9cbf3fcf` and approved tree `4b24d2ab4127db4355a33135593766e53ac1b50f`. Exact committed membership/content and all705source entries verify; the index is empty. The approved acceptance STATE was committed from saved bytes; newer03B lifecycle STATE and every existing working-tree file were preserved. No push. Receipt: `checkpoint-receipt.json`. That commit does not accept03B or erase03A's limitations.

## Previous and corrected flow

Previously, lexical and graph matches silently projected source lines to240characters. Canonical observations could contain the complete text while the model saw only the preview. Proof anchors excluded lines longer than300characters, with neighboring spans bounded to3lines/420characters. Optional examples/tests/structural rows were serialized before required03A observations used the remaining prompt space. Recording a capture was therefore insufficient to establish delivery.

The corrected path reuses immutable Git source, AST ranges, canonical observations, question roles and existing health:

1. `SnapshotImpactIndex._search` and `SnapshotLeadRetrieval.query` label matches as previews and record preview truncation. Plain lexical results report actual projection loss; canonical observations remain distinct. Retrieval order, query limits, pins and graph edge semantics do not change.
2. `capture_excerpt` retains existing complete-file/function behavior when it fits. Otherwise `source_fragments` selects bounded whole statement windows from the requested scope, prioritizing the anchor. Native `SnapshotBundleTools._read_source` authenticates each fragment, charges shared span/serialized-metadata admission and preserves individual physical ranges. A disjoint result has no invented contiguous start/end envelope.
3. `evidence_spans` builds a catalog of complete parsed statement envelopes from contiguous captured runs. Long physical lines are eligible; up-to-six-line operations are eligible when captured and within the unchanged packet limit. A longer operation is not offered as a misleading whole-operation proof citation. The existing six-line `SourceRange` and all transition/promotion checks remain.
4. `run_semantic` constructs its stage package, then calls `pack_request_context`. Applicable original requirements, selected units/hypothesis, source spans, authenticated evidence context and relevant selected-owner structural changes remain atomic. Required role observations precede optional examples, tests and other structural rows. The final prompt is measured exactly before `_complete`.
5. Omitted identities and reasons persist in `AgentRunResult.context_packing`; the packet contains a fixed-size omission summary. Existing `record_context`/health receives actual clipping or mandatory overflow. Role delivery still requires canonical observation bodies at the successful completion boundary. Actual SDK tests independently verify transport.

## Exact affected APIs

| Path | Changes |
|---|---|
| `core/input/excerpts.py:SourceExcerpt`, `operation_ranges`, `source_fragments`, `capture_excerpt` | Physical AST operation ranges and bounded source windows; existing complete-scope contracts preserved. |
| `core/input/tools.py:SnapshotBundleTools._read_source` | Per-window observations/ranges, aggregate source and numbered limits, global fragment admission and explicit omitted-fragment status. |
| `core/input/impact.py:SnapshotImpactIndex._search` | `preview_only`/`preview_truncated`, truthful plain-result truncation. |
| `core/repository_knowledge/snapshot_graph.py:SnapshotLeadRetrieval.query` | Preview flags beside unchanged canonical window observations and relationships. |
| `core/review/context_selection.py:pack_request_context` | Stage-specific mandatory-first admission, exact JSON prompt measurement, canonical side/ref checks, bounded omission summary/full external ledger. Existing03A `packet_for_request` remains for pinned historical controls. |
| `core/agent/semantic.py:evidence_spans`, `run_semantic` | Complete-operation catalog, full test/structural inputs instead of silent fixed-count projection, dry-run batch shrinking, final discovery/proof/repair packet admission. |
| `core/agent/bundle_agent.py:AgentRunResult` | Optional packing ledger serialized alongside existing question records; schema remains2.6. |
| Tests | `test_03b_packing.py`, dedicated `test_03b_packing_evaluation.py`, removal of only two xfail markers from `test_03a_context_selection.py`, disclosed accepted-protocol replay in `test_00c_diagnostic_replay.py`. |

No source-verifier, transition validator, promotion or publication implementation changed. No gateway/provider model, context/output option, dependency, extraction or retrieval scheduling change.

## AST selection and fragment authentication

For example:

```python
def convert(value):
    return "a very long literal ..." + expected_suffix
```

The entire physical return line can now be a proof candidate even when longer than300characters. For a multiline `return (...)`, AST `lineno/end_lineno` supplies the physical envelope; a six-line operation is retained whole, rather than shortened to420characters. AST parsing identifies syntax, not runtime behavior. Dedenting a captured body is only for parsing; emitted text and hashes always use original lines.

Large functions split at statement boundaries. Each observation binds snapshot, BASE/HEAD side, revision, repository-relative path, exact range, full-file hash and excerpt hash. Windows are `truncated` at requested file/function scope, even when one statement is intact. Disjoint ranges are never concatenated under a fictitious contiguous citation. The response lists `source_ranges`; its overall `start_line/end_line` are null for fragmented captures. `evidence_spans` partitions numbered lines into contiguous runs before parsing.

All fragments from one native read share the original4,000raw-character/100line envelope. Their numbered text shares5,000characters. Each admitted fragment plus serialized metadata consumes the existing20span/16,000character facade allowance. Splitting does not reserve extra query admissions or grant a fresh allowance per fragment. Budgetless injected adapters cannot grant unadmitted fragments. Oversized indivisible operations stay omitted/partial; no line slicing can make them complete. A partial operation cannot fulfill a requested whole-function role.

The packer reauthenticates supplied observations through `EvidenceView` and compares them with backend-owned canonical records, full question identity, side/revision and exact required refs. A valid BASE observation cannot fulfill a HEAD question. Forged text, stale revisions, erased required refs/bodies and foreign question identities are rejected. This authenticates source and delivery, not semantic correctness.

## Packing algorithm and character accounting

`pack_request_context(package, *, instruction, tools=None, stage='semantic_discovery', limit=22000)` is specific to existing semantic packages, not a generic retrieval framework.

- Copy the package; reserve the instruction/separator, required base and fixed omission summary.
- Keep only structural rows matching active qualified question owners in the mandatory base. Other same-file owners cannot displace required source.
- Authenticate and admit required question packets in existing order, reusing canonical observation IDs within the request.
- Attempt optional rows in stable existing field order. Every admission measures `len(instruction + '\nPACKAGE\n' + json.dumps(candidate))`, including escaping, Unicode representation, separators, metadata and summary. There is no characters-per-token conversion.
- Record every rejected row's field/index/hash and available source/question identity in the existing run ledger. A fixed packet summary points to that ledger; it cannot grow with omission count. Prior omissions survive proof-repair repacking.
- A mandatory base that cannot fit raises a truthful budget failure before calling the SDK. A discovery dry run can shrink the existing two-unit batch without mutating role outcomes or spending a model call; actual calls still consume existing step/shared admission. One hypothesis still needs coherent BASE/HEAD proof in one packet; no multi-call proof protocol is introduced.

The22,000character semantic prompt bound is unchanged. The16,000evidence-context,24,000final-verification and model context/output settings are unchanged. SDK request JSON includes schema/options and JSON escaping of the prompt itself; those payload bytes are recorded separately. The semantic bound is the existing prompt-character bound, not a newly invented full-payload or tokenizer limit. Model chat-template/schema overhead and actual tokenizer admission remain03C.

## Complexity and performance limits

For N AST nodes and R statement envelopes, selection parses/walks in O(N), sorts O(R log R), and checks overlap against at most100selected lines (and at most20globally admitted windows). Constructed source text is bounded by capture limits; nested candidate ranges can still add traversal/slice work. Python parser/AST cost remains proportional to the bounded input and is not a hard in-flight cancellation guarantee.

For M candidate packet rows and prompt bound B, the current small packer deep-copies and serializes bounded candidates repeatedly: O(M*B) admission work plus the initial input copy, row hashing and source authentication. Peak packet scratch is O(B); external omission records and original supplied data add O(M+input-size) storage. Source authentication rereads selected pinned files and can dominate local work. This favors a simple auditable implementation over a token-admission/rank/dedup subsystem. Large atomic mandatory packets can still fail; optional omissions conservatively remain visible in health.

## Deterministic validation and failure history

All application execution uses the existing Bubblewrap read-only/offline profile, cleared credentials, private namespace/fakeHTTP SDK, locked installed environment and absolute supervisor limits. Synthetic target code is read/parsed only, never imported or executed. No inference, install, new extraction or external source transmission.

Trusted command pattern:

```text
/usr/bin/python3 -I -S -B .validation/03b-implementation-20261219/validate.py <unique-label> <pytest-selection>
```

- `red`:three approved new03B probes fail for the intended reasons,0errors.
- `initial`:57pass; two strict XPASS results demonstrate the preserved03B assertions now pass. Only their xfail markers were then removed.
- `focused`:118pass. `focused-v2`:70pass. `packing-v3`:66pass, including exact-fit/one-character overflow, Unicode/JSON escaping, aggregate source/line/span budgets, oversized expressions, forged/stale/canonical wrong-side refs, metadata saturation, structural/test omissions, omitted repair preservation and truthful pre-SDK overflow.
- Initial `full` was interrupted by T3 restart before a receipt. No pytest/bwrap process remained before resuming. Zero-byte v2 evaluation freeze and v1 refinement snapshots were preserved; fresh v3 protocol created before treatment.
- `full-v2`:1093pass/five archived-protocol comparison failures/five existingDocker skips. `replay-current` initially had a local Python import-shadowing test-harness error; corrected without production changes. `replay-current-v2`:26pass, including all six exact historical replay cases and new current03B SDK diagnostic off/on/failing-recorder equality.

Historical replay explicitly loads accepted03A semantic packing and lexical preview code from the pinned read-only705entry projection, plus its previously disclosed pre03A structural protocol. It never reuses archived answers for changed03B requests. Original diagnostic results and raw exchanges remain unchanged; current03B requests have separate scripted transport tests. This is not a fresh quality experiment. Final full results follow in the closure receipt.

## Fixed-capture packing-only evaluation

V3 protocol SHA256 `91537fdfffc7fbcee89df3284e26c422cb3004f7ad936eb75d54a7d2d07e9554`;707entry treatment source freeze SHA256 `b523dcfc8a43cbad45338c39be316d632da41052cda4f616d5a6e15bc3a781a8`. All72executions passed (36per accepted/new arm), no failures/skips. Each source-mode/profile retains the frozen9cases/19role-label/16witness denominator. Questions, captures, source eligibility and original selected-unit groups are identical; the provider exposes only pinned authentication reads, with no search/index/role-capture API. The old705entry implementation is selected before imports in its separate process. No raw historical scorer or labels were modified.

| Fixed source mode / profile | Available admitted captures /16 | Accepted03A SDK retained /16 | New03B SDK retained /16 |
|---|---:|---:|---:|
| Lexical / natural |10|10|10|
| Manual graph-lead / natural |7|7|7|
| Lexical / optional pressure |10|5|10|
| Manual graph-lead / optional pressure |7|6|7|

Pressure adds optional filler to a20,000character empty-role base while retaining the existing22,000prompt bound and identical captures. A fitting admitted witness reaches actual SDK messages; merely recording its omission is not the success gate. All new-arm available witnesses survive in both profiles. Zero wrong-side/wrong-role observations or duplicate side-bound span instances were recorded in these counterfactual requests.

The fixed denominator is still16, not10or7. Natural coverage did not increase. The manual control's three03A role-capture deferrals remain absent, and the six-role case still has only2/6lexical or1/6manual admitted captures. Original3/6→2/6lexical starvation,18/19strict role alignment and21actual questions remain unchanged. Packing did not repair retrieval/capture admission. The separate original preview regressions now pass; this counterfactual does not pretend to rehydrate unadmitted legacy windows.

Authentication reads per9case profile increase26→36lexical and23→30manual. Natural message characters increase51,150→51,860lexical and48,415→49,125manual; pressure messages decrease213,935→138,346 and214,716→134,688 through optional omission. These ASCII fixture byte counts equal message characters; full serialized SDK payload/schema sizes are retained separately. Each group has10SDKrequests and47,926schema characters.

SDK latency median/p95ms (10samples/group) accepted→new: naturallexical13.55/384.32→11.49/407.94; pressurelexical11.41/14.82→11.80/15.51; naturalmanual11.46/19.70→12.05/17.62; pressuremanual13.35/17.15→11.58/18.77. Process cumulative high-water RSS90,924KiB accepted and90,728KiB new, not independent per-case memory peaks. These small fake-server timings are development observations, not production performance evidence. Actual tokens remain unknown; fake usage counters are excluded. Independent audit also found that accepted03A pressure packing rewrites four of five pre-existing capture-deferral rows to clipped request-omission statuses. Loss attribution uses immutable pre-packing capture records, not those overwritten baseline presentation statuses; new03B preserves the deferrals in both profiles.

Exact evaluator commands and expanded isolation arguments are retained in `evaluation-execution-notes.md` and per-arm `command.json`. `evaluate_packing_v3.py freeze-source`, `execute`, then `aggregate_packing_v3.py` ran through the trusted stdlib supervisor. Historical v1/v2 and interrupted files are not reused or overwritten.

## Independent review and learning checkpoint

Read-only source review found and verified corrections for fictitious fragment envelopes, fragment global admission, canonical wrong-side/ref erasure, unrelated mandatory structural rows, obsolete clipping flags, mandatory overflow classification and repair omission preservation. Final source hashes and review are saved separately. A separate evaluation author froze the counterfactual; the independent final audit verified all72executions,80actualSDKrequests and62authenticated delivered observation instances, exact source identities and reported arithmetic. Source review and evaluation audit are clear with the stated limitations.

Interview questions:

- Why is an AST statement range better than a300character cutoff? It preserves a complete syntactic operation and its physical provenance, while still abstaining outside source/citation budgets.
- Why measure serialized JSON rather than raw source lengths? Quotes, newlines and Unicode escape during packing; metadata and the omission summary consume the same prompt bound.
- Why can't retained source establish correctness? Authentication says which bytes were delivered; relevance, sufficient analytical context and verified semantic behavior require separate evidence and existing safeguards.

## Acceptance boundary

No03Bcommit or03Cimplementation. Stop for owner acceptance with all retrieval, graph/dynamic/repeated-site, token, environment/Docker/platform/lock and local historical-artifact limitations preserved. No improved defect recall, complete retrieval coverage, production readiness or all-previous-gates-passed claim.

## Final validation and handoff receipt

`validate.py sealed-final tests --ignore=tests/test_03a_evaluation.py --ignore=tests/test_03b_packing_evaluation.py`:1,109collected/1,104passed/zero failures/errors/five existingDocker skips,child0,97.58supervisorseconds. Both original strict03Bxfails are now genuine passing regressions with their assertions unchanged. Dedicated03A/03Bevaluation modules require their frozen mounts and are explicitly excluded from this main suite; new03Bcounterfactual has72/72passes separately. All707current source entries match the final full-suite projection. Sevenproduction files match frozen treatment/source-review bytes; only the historical replay test differs from the707entry evaluation freeze, through its disclosed local import-shadowing correction. No production change followed the evaluation freeze.

Current03B SDK diagnostics compare exact off/record/failing-recorder payloads and question ledgers. Historical six-case replay preserves its accepted protocol/archived responses and original negativequality result; it does not measure current03Bquality. Checkpoint reconstruction, authentication, authority, transition validation, promotion and publication regression suites pass unchanged. No extra CI-platform/Docker qualification is claimed.

Exact implementation inventory, current/accepted source hashes, independent source/evaluation reviews, all failed/interrupted attempts and a complete artifact seal are under the run directory. `final-integrity.json` records the authorized03Acommit/tree/member/source verification, current707entry projection and immutable history. `implementation-members.json` is an uncommitted implementation inventory, not a new checkpoint proposal or authorization. STATE/LLD/ROADMAP are updated; new03B remains uncommitted.

Final handoff reconciliation confirms the20member03Acheckpoint/705accepted source entries, current707entry full-suite projection, seven reviewed/evaluated production members,72raw counterfactual executions and80SDKrequests. The completed inventory contains16members (7production,4tests,5engineering/design documents), derived from actual scoped changes; it is not checkpoint authorization. Primary preservation verification checks40,394entries across eight historical manifests. Independent final audit is clear; its requested stale STATE header/table cleanup is complete. Final integrity and artifact seals preserve the exact document/source hashes and all interrupted/failed attempts.
