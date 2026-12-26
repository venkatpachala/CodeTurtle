# Original01D — canonical PR input and reliable reviewer identity

Status: IMPLEMENTED — owner acceptance pending. Final deterministic validation and independent review are recorded below; Phase01 is not closed.

Primary author: Codex,2026-12-18. Accepted01C checkpoint **`178d9fb5772e6f1810a8f7678625b430ec28c26f`**, parent `4ea03a5beb697b1a32bc31f0014f3be0c328b93b`; implementation branch `vnext/01d-input-identity`. Run `.validation/01d-20261218/`. 01D remains uncommitted.

## Accepted checkpoint and preservation

Before mutation, HEAD/branch, empty index and availability of both authorized branches were verified. All608 accepted source entries, four engineering documents and13 exact checkpoint member hashes matched. The checkpoint contains precisely seven production files, two tests and four approved documents. The STATE index entry uses the saved reviewed bytes; newer lifecycle STATE remains in the working tree. Staged membership/content and committed parent/membership/hashes were verified; staged diff preserved. Hooks were disabled for this explicitly scoped local commit. Only this01C checkpoint was committed; no push/stash/reset/clean/deletion.

`checkpoint.json` binds the commit and member hashes. Existing untracked user work, approved design and all earlier reports/artifacts remain preserved. New01D source/tests/docs and this unique validation directory are the only authorized new work.

## Problem and fail-before evidence

The five approved deterministic invariants failed before implementation (`red/`, five failures,zero errors/skips):

1. API text for one file remained the review input despite an independently sealed two-file Git change.
2. `_provenance` recorded the invocation repository's revision rather than the reviewer's implementation revision.
3. Nonzero Git commands with empty stdout produced dirty=False.
4. Unframed path/content concatenation assigned identical identities to two different source layouts; this was boundary ambiguity, not a SHA256 collision.
5. Worker artifact validation accepted a matching target with the wrong reviewer identity.

`tests/test_input_identity.py` turns these into passing invariants. Other confirmed gaps include unchecked declared inventory counts and truthy incomplete patches. Existing controls were preserved: SDK iteration handles pagination, falsy patches already create omissions, local source authentication and merge-base direction were correct. These are offline mechanism findings, not observations of a live GitHub service or new defect-recall evidence.

## Actual contracts and source-level execution flow

### Remote input

1. **`ReviewPipeline._fetch_pr/_refresh_pr_identity`** captures and rereads repository/PR/target BASE/HEAD around file retrieval. Movement or unavailable identity is explicit; the run does not silently choose new tips.
2. **`_build_full_diff`** now captures the unfiltered API channel. SDK iteration is incremental, with a5MB metadata/patch byte ceiling and explicit incomplete status on pagination error/limit. Descriptors retain paths, previous path, status, optional blob and line counts, patch availability and hash. API patch bodies remain nonauthoritative preview input; absent, truncated or unrelated bodies never become analytical truth.
3. **`prepare_pr_snapshot`** retains its `(provider,snapshot,report)` interface and bounded local-object/history preparation. **`GitSnapshotProvider.resolve(...,comparison='merge_base')`** preserves target BASE separately from effective comparison BASE. Existing sealed canonical diff is authoritative. Unsupported replacement-decoded diff text is rejected rather than called byte-exact source. Exceeded diff bounds do not trigger unnecessary history fetches.
4. **`GitSnapshotProvider.change_inventory`** reads bounded raw and numstat NUL-delimited Git metadata from the same directional trees. It records old/new paths, modes, blob IDs, change status, line counts, binary classification and limitations. It never executes source or imports target modules.
5. **`reconcile_inventory`** compares captured counts, unique paths, statuses, rename relationships and available blob/stat values. It records matched/incomplete/conflict/unavailable separately from canonical source availability. It does not compare synthesized API patch bytes to Git formatting. Present API patches remain explicitly unverified; canonical reconstruction removes their authority.
6. **`admitted_scope`** preserves complete inventory while separating ignored paths, unsupported path exclusions and ordinary nonsource binary exclusions. **`preparation_gaps`** derives remaining acquisition conflicts and unsupported selected changes. Snapshot configuration binds the captured target, API hash, API-inventory hash, exclusions and preparation version. Complete canonical hashes are never replaced by hashes of the admitted subset.
7. **`_prepare_source_snapshot/_rebuild_facts`** installs canonical text and selected paths, recomputes facts/units and retains original PR title/body as untrusted metadata under the existing body-excerpt limit. Captured descriptors/frozen target survive actual remote failure records. All-ignored scope is skipped, not a completed clean review.
8. **`ReviewRuntime.run`** rejects missing authoritative remote input before agent/model work. It authenticates runtime repository/number/BASE/HEAD, canonical diff, inventory and snapshot-bound scope through **`validate_prepared_input`**. Prepared facts/units are rebuilt rather than trusting cached payloads; original title/body survive. Input gaps are derived again from authenticated records, so clearing `ctx.intake_omissions` cannot heal incomplete work. Existing health, unresolved accounting and deterministic policy handle those gaps.
9. The current result records the authoritative snapshot consistently in `provenance.input_snapshot`, retaining verification snapshot fields. `ReviewTarget.diff_sha256` identifies actual canonical review text. Source observations, evidence, qualification and promotion still use their existing authenticated contracts.

