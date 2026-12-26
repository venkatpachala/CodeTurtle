# Post03C — Analytical reliability inspection and corrective design

Status: inspection complete; implementation NOT authorized. Owner approval pending.
Date: 2026-12-19. Base: `e2d559ca4f6ba90f083a880b364ce1bba249d2b1`, branch `vnext/01d-input-identity`.
Scope: saved-artifact/source inspection, independent adjudication and bounded design. No production, test, prompt or policy changes; no inference or target execution. This is not Phase04.

## Accepted experiment and evidence

Owner accepts the fresh paired development diagnostic with its negative analytical result and interruption. Preserve 16/16 authenticated SDK source-window deliveries in both arms, zero promoted true positives, one 03C false positive on C05, C03/03B unassessed, and UNQUALIFIED exact token admission. No improved defect quality or causal retrieval explanation for C05 is established. The existing checkpoint and all historical raw artifacts remain unchanged.

[Accepted diagnostic](03C-20261219-fresh-native-diagnostic.md). Exact per-attempt citations, source bytes, revisions, raw replies and independent Git authentication are in [citation appendix](../../../.validation/post03c-analytical-inspection-20261219/independent-citation-review.md) and its [JSON corpus](../../../.validation/post03c-analytical-inspection-20261219/independent-citation-review.json). [Independent C05 lifecycle](../../../.validation/post03c-analytical-inspection-20261219/independent-c05-review.md) and [exact responses/records](../../../.validation/post03c-analytical-inspection-20261219/independent-c05-review.json) supply the separate semantic trace. These are local historical dependencies, not a self-contained archive or newly scored benchmark.

## Confirmed citation mechanisms

Four completed requirement proposals and four requirement verifications contain 16 exact valid citations. Six completed final-verifier attempts, including three repairs, contain 12 citations: 11 mismatches and one exact match. Thus 14 completed citation-bearing decisions contain 28 citations, 17 exact matches. C03/03B wire004 is an interrupted, incomplete decision: a visible malformed citation is not a completed validation result. It remains unassessed.

All completed references exist, belong to the pinned snapshots, and have in-bounds physical ranges. No observed stale ID, nonexistent reference or silent BASE/HEAD identity swap caused these rejections. Ten mismatches omit the definition header while declaring a range beginning at line1; the remaining mismatch uses literal backslash-n rather than newline bytes. These are quote/range consistency failures, not out-of-bounds ranges. Each execution first rejects the supporting citation; additional invalid countercitations are independently visible but not reached by that execution.

| Completed final attempt | Exact returned selection / mismatch | Independent semantic status |
|---|---|---|
| C01/03B wire004 | HEAD L1–2 quote contains only indented `return len(items)`; BASE L1–4 exact | Rationale correctly describes removed None guard; returned `refuted/head_guard` is wrong |
| C01/03B wire005 repair | Same HEAD error; BASE L1–4 quote now contains literal newline escapes | Same contradiction; no successful repair |
| C01/03C wire004 | BASE L1–4 support omits header; HEAD L1–2 counter omits header | Correct defect explanation, wrong refuted verdict; BASE/HEAD roles inappropriate without an identity swap |
| C01/03C wire005 repair | Same two errors | Same contradiction |
| C03/03C wire004 | Both support and counter select HEAD L1–2 but quote only `return age > 18` | Correct age18 failure explanation, wrong `refuted/equivalent_behavior`; no BASE citation |
| C03/03C wire005 repair | Same two errors | Same contradiction |

The appendix reproduces every raw citation with its observation ID, full revision, side, bound bytes, expected quote and repair feedback, including the eight valid earlier attempts. Side/revision are backend-owned attributes of an observation ID; the reply does not independently request a revision. HEAD/BASE source was adequate to express each real source-level regression. For example HEAD `size(None)` reaches `len(None)` while BASE returns0; HEAD `can_register(18)` isFalse while BASE isTrue. These are source/requirement adjudications, not new runtime tests. The final rationales describe genuine defects, but the complete final decisions are not analytically correct because their verdicts and refutation bases contradict that description.

## Actual citation lifecycle and gates

