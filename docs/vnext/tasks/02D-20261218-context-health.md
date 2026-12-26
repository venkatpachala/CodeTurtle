# Task 02D — required context and analytical coverage

Status: IMPLEMENTED with deterministic qualification and independent reviews; Phase02 closure awaits owner acceptance.
Base: `1227cd7a425ca080ad02ea5cbd8c1a52c3c6afa1`, branch `vnext/01d-input-identity`, 2026-12-18. Accepted uncommitted 02B/02C source is additionally bound by `.validation/02bcd-20261218/artifact-manifest.json`. Current run: `.validation/02d-20261218/`.

## Problem and source trace

`ReviewRuntime.run` intentionally sets the legacy graph client to `None` for snapshots. Its old health condition nevertheless treated that value as degraded graph context and forced multi-Python-file reviews partial. Conversely, declared structural, tool and contract-evidence gaps were appended after health selection and could leave health completed. Three isolated regressions reproduce both directions, including a single-file case with an available graph and missing contract evidence.

The owner accepted the prior integration and its 1,025 passing tests, zero failures and five existing Docker skips. Before changes, both 699-entry source projections, all 28 accepted members and 15,696 artifacts matched their sealed hashes. The exact proposed checkpoint has those 28 members, parent `1227cd7a425ca080ad02ea5cbd8c1a52c3c6afa1`, current branch and proposed message `Integrate optional snapshot-bound Graphify contextual leads`. Every approved blob is saved under `.validation/02d-20261218/checkpoint-content/`; the reviewed STATE bytes are separate from the current lifecycle update. No staging or commit is authorized or performed.

## Design

Use existing `ReviewHealth`, `StageOutcome`, `ReviewCoverage`, `unresolved` and result provenance. Keep schema 2.6 and the deterministic policy unchanged. A small projection records six outcomes: satisfied, unavailable, ambiguous, clipped, deferred and unresolved. These describe bounded requests or existing unit/requirement assessments. They do not describe comprehensive dependency coverage.

A lexical lookup returning an admitted witness can fulfill a bounded context request despite an unavailable, stale or conflicting optional graph. The graph status remains diagnostic. An empty lookup does not fulfill a request for caller/test/contract evidence, and cannot establish absence. Clipping and failed admission remain unresolved even if some useful witnesses were returned. Exact source windows authenticate bytes and location; their declared window scope is not mistaken for a complete semantic contract.

The projection also accounts for existing inspection omissions/unknown units, producer-declared missing contract evidence, structural gaps and requirement work. A non-satisfied obligation adds existing unresolved metadata and degrades completed health to partial; failed/skipped health is preserved. A satisfied obligation never upgrades existing health or mints verification provenance.

## Implementation

- `core/review/context_health.py`: bounded-request classification, snapshot/side/revision binding, required-context projection and existing-health reduction.
- `core/input/tools.py`: backend accounting around actual snapshot source, graph/lexical and callee-contract requests, including requests outside agent tool-call logs.
- `core/input/impact.py`: deduplicated lexical query outcomes, retaining existing responses and retrieval limits.
- `core/repository_knowledge/snapshot_graph.py`: outcomes alongside the existing shared-budget cache/trace. Repeated cached queries do not reserve more work or erase omissions.
- `core/agent/semantic.py`: record the existing caller packaging cap when more than three matches are returned; prompt content is unchanged.
- `core/agent/bundle_agent.py`: account for required evidence requests skipped at the existing 12-call cap or unavailable because a hypothesis has no symbol.
- `core<isolated-runtime>/review_runtime.py`: remove blanket graph-presence health proxy; persist producer context records and project actual obligations before existing policy.
- `tests/test_context_health.py`: fail-before/pass-after regressions and generalized negative/positive cases.

The provider stays optional and disabled by default. No extraction, graph resolver, dependency, model setting, prompt redesign, verification, promotion or publication policy changes. Accounting reads existing results; it does not execute target code or add retrieval beyond the existing admission limits. Snapshot-specific rows bind side and revision; comparison rows bind both BASE and HEAD.

On checkpoint resume, binding and shape validation rejects malformed/stale records. Supported source/lookups are replayed through the existing snapshot tools; successful persisted statuses are not accepted as work attestation. Incomplete/non-replayable records and complex semantic seed selections use normal bundle recapture. This can reduce checkpoint reuse; it does not change normal retrieval budgets or grant a cached relationship semantic authority.

For example, a signature review requests callers while Graphify is missing. The existing lexical search returns pinned source matches, so the bounded lookup is recorded satisfied with the graph failure retained diagnostically. If the producer also reports “dynamic caller contract unresolved”, that is a separate required obligation: health remains partial and existing policy cannot approve. A definition match alone never resolves that analytical gap.

