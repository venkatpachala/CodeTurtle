# Original Phase 07 — deterministic policy, attribution and reporting

Status: deterministic implementation, owner acceptance pending. Parent: `8d858396c73b640ec4fe802e5220caf045f05e56`. No inference, model/provider changes, retrieval-cap changes, whitelist expansion, push, consolidation update or Phase 08 implementation.

## Checkpoint and confirmed failures

Owner-accepted Phase 06 is committed atomically as `8d858396c73b640ec4fe802e5220caf045f05e56`, parent `7b766307964f35ad0260d40e5baa42f7ee8f912b`, tree `c2b49b1428b7e271c822c441a873dbdb1f206bf1`. All six approved modes/blobs, patch/proposal hashes and 762 committed projection entries were verified before staging. The index was empty before/after; all 819 starting working files were byte-preserved. Closed investigator edits remain working-tree-only. No push or consolidated branch update. Receipt: `.validation/phase07-20261220/phase06-checkpoint-receipt.json`.

Two initial tests failed for the intended reasons: a medium finding labeled verified/blocking without canonical independent evidence produced REQUEST_CHANGES; attempted execution with unknown completion produced MERGE. Source trace also confirmed failed-health precedence erased independent blockers; stored decision/approval flags were not replayed at publication; internally consistent invented source could pass a rule replay; unresolved final verification could disappear when no finding survived; reports lacked method-specific attribution/counterevidence and CLI explanation contracts.

## Smallest implementation and execution flow

Existing flow remains discovery → hypothesis investigation → qualification/reflection → SourceFindingVerifier → canonical findings → evaluate_policy → reports/publication preview. No separate decision engine or finding store.

- `core/review/contract.py`: `finding_assessment` derives disposition, attribution, requirement authority and blocking eligibility from the canonical method-specific record; `evaluate_policy` is still the single live verdict function. It retains failed/deferred/invalid/orphaned verification independently of surviving findings. Semantic disposition and process exit mapping accompany legacy MERGE/COMMENT/REQUEST_CHANGES values.
- `core/review/finding.py`, `core<isolated-runtime>/models.py`: severity does not mint a blocking flag. Result output derives finding assessments and canonical policy, normalizes legacy blocking labels, rejects duplicate published fingerprints and preserves raw historical recommendations separately. No public schema-version bump.
- `core<isolated-runtime>/review_runtime.py`: supplies canonical records/observations to policy, retains its policy inputs, admits unique publication fingerprints with truthful trace/drop counts, and preserves context health and investigation histories. Only new Phase 07 hunks enter the clean proposal.
- `core/verification/source_verifier.py`: existing validated-refutation gate can accept a same-process qualified isolated receipt, with all original candidate/snapshot/source/authority/origin checks intact. No executable whitelist or privilege changes.
- `core/review/evidence_transport.py`, `core/input/preparation.py`: stored-source and publication consumers reauthenticate observations against pinned Git through existing EvidenceView. A self-consistent hash/rule replay is not source authentication. Publication authenticates promoted proof records, so unrelated unavailable evidence cannot suppress an independently established blocker; it remains visible as incomplete work.
- `core/output/publication.py`, `core/output/terminal.py`: shared canonical Markdown joins method/strength, scoped attribution, original expectation, source revisions/citations, opposing evidence, input/outcomes, blocking rationale and unresolved/final verification. Publication replays policy and rejects inconsistent stored verdict/approval fields before choosing an event. Existing reviewed diff, reviewer identity, live HEAD+BASE, target, dry-run and idempotency guards remain.
- `cli/commands/report.py`, `cli/main.py`: offline `report`, `explain` and nonexecuting `reproduce` descriptions. Cold execution observations cannot regain proof by deserialization; they display as UNQUALIFIED recorded inputs/revisions/outcomes with exit3. Malformed artifacts cannot return the BLOCK exit code. CLI report source confirmation requires pinned-source reauthentication.
- `tests/test_policy_reporting.py`: generalized policy and real-runtime controls. Existing production/requirement tests retain defect-detection assertions while changing automatic source-only blocking expectations.

## Decision truth table