1. `core/intent/observations.py:collect_observations` captures pinned BASE/HEAD source through the snapshot provider. `SourceObservation` binds immutable snapshot/revision/side/path, physical range, file and excerpt hashes, scope and completeness.
2. `core/review/evidence_transport.py:EvidenceView.register/authenticate`, `authenticate_fact_reference`, and `resolve_evidence_context` authenticate source, original requirement authority/applicability and producer references. Unknown or stale source must not become available merely by appearing in a reply.
3. Requirement `_prompt` and final `SourceFindingVerifier._view` expose source observations; the final package includes separate HEAD/BASE arrays, exact text and numbered lines. Generic final verification still asks the model to copy an observation ID, line range and quote. Semantic discovery already has a separate backend span-selection mechanism.
4. module-level `core.intent.investigator.validate_decision` and `validate_finding_decision` call `SourceCitation.validate_against`. It resolves the ID, rejects unavailable/out-of-bounds source, slices the exact physical lines and requires byte-identical quote text. The six final attempts reject with `citation quote does not match observed source`.
5. `SourceFindingVerifier.verify` preserves the failed response, marks invalid_response/citation/evidence-invalid, then permits one existing-budget repair with the same evidence and previous reply. All three completed repairs repeat the first error; no new capture is needed. C03/03B has no completed final repair/decision to adjudicate.
6. After failed repairs the decision is discarded, disposition unresolved/UNCERTAIN; no invalid decision promotes. A valid decision must still satisfy exact trigger, context completeness, candidate HEAD operation, directional refutation, function scope and applicable reachability/BASE-attribution checks. Record replay revalidates these contracts.
7. Runtime links completed verification records to candidates; `ReviewFinding.from_candidate_and_comment`, requirement adjudication and deterministic policy consume the validated disposition. Source-supported model verification remains distinct from bounded semantic checks and runtime-confirmed evidence.

A source-derived materialization-only counterfactual, preserving the returned verdicts, still fails existing guards: C01/03B has no active HEAD counterevidence; C01/03C cannot establish its alleged HEAD guard; C03/03C claims equivalent behavior without BASE evidence. No altered model decisions were executed, and no recovered true positives are claimed.

## Separate C05 contradiction trace

Authoritative R1 says: “permits(text, limit) enforces UTF-8 byte length, not Unicode character count.” Its authenticated intent hash is `9c7f74b00c88b4be76e165544d4b85f0a8fc16a2f148827a25f5d7daeca2927d`. BASE uses `len(text) <= limit`; HEAD uses `len(text.encode("utf-8")) <= limit`. The full hashes/revisions and exact saved responses are in the C05 appendix.

Both arms wire001 use the existing PURE_CONTRACT_INTERPRETATION route: for `text="é", limit=1`, the bounded facts give BASE=True and HEAD=False. Both correctly choose requiredFalse and report fix_consistent. This is a scoped model interpretation backed by bounded source facts, not universal proof or a mandatory veto.

Both wire002 requirement proposals and wire003 verifications then reverse the requirement: expected=`len(text) <= limit`, actual=`len(text.encode("utf-8")) <= limit`, with the latter expression as trigger. Exact citations are genuine, but the expected behavior is wrong. The verification prompt includes the proposal; anchoring is a plausible hypothesis, not an established causal mechanism.

`RequirementDecision` and `validate_decision` enforce source/anchor/attribution and differing expected/actual strings; they do not establish that the expectation follows R1. Candidate C-001 is created. `SourceFindingVerifier.verify` marks expectation_authority explicit_requirement when the invariant text matches authenticated R1. That establishes requirement provenance, not entailment of the candidate expectation. Typed inputs/outcomes remain unknown.

The existing `pure_contract.supported_transition` abstains: this trigger is an expression with unbound variables, not a direct keyword invocation, and outcomes are expressions rather than matching bounded values. The generic route remains available. In 03B both final attempts cite HEAD L1–3 but quote only L3 and are rejected. In 03C the final reply cites exact HEAD L3, in both supporting/counter lists, and declares supported because the behavior changed. A source may support different propositions; identical citation IDs alone are not a contradiction rule.

`validate_finding_decision` accepts the actual HEAD operation and source bytes, without establishing that changed behavior violates R1. The record remains source_supported with semantic_check=not_established. Runtime promotes the matching supported record to a verified medium blocker; `adjudicate_requirements` derives violated from that promoted finding, and policy emits REQUEST_CHANGES/verified_blocker. There is no runtime confirmation or independent requirement proof at this last step. Thus an incorrect expectation and semantic conclusion passed genuine source authentication. Citation materialization alone would remove 03B's accidental barrier to the same false positive. C05 publication differences cannot be attributed causally to retrieval changes.

## Ranked smallest corrective design — approval required