## Tests and evaluation

All project tests use the established read-only source/dependency Bubblewrap profile, private scratch/fixture loopback, no host credentials or external network, frozen existing environment and bounded supervisor. Scripts on the host use trusted Python standard-library orchestration only. Test fixtures can run only within that restricted profile; no production target execution or fresh inference.

Exact commands (trusted host supervisors; each writes its expanded sandbox argv, source manifest, terminal log and JUnit):

```text
/usr/bin/python3 -I -S -B .validation/02d-20261218/validate.py red-confirmed tests/test_context_health.py
/usr/bin/python3 -I -S -B .validation/02d-20261218/validate.py focused-final tests/test_context_health.py tests/test_snapshot_graphify.py tests/test_review_resume.py tests/test_evidence_transport.py tests/test_00c_diagnostic_replay.py tests/test_semantic_review.py tests/test_qualification_reliability.py tests/test_requirement_first_runtime.py
/usr/bin/python3 -I -S -B .validation/02d-20261218/validate.py full-final tests
```

Final full run: **1,063 collected, 1,058 passed, zero failures/errors, five existing Docker skips; child exit 0**, 84.80s pytest /85.345s supervisor. All33 new context-health cases passed. The final source projection is checked against current implementation bytes in the integrity receipt. Focused-final passed253tests/zero failures/errors/skips, exit0 (before the final two resume cases; both are included in the passing final full suite). Initial confirmed red selection: 3 failed, zero errors/skips, child exit 1. First implementation focused selection: 166 passed, exit 0. Expanded intermediate selection: 184 passed, exit 0. The first full run passed1047 with6expected historical-comparison failures and5skips, exit1; raw results remain preserved. Those six failures required explicit independently checked accounting compatibility assertions, not changes to frozen source/provider outputs or labels. Intermediate outputs and exact source manifests remain preserved.

## Independent review

Read-only independent source exploration identified the graph proxy, missing-evidence ordering and semantic caller packaging gap. Independent correctness review found invalid-side accounting could raise after a correct denial, malformed/stale checkpoint obligation rows needed validation, symbol-less required requests disappeared, and deferred requirement work with no capture gaps was not projected. All four were fixed. Review additionally required replaying persisted successful context work instead of trusting status fields; current source/lookup operations are rechecked, while incomplete/non-replayable operations require normal recapture. Semantic seed reconstruction is limited to the actual semantic discovery path and admitted symbols; more than two seeds require recapture because discovery batching cannot be reconstructed reliably. Zero-context contrast resume stays unchanged. Final independent source/replay recheck is clear with no blocking finding. Historical replay assertions validate every new identity/status/stage and unresolved entry before allowing only C04's intended completed-to-partial correction; decisions, approval eligibility, original unresolved entries, provider requests, findings and verification records remain exact. No reviewer edited files or executed project/target code. Evidence audit and final integrity receipt are recorded separately.

## Learning checkpoint

Retrieval availability answers “could the provider respond?” Sufficient context asks “did this bounded analysis receive its required evidence, and what remains unresolved?” A graph can load while omitting a caller; lexical source can supply a useful witness without a graph. Neither fact proves runtime behavior.

1. Why use a projection instead of changing policy? Existing health and unresolved contracts already prevent clean approval; the defect was which execution facts reached them.
2. Why bind both side and snapshot? A caller valid at HEAD cannot satisfy a BASE request; comparison work must name both immutable revisions.
3. Why keep clipping after a cache hit? A cached answer repeats the same admitted subset. Repetition supplies no new coverage and must not reset shared budgets or erase an omission.

## Acceptance / next action

Original02D is implemented and deterministically qualified. Independent source/replay review is clear; the separate evidence audit verifies accepted checkpoint blobs and immutable qualification/integration artifacts. Final receipts and artifact/source hashes are sealed under `.validation/02d-20261218/`. Phase02 closure evidence is prepared; owner acceptance remains pending. Original02A failed gates and all prior negative diagnostics remain unchanged. No Phase03 transition, staging, commit, push, installation or inference.


Remaining limitations: required obligations come from existing admission, inspection and actual execution paths plus declared evidence gaps; this is not a comprehensive dependency planner or a detector for every unrequested analytical gap. Nonempty lexical matches may contain only a definition. Dynamic resolution and all accepted Graphify limitations remain. A bounded source capture or satisfied lookup is not a proof of correctness. Complex/incomplete checkpoint contexts can require recapture. Existing character budgets, between-operation timing limits, environment/lock qualification and live-Docker/platform limitations remain. No new model-quality or repository-scale measurement.