### Reviewer identity, persistence and publication

**`core/review/checkpoints.py`** extends the existing helper. `source_manifest` hashes sorted path/SHA256 records under version`reviewer-source-v2`, scope`core/**/*.py,cli/**/*.py,config.py`; **`jobs.digest`** frames the object with canonical JSON. New/untracked/ignored application Python is included. Required entrypoint source must exist; symlinks, nonregular files and oversized capture are unsupported. Regular-file checks plus no-follow/nonblocking open and fstat avoid FIFO blocking/type swaps. Capture limits are1MB/file,5MB total and10000entries, independent of unchanged model budgets.

**`capture_reviewer_identity`** reuses the bounded Git provider, rooted at implementation source. Show-toplevel must match that root; an installed package nested under an unrelated checkout cannot borrow its commit. Return codes, strict decoding and availability are checked independently. Commit may be known while status is unavailable. Git tracked membership/scoped differences also expose ignored application files: auxiliary Git dirty can be false while application bytes differ; legacy dirty is then true rather than claiming clean source. Documentation-only changes can leave the byte identity unchanged while Git dirty is true.

Runtime captures the application identity at entry and completion. **`reviewer_provenance`** records stable/drifted/unavailable with start manifest and ending digest. Drift/unavailable identity degrades health and prevents approval. **`_provenance`** consumes this record rather than running Git in invocation cwd. A valid content fingerprint is distinct from commit identity, dependency identity and execution attestation.

**`validate_reviewer_provenance`** checks version/scope, sorted unique bounded membership, framed digest, stable start/end and expected implementation identity. Existing checkpoint/jobs string APIs remain, but old unframed cache/job identities intentionally miss; resubmission/revalidation is required rather than manufacturing new provenance. Worker normal completion and crash recovery require the queued reviewer binding. Reviewer/configuration are checked before execution, after recovery validation, before child launch and after normal completion; lease/target safeguards remain.

**`build_publication_plan`** requires current reviewer bindings and **`validate_publication_input`** for remote publication, based on existing target identity rather than optional flags. The consumer requires acquisition/reconciliation/scope records and reopens pinned local Git to authenticate actual canonical diff/inventory. A self-consistent forged empty inventory cannot qualify a nonempty change. Effective comparison-base fallback supports ordinary ancestor PRs. Incomplete or unsupported source cannot claim completed approval. Existing finding-record, target/diff and live-tip checks remain; partial sound findings are not converted into clean approval.

## Changed-file inventory and compatibility

Seven production files: `cli/commands/review.py`; `core/input/preparation.py`; `core/input/snapshot.py`; `core/review/checkpoints.py`; `core<isolated-runtime>/review_runtime.py`; `core/review/worker.py`; `core/output/publication.py`.

New tests/helpers: `tests/test_input_identity.py`, `test_remote_inventory.py`, `test_reviewer_identity.py`, `input_identity_helpers.py`. Existing replay/source-preparation/publication/sandbox fixtures are narrowly adapted in `test_00c_diagnostic_replay.py`, `test_pr_snapshot_investigation.py`, `test_production_contract.py`, `test_v4_sandbox.py`. Documentation: STATE, LLD, ROADMAP, original foundation closure note and this record. The final changed-file/source manifests are in the validation directory.

**Schema remains2.6.** Historical artifacts keep their original data/version and remain readable; missing new bindings cannot qualify current publication or worker completion. No migration flag bypass exists. Old queued/cached reviewer IDs are deliberately invalidated. Current remote publication requires access to the pinned Git objects for revalidation; unavailable history requires revalidation/rerun, not trust in a digest alone.