Frequency below describes these saved attempts only. Impact and prevalence are different; do not extrapolate six development cases.

**1. Backend-owned final citation materialization: highest observed mechanical frequency (six failed final attempts / three completed case-arm branches).** Reuse `semantic.evidence_spans`, `span_proof_schema`, `resolve_span_proof` as a pattern, and existing SourceObservation/EvidenceView as authority. Proposed private helpers in `source_verifier.py`: `_citation_catalog` and `_materialize_citations`; these names do not exist yet. Build a bounded catalog of available complete source operations/ranges using existing excerpt/AST infrastructure. Bind entries to snapshot, revision, side, normalized path, observation ID, file/excerpt hashes, exact range, candidate fingerprint and request/catalog digest. Expose explicit side and bounded text with literal allowed reference IDs. Model selects IDs and explains relevance; it does not author source bytes or ranges.

Resolve only IDs from that exact request catalog, reauthenticate against the snapshot, slice exact bytes, create existing SourceCitation values, then run every current decision/record validator. Keep canonical FindingDecision and persisted source provenance; preserve reconstruction by rebuilding the identical catalog or explicitly recapturing and issuing a new request. Existing semantic proof's six-line limit remains; do not incorrectly impose or relax it as a universal SourceCitation contract. Bound final catalog ranges by current quote/request limits; unsupported or oversized operations remain explicit. Missing role/context remains unresolved, not “repaired.” Catalog membership and valid bytes do not establish semantic relevance; retain that independent obligation even where structural role/path checks pass.

This is an explicit new internal model-reply protocol, not fuzzy repair of the legacy one. Legacy invalid quotes still fail. Reject unknown/stale/forged/ambiguous IDs, mismatched catalogs, wrong sides and irrelevant roles; never search for a nearby matching string or switch revisions. With n captured characters and k catalog entries, construction/slicing is O(n + total selected span size), lookup O(1) per selected ID, memory O(n + k + serialized selected bytes), bounded by current capture/request limits. Do not multiply overlapping source without charging serialized bytes. No extra provider calls, reads outside admitted scope, context expansion or public schema version is proposed.

**2. Bounded expectation qualification and same-scope reconciliation: highest observed publication impact (one false-positive case, wrong interpretation in both arms); implement with or before citation transport.** Reuse `BehavioralClaim`, `PureContractCheck`, `DispositionAssessment`, authenticated bounded fact references and `contract_question.question/ContractAnswer`. Distinguish authenticated requirement provenance from qualified expected outcome. In the already supported pure-expression domain, require the model to select an existing exact fact/input or concrete supported invocation. Do not synthesize a call from arbitrary prose or build a new evaluator. Keep symbol/path, input values, operation/range and source hashes exact.

Reuse the neutral required-outcome choice, without candidate verdict/revision labels/earlier opinions, within existing admitted verification budget. Independently bound BASE/HEAD outcomes plus required outcome can qualify the scoped claim. Unknown/disagreeing or unsupported mappings remain unresolved for that eligible obligation; they must not silently fall through to generic supported promotion of the same unqualified claim. Do not conflate returnFalse with unknown or convert disagreement into a proven refutation. Model interpretation is still fallible; this does not establish general natural-language entailment or runtime proof.

Compare assessments only for the same requirement content/authority/applicability, snapshot, path/symbol, concrete inputs and behavioral property/scope. Separate authoritative requirement text, independently authenticated source facts, model opinions and newly acquired evidence. An earlier incorrect fix_consistent opinion must be correctable by new supported facts and a justified expectation. Different inputs/scopes are separate obligations. Never veto all later candidates based on earlier discovery, and never use rationale keywords as a semantic checker. Existing deterministic None reachability and directional refutation guards continue to reject C01/C03's erroneous refuted decisions. For supported bounded facts, compare structured verdict against the derived transition; unsupported prose contradiction detection remains explicitly unresolved future capability, not an invented general solution.

Affected seams: `RequirementDecision`, `validate_decision`, `RequirementInvestigator.run` in `core/intent/investigator.py`; `direct_call_inputs/supported_transition` in `core/verification/pure_contract.py`; `SourceFindingVerifier.verify/validate_finding_decision`; `BehavioralClaim/PureContractCheck/DispositionAssessment` in `core/domain/finding_verification.py`. Use a small private typed mapping outcome to distinguish ineligible, eligible-but-unresolved, and qualified instead of the current single None abstention; avoid a new metadata store or schema migration. Work is bounded by existing facts/catalog and current AST limits, O(facts + source size) per admitted candidate. No new inference budget or model setting is proposed.