The original card specifies independent evidence and attribution, not a numerical severity table. This implementation retains the existing medium/high/critical (legacy blocking alias) impact cutoff **only after** independent evidence and introduced attribution are established. Model confidence is never a policy input.

| Validated evidence / scope | Finding classification | Policy without a stronger blocker |
|---|---|---|
| Replayed bounded source rule establishes introduced failure; no unqualified explicit requirement interpretation; medium+ | STATIC_CONFIRMED / INTRODUCED | BLOCK; REQUEST_CHANGES, even if other discovery failed |
| Same admitted isolated check: BASE meets owner-qualified expectation, HEAD violates; exact operation/scope/authority; medium+ | RUNTIME_CONFIRMED / INTRODUCED | BLOCK; REQUEST_CHANGES |
| Plain model support, heuristic, or mechanically observed transition with model-interpreted expectation | SOURCE_SUPPORTED; attribution unknown unless independently established | NEEDS_REVIEW; COMMENT; never severity-only blocking |
| Explicit requirement applies but its meaning is not independently qualified by the bounded rule | SOURCE_SUPPORTED, authority interpretation remains limited | NEEDS_REVIEW; COMMENT |
| Independently established low-severity defect | Confirmed within scope, nonblocking | COMMENT; do not silently approve |
| Qualified repair / pre-existing failure / preserved expected outcome | Scoped REFUTED; INTENDED_CHANGE / PRE_EXISTING / UNKNOWN as supported | No blocker; global health/coverage/unresolved work still govern |
| Missing context, clipping, deferred budget, invalid citation/protocol, missing final finding or duplicate identity | UNRESOLVED / DEFERRED / UNVERIFIED | NEEDS_REVIEW; no approval |
| Required execution unavailable/inconclusive/unattributed, provider/internal verification failure, failed analysis | Operationally incomplete | INCONCLUSIVE; no approval; an independent blocker still takes precedence |
| Complete inspected scope, no material unresolved work, no findings | No blockers established | NO_BLOCKERS_FOUND; legacy MERGE recommendation, no merge operation |

New report commands use exits0=NO_BLOCKERS_FOUND,1=BLOCK,2=NEEDS_REVIEW,3=INCONCLUSIVE/invalid or unqualified artifact. Existing review/job commands retain their artifact-generation exit compatibility; this task does not migrate worker scheduling or reinterpret historical process exits. Explicit approval remains a separate publication option and must pass canonical eligibility and SHA checks.

Source authenticity, relevance, expected behavior authority, observed behavior and semantic correctness remain distinct. A behavioral difference or valid citation alone cannot block. An invalid countercitation is not refutation. Static intrinsic contracts are narrow assumptions of the existing rule, not universal requirement inference. Cold receipt replay is not a reproduction attempt.

## Deterministic validation and independent review

Final exact clean projection: **1345 passed / 0 failed / 21 unchanged skips**, exit0,104.88s pytest (105.33s supervisor). Focused exact clean selection: **219 passed / 0 failed / 7 historical skips**, exit0,28.57s. There are51 new tests relative to accepted Phase06's1294-pass clean projection. Eight actual controlled pairs produced32 target observations after13 successful boundary checks per pair. The two new syntax-change controls exercise a numerical boundary and equivalent refactoring without changing the execution whitelist. These measurements qualify controlled mechanics, not native reasoning or repository-scale performance.

Full skip accounting:5 Docker cases;3 dedicated03A/03B/03C evaluation modules;6 preserved00C replay mounts;1 pre-implementation source mount;6 frozen diagnostic-input cases. Focused7skips are the latter1+6 historical cases. None is counted as executed. Six working-tree-only closed-investigator tests are excluded from the projection.

Exact reproduction entry points (existing locked environment, fresh output roots): `.venv/bin/python .validation/phase07-20261220/validate_projection.py <fresh-run-id>` for the full clean run, and `validate_focused.py` for the recorded focused run (its fixed output paths require fresh names when repeating). Saved argv/cwd/environment policy are in `r5-suite.json`, `focused-clean.json` and their scripts. The full command is the existing `.venv/bin/python -m pytest tests -q -ra -p no:cacheprovider --basetemp <fresh-root> --junitxml <receipt>` from the clean projection, with private HOME, no inherited credentials, offline package mode, disabled plugin autoload and inactive provider endpoint127.0.0.1:9. Local SDK tests inject scripted loopback services; no native model request is authorized.