Intentional differences: canonical remote input can contain changes API patches omitted; input conflicts/unsupported entries are explicit; unavailable authoritative input fails before inference; all-excluded input skips; reviewer metadata identifies current dirty bytes/unknown Git honestly; current completion/publication eligibility is stronger. Remote source/config/snapshot IDs can change because they now bind the correct input. Local native requests, model schemas/instructions/settings/context8192, budgets, fingerprint algorithms, interpreter/source-rule semantics and deterministic policy are unchanged. No new Graphify/risk/executable verification path.

Positive publication fixtures now use real offline Git and explicitly rebound synthetic verification records. No archived model response or expected historical artifact was rewritten. The legacy mocked sandbox fixture is now explicitly standalone/nonremote; its original execution assertions remain, while new remote tests require authoritative input.

## Tests and exact commands

```text
/usr/bin/python3 -I -S -B .validation/01d-20261218/validate.py red tests/test_input_identity.py -k desired
/usr/bin/python3 -I -S -B .validation/01d-20261218/validate.py focused-sealed tests/test_remote_inventory.py tests/test_reviewer_identity.py tests/test_input_identity.py tests/test_pr_source_preparation.py tests/test_pr_snapshot_investigation.py tests/test_production_contract.py tests/test_durable_reviews.py tests/test_00c_diagnostic_replay.py
/usr/bin/python3 -I -S -B .validation/01d-20261218/validate.py sealed-final tests
/usr/bin/python3 -I -S -B .validation/01d-20261218/ci.py ci-sealed
```

Every attempt records expanded command, immutable source manifest, child exit, terminal log and JUnit. Supervisor exit0 means capture success; child exit determines test success. Attempts overlap and must not be summed.

| Attempt | Result / explanation |
|---|---|
| red |5 expected invariant failures,0errors/skips; preserved fail-before source |
| targeted-v1 |90passed/11failed: new reviewer metadata normalization, publication fixture bindings and absent PR metadata fixture |
| targeted-v2 |87passed after deliberate fixture/compatibility changes |
| controls-v3 |94passed/2failed: hand-built prepared context and old continuation-after-unavailable-source expectation; migrated to canonical input/early rejection |
| expanded-v4/v5 |57passed /114passed; generalized controls expanded |
| full-first |928passed/3failed/5skipped: mocked legacy sandbox fixture incorrectly declared remote identity |
| contracts-v6 |147passed |
| full-v2 |955passed/5skipped; intermediate successful source before final hardening |
| contracts-v7 |148passed/one diagnostic-text mismatch; rejection correct, original assertion preserved by clarifying category |
| final-suite |961passed/2failed/5skipped; copied before diagnostic correction and new body-excerpt fixture correction; retained |
| final-targeted / focused-sealed |**150passed**,0failures/errors/skips,exit0 |
| qualified-final / sealed-final |Each968collected/963passed/0failures/errors/5existingDocker skips,exit0. `sealed-final` includes the final all-ignored target/diff identity assertions; prior success retained |
| ci-qualified / final ci-sealed |473collected;468passed/0failures/errors/5existingDocker skips,all child exits0;five CLI helps0. Overlaps full suite |

Coverage includes API count/path/status/blob conflicts, complete iterable and failed pagination, missing/truncated/unrelated patches, tip/repository movement, tampered target/config/inventory/scope, all/mixed ignored scope, added/deleted/renamed/binary/mode/symlink/gitlink/space/Unicode/encoding cases, nonsource binary exclusion, omission stripping, cached-unit/fact forgery, foreign/nested invocation Git, failed metadata, dirty/untracked/ignored source, docs-only differences, framed hashing, missing/FIFO source, source drift, matching/current/stripped historical worker/publication cases and forged empty inventory.

Local six-case native HTTP replay retains exact intended requests and canonical outputs across diagnostics off/on/failing recorder under frozen clocks. New reviewer metadata is independently validated before only that approved field is normalized historically. These are fixture exchanges with immutable archived answers, not new inference, token consumption or improved reasoning/recall. Earlier observation/control tests and current tests are development fixtures, not a holdout. Final skipped/no-supported-input artifacts also retain the known target and canonical diff identity; this last reporting correction was followed by a complete full/CI rerun.

## Independent findings and resolutions