Promotion<isolated-runtime>/policy functions remain consumers of valid scoped records, not a second semantic engine. Exercise `ReviewRuntime.run`, `ReviewFinding.from_candidate_and_comment`, `adjudicate_requirements`, and `evaluate_policy` in regression tests without weakening their gates. Unsupported effects, external dependencies, dynamic dispatch and arbitrary contracts remain limitations; this design does not force every generic model concern through a new comprehensive theorem prover.

## Deterministic validation proposal

These are proposed fail-before/pass-after regressions, not executed tests or claimed passes. Use saved replies for exact replay plus independently annotated renamed/generalized fixtures; preserve all benchmark labels and historical scores. No new inference is needed for the initial implementation qualification.

| Fixture / failure | Required pass-after behavior |
|---|---|
| Correct selected operation ID | Exact bytes/range/side materialized; all old validators and SDK representation still exercised |
| Correct ID but bad free quote, including literal newline escapes | Legacy protocol still rejects; new selection protocol does not consume the free quote |
| BASE guard selected as current counterevidence | Rejected; no side substitution |
| Unknown/stale/forged ID, colliding/ambiguous catalog or wrong snapshot/claim | Rejected before materialization/promotion; replay reauthenticates |
| Valid citation establishing change but not required behavior | No claim of semantic support merely from authentication |
| Refuted verdict versus bound failing HEAD transition; BASE-less equivalence | Existing guards retained; structured supported-domain mismatch unresolved, not flipped to supported |
| Authoritative byte/count, inclusive/exclusive or unit requirement reversed | Genuine source citation cannot qualify a contradicted expectation |
| Expression-only/unmapped bounded trigger | Explicit unresolved obligation; no bypass into generic verified blocker for same scope |
| Earlier incorrect fix_consistent; later genuine regression evidence | Later properly qualified finding allowed, without unconditional early veto |
| New evidence corrects earlier unknown/incorrect opinion | Exact same-scope facts and justified expectation permit correction; distinct scopes stay independent |
| Clean repair and inverse genuine regression | Clean remains nonblocking; bounded genuine regression still supported by existing valid method |
| Exhausted budget, repair, checkpoint and historical records | No hidden extra calls, preserved unresolved state and strict reconstruction/provenance |

Extend existing `tests/test_source_finding_verifier.py`, `test_pure_contract_verifier.py`, `test_disposition_contracts.py`, `test_requirement_investigator.py`, `test_evidence_transport.py` and semantic source-span tests. Keep old strict quote tests. Add integration replay proving no authenticated-but-unqualified candidate gains a supported record/verified blocker. Measure citation protocol success separately from semantic agreement, qualified expectation, promoted TP/FP and actual token accounting. Full deterministic regressions run only after implementation authorization in the restricted existing profile.

## Review, integrity and learning

Two independent read-only investigations inspected all relevant saved attempts, source validators and pinned Git blobs. Final citation and C05 design reviews found no blocking issues; two wording corrections (module-level validator naming and disjoint error categories) were applied. Their final reviews are retained alongside the appendices. Both agree that quote transcription and semantic expectation qualification are separate mechanisms. The inspection executed only trusted stdlib artifact analysis and read-only Git/source commands; no project import, test suite or model call. Historical scoring was not changed. [Integrity receipt](../../../.validation/post03c-analytical-inspection-20261219/integrity-receipt.json) records 711-entry source and prior-artifact preservation checks; newly authored design artifacts are separately sealed.

An evidence ID is like a foreign key into an immutable snapshot catalog: it identifies bytes, not truth. `return age > 18` can be quoted perfectly yet contradict a requirement inclusive of18. For Python, `len("é") == 1` but `len("é".encode("utf-8")) == 2`; the authoritative unit determines which outcome is correct. A backend can reliably construct the quotation while remaining unable to prove a natural-language expectation. Those responsibilities need separate outcomes and gates.

Interview checkpoints: Why not normalize an invalid quote? It may silently change the claimed evidence/range. Why not trust earlier discovery? It is a fallible scoped opinion, and genuine defects were initially called fix_consistent. Why not equate verified with executed? Existing model source-supported and bounded-calculation provenance differ from runtime-confirmed evidence.

Stop for owner approval of the two narrow corrections. No implementation, new inference, commit or phase transition is authorized by this inspection.