Final counts/commands are sealed in `.validation/phase07-20261220/` alongside the exact clean proposal and manifest. Focused/full selections overlap and are not added together. The clean projection excludes the six closed-investigator tests, planning Markdown, validation artifacts and operational files. Historical skips retain their original reasons.

Coverage includes a scripted real SDK discovery→investigation→static verification→publication preview, independent rule support with actual INVALID_SCHEMA discovery, medium/high source-only nonblocking, full severity/health matrices, valid deferred canonical records without surviving findings, malformed report exits, stale revisions/forged decisions/duplicate publication, pinned-Git forgery, unavailable other evidence with a retained blocker, and actual isolated boundary/repair/pre-existing/preserved/refactoring observations under unchanged Phase 06 admission. The syntactically changed refactoring is `items is None` → `not (items is not None)`; its observed result is qualified only for the supplied input. Labels stay in test controls, not reviewer-facing input. Scripted HTTP responses are not native reasoning; forged/scripted receipts are not counted as actual execution.

Independent source review reproduced and prompted corrections for disappearing deferred records, invented source accepted by structural replay, duplicate trace counts, cold-report field names, stale displayed policy reasons and malformed-artifact exit1. Independent evaluation tightened the valid-deferred and actual attribution controls and distinguished identical-source preservation from genuine syntactic refactoring. Their notes are retained in local review receipts. Historical diagnostics and Sol scores are unchanged; no new native precision/recall, false-blocking rate or general program-correctness result is claimed.

## Engineering understanding and limitations

Policy is a pure projection over validated inputs: the LLM proposes allegations and impact, but backend provenance and the truth table own verification strength/blocking/verdict. The same projection drives JSON, Markdown, terminal and publication, preventing contradictory verdict adapters. Duplicate admission happens before final-kept trace accounting. Stored observations need Git reauthentication because internally consistent hashes identify bytes but do not establish their origin.

Policy validation and reporting are bounded by existing admitted records/observations; output may replay bounded AST/receipt validation and perform additional Git authentication I/O, but introduces no retrieval query, provider call or expanded context budget. Report construction is linear in records/citations apart from repeated existing per-finding validation; no repository-scale performance claim. Source-supported findings still use legacy `verification_status=verified` for compatibility while their explicit derived disposition and nonblocking status expose the weaker semantic basis.

Native analytical quality and Phase 04 precision/recall remain UNQUALIFIED. Docker is still unavailable; Bubblewrap retains Phase 06's non-hermetic OS/library identity and per-process resource-limit limitations. Cold execution records require authorized reexecution. Dynamic/private/cross-file execution remains unsupported. No production readiness follows from deterministic fixtures.

The complete coupled code/test boundary is proposed atomically so that canonical policy and publication consumers change together. It excludes working-tree-only engineering/planning notes, historical artifacts, credentials, AI files and the closed investigator. No Phase 07 commit is automatic.

Phase 08 entry: owner acceptance and separate authorization, then reuse existing workers/checkpoints for monotonic deadlines/atomic reservations, bounded queues/cancellation/cleanup, cache and persistence invalidation, and security/failure/resource probes. No new scheduler/database is justified by this task. Native analytical qualification remains a separate outstanding gate; no Phase 08 implementation has begun.


## Subsequent owner reconciliation — 2026-12-20

The medium+ cutoff above describes the originally submitted implementation and is superseded. Owner explicitly selected high/critical only; medium remains nonblocking, and the legacy blocking label cannot replace that severity requirement. The unchanged original14-member proposal remains preserved. Two original members changed for cutoff/table qualification and3 existing test dependencies were added, yielding17members/764projection entries. The fresh reconciled suite passed1346/0failures/21existing skips and was committed atomically as `678301740f8aa82277507451d13236b2068a97da`, tree `e61b0c4f833ee9149a43b0d5ff59a94dd0caff6c`. Positive independent blocker fixtures are high; default semantic medium findings are retained but do not block. No archived evaluation scores were changed. Receipt and independent reconciliation review are under `.validation/phase08-20261220/`.