`ct_reviewer` reviewed the actual diff: self-consistent publication inventories needed independent Git authentication; effective comparison-base fallback was required for valid ordinary PRs; FIFO source reads needed nonblocking regular-file checks; completeness needed shared authenticated gaps rather than mutable side effects. All resolved and regression-covered. Final source recheck clear, conditional on final deterministic runs.

`ct_eval_auditor` checked checkpoint hashes, compatibility, generalized fixtures and measurements. Findings resolved: exact new-field normalization with current validation; authentic publication fixture migration; preserve old source reuse assertions; reject runtime target/config drift before inference; retain original title/body when rebuilding facts. Existing failures and successful intermediates remain distinct. Final audit/sealing receipt is in the run.

## Integrity, execution profile and limitations

Tests use the corrected Bubblewrap profile: source/dependencies read-only, **both** `/workspace` and `/artifacts/source` reject writes with EROFS before application execution; private scratch/fixture loopback, no host credentials/model endpoint/live GitHub. Existing per-command limits remain3GiB address space,300CPU seconds,512FDs,32MiB files/no cores,600seconds supervisor wall bound and8MiB persisted terminal output. All612 source entries and all16 final full/CI/help projections match current bytes; the final focused projection matches too. Historical checks verified145076 immutable entries across15 prior seals;three mutable lifecycle STATE references are explicitly excluded rather than rewritten. Source/artifact/checkpoint receipts are retained in the run. Host scripts use trusted stdlib orchestration/hashing and explicit authorized Git operations; project code runs only inside isolation.

New01D Git fixtures read committed text/metadata without importing target code. The full existing regression suite intentionally exercises trusted oracle/runner fixtures inside that sandbox; do not claim the entire pytest process executes no fixture Python. No production executable verification activation, fresh model inference, live GitHub API, dependency installation, model download or benchmark rerun occurred.

Identity is bounded on-disk application source, not dependencies, arbitrary package data, loaded bytecode, process-memory attestation, signatures or protection against transient changes between scans. Git metadata can be unavailable independently. Runtime budgets still have admission-time wall checks rather than hard cancellation. Header/path adapters deliberately report unsupported Unicode/quoted/space/path encodings instead of claiming general Git-path support. Rename relations, binary/mode/type changes are inventoried; general semantic rename, control/data flow and call-target analysis are not implemented. Nonsource assets can be excluded explicitly; material unsupported source remains unresolved. Existing lock reconstruction/stale editable metadata, live DockerRunner and other OS/Python qualifications remain unresolved.

## Learning checkpoint and Phase01 closure assessment

A hash authenticates bytes, not completeness. Here Git commit trees establish the complete directional comparison; independent inventory reconciliation explains what the API did or did not supply. Selected scope is a configuration-bound subset, not a replacement for complete input. Producer validation is repeated by consumers so stale/missing metadata cannot silently become authority.

Framed path/hash records prevent record-boundary ambiguity. Commit, dirty state, stable application fingerprint and execution attestation answer different questions. Honest unknown states allow installed/dirty development environments without pretending they are a clean known revision. Worker recovery must authenticate the reviewer as well as the target.

Example: an API response omits a changed helper file. Preparation still reads both exact pinned Git trees; canonical inventory/diff includes that helper. Reconciliation records the path/count shortfall; canonical units include the admitted helper. Runtime reauthenticates the snapshot/config/scope and preserves partial acquisition status even if a context omission list is cleared. Final verification uses existing source/evidence gates. Publication rechecks canonical input/current reviewer and live tips; it cannot turn the incomplete acquisition into clean approval.

Interview checks: (1) Why not compare API and Git patch hashes? Equivalent changes have different valid formatting; canonical Git plus structural inventory is the authority. (2) Why can Git dirty=False coexist with differing application source? Ignored application files can be untracked; the manifest and scoped tracked-membership comparison expose them. (3) Why isn't a matching target enough for recovery? Another reviewer implementation may have produced the artifact with different semantics.

Original01D implementation closes the authorized patch/provenance defects subject to owner acceptance of final evidence. **Phase01 remains open until owner acceptance**; environment qualification and negative native-quality findings are not resolved by these changes. Research references arXiv:2602.13377v2/CodeReviewQA remain future context only. No new paper-derived reasoning, fresh six-case experiment or Phase02/Graphify is authorized. Stop at01D implementation acceptance; no automatic commit or push.
