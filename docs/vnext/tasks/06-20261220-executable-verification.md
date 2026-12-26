# Original Phase 06 — scoped executable behavioral verification

Status: IMPLEMENTED within the supported domain; awaiting owner acceptance. Native analytical quality remains UNQUALIFIED. Date: 2026-12-20. Base: `7b766307964f35ad0260d40e5baa42f7ee8f912b`.

## Accepted entry and local checkpoint

Owner accepted Phase 05's 1263-pass dirty-tree host result with 21 existing skips and explicitly authorized development-only Phase 06. Exact approved Phase 05 hunk boundaries were committed locally:

- `9eec3ef5eefe46ae34a1da3efda4e397a5bf555e`: hypothesis investigation, semantic transport and tests; parent `ded3e9ba9b6072a4c6003c41c2e6acc0d1d45ef0`; tree `c9cae7b18254861e856a55c132e9186877d2371b`.
- `7b766307964f35ad0260d40e5baa42f7ee8f912b`: context health, final disposition history and tests; tree `257005ca54b4733a6a1f644c96f7ae0bbbb34ba6`.

The exact committed projection passed **1257 tests / 0 failures / 21 skips**, exit 0, 97.99 seconds. The six-test difference from accepted 1263 is the deliberately excluded, uncommitted closed-investigator experiment. The index was verified empty; consolidated remains `f3f28c1b6a27fc5d7b38d7c573d8e1258fec6527`. No Markdown, experiment artifacts, credentials or operational AI files entered these commits. Receipt: `.validation/phase06-20261220/phase05-checkpoint-receipt.json`; full projection hashes and command logs alongside it.

## Existing infrastructure and smallest change

Existing `core/review/isolated.py:DockerRunner` has genuine isolation controls and no host fallback, but Docker is unavailable on this WSL host. Its full-repository exporter also exceeds this task's single-module scope. `core/verification/execute.py` executes a legacy host worktree and is explicitly not used as a sandbox. Existing historical Bubblewrap qualification supplied the Linux boundary pattern, reused here with a fixed target-only mount and independently probed controls. No dependency was installed.

`SourceFindingVerifier` already authenticates BASE/HEAD observations, resolves EvidenceView/requirements, applies source and bounded-contract methods and emits canonical records. Runtime joins records to candidate, snapshot, requirement, evidence, disposition and publication. The missing capability was an owner-authorized actual same-input execution method at this seam; source citations and AST calculations alone are not execution evidence.

## Changed files and execution flow

1. `core/review/behavioral_execution.py`: immutable `CheckSpec`/`CheckLimits`, trusted `ExpectationGrant`, conservative `eligible_function`, `BubblewrapCheckRunner`, owner-configured `BehavioralExecutor`, live receipt validation.
2. `core/verification/source_verifier.py`: optional executor after source/context authentication, before existing source/model methods; exact function citations and ordinary decision validators; unavailable admitted checks remain unresolved. Unsupported eligibility retains the existing source method with an explicit hint.
3. `core/domain/finding_verification.py`: optional method-specific execution payload, `isolated_execution` method, `executed_scoped` status, source/hypothesis/spec/receipt validation. No fake model attempt, source-rule provenance or schema-version change.
4. `core<isolated-runtime>/models.py`: exact review and original requirement-authority joins before current-result publication/replay.
5. `core<isolated-runtime>/review_runtime.py`: owner-injected optional service; static mode disables it; actual execution limitation text. The default constructor remains nonexecuting. Five isolated runtime hunks are separate from the preserved investigator modifications.
6. `tests/test_behavioral_execution.py`: controlled actual execution, scripted protocol and integration regressions, explicitly distinguished.

Flow: existing discovered candidate → existing authenticated context/observations → owner allowlist and eligibility → backend-admitted CheckSpec → qualification-only trusted boundary probe → fresh identical BASE and HEAD invocations, two declared repetitions each → scoped outcome comparison → existing source/claim/requirement/promotion gates → same Phase 05 final diagnostic history. No discovery, retrieval, prompt, model or policy redesign.

Owner usage is explicit dependency injection, not an LLM tool granting privileges:

```python
runner = BubblewrapCheckRunner(CheckLimits())
executor = BehavioralExecutor(
    runner, allowed_paths=("checks.py",), artifact_root=local_artifacts,
    expectations=(owner_qualified_expectation,), max_checks=1,
)
runtime = ReviewRuntime(executable_verifier=executor)
```

No service means no target execution. No command, image, arbitrary helper or privilege proposal from a model is executed. A trusted owner grant asserts a concrete expected outcome for an exact authenticated requirement, operation and input; repeating model prose or a requirement ID does not create that grant.

## CheckSpec and supported Python domain

The frozen Pydantic specification binds review/hypothesis/claim, snapshot/revisions, normalized target path/symbol, each full source hash, exact statement ranges, canonical literal JSON inputs, optional exact requirement reference/expected result, execution method/format, environment fingerprint and immutable limits. Backend admission retains exact spec bytes; altered or unadmitted specs fail. Original EvidenceContext, requirement source ID/hash/snapshot, authority, trusted-for list, applicability and criterion must match the owner grant.

Eligibility is deliberately narrow: a unique public top-level function, 1–3 unchanged ordinary parameters, module-only pure function definitions/docstrings, bounded constants and literal inputs; supported if/return, comparisons, addition/subtraction, len and parameter UTF-8 encode. AST parsing/whitelisting happens on host; target compilation/import/execution does not. No new interpreter was built. The existing `direct_call_inputs` supplies exact supported invocation binding. Existing predicate-sampling/static-signature infrastructure is preserved; arbitrary predicate prose is not synthesized into executable inputs.

Imports, cross-file/local helper calls, decorators/defaults, dynamic dispatch, private targets, unpacking, closures, effectful/module code and ambiguous BASE operation maps are ineligible. Cross-file call incompatibility remains covered by accepted static facts, not falsely claimed as executable coverage. Integers are bounded, floats/objects/unknown values are unsupported; bool and None are concrete values. Only return-value or exception expectations for property `result` are comparable; side effects remain unsupported.

For example:

```python
# BASE

def count(values):
    if values is None:
        return 0
    return len(values)

# HEAD

def count(values):
    return len(values)
```

For the owner-admitted `count(values=None)`, BASE returns typed `0`, HEAD raises `TypeError`; both fresh invocations reach the target and HEAD reaches the alleged operation. This is an introduced failure only under an authenticated, applicable expected-zero grant and an exactly matching claim. Without that expectation, the result is an unresolved observed difference. Swapping the revisions is an observed repair; the same exception on both sides is pre-existing; pass/pass establishes only preservation for that input.

## Actual boundary and resource qualification

Qualification runs trusted standard-library probes before any controlled target. Actual final boundary checks cover nonroot UID, no effective capabilities, no-new-privileges, no host home, clean environment, no network routes, CPU/address-space/process limits, distinct PID namespace, read-only target, read-only root and isolated writable scratch. All 13 must pass. Actual socket-connect and oversized-allocation probes additionally demonstrate denial. Timeout and excessive stdout probes demonstrate bounded collection and cleanup.

The fixed argv uses Bubblewrap user/PID/network namespaces, disabled nested user namespaces, no inherited credentials/config environment, read-only `/usr` toolchain and target-only source, read-only root/proc, private devices and 16 MiB scratch. Python uses `-I -S -B`. Default limits: 5-second per-process supervisor wall deadline, 2 CPU seconds, 256 MiB address space, 64 processes, 16 KiB collected output and two repetitions per side; outer pair deadline includes qualification and all repetitions. Owner quota defaults to one check, bounded to three. Limits are revalidated against the admitted spec; cancellation prevents launch and finally cleanup kills/reaps the process group and joins output collection. Repetitions are declared stability observations, not retries after failures; the first infrastructure failure stops the pair.

Failed earlier boundary probes remain preserved (missing runtime mounts, namespace/PID/env assumptions and applying a host-user process limit before namespace entry). These were corrected before controlled target invocation. Docker was not qualified; no fallback used host target execution. The full host suite's five existing Docker skips remain skips.

This is a narrow trusted-development boundary, not a hostile multi-tenant guarantee. Limits are process/user limits rather than aggregate cgroups. The environment digest covers runner implementation, procedure, Python/Bubblewrap binaries and profile, not every shared library or the complete `/usr` image. This limits cross-machine reproducibility; changed environment versions or hashes are rejected, and immutable image qualification remains future work.

## Observation, authority and artifact binding

A fixed trusted wrapper checks the actual mounted bytes, invokes the exact function with identical keyword inputs and traces function entry plus physical operation-line reach. It captures bounded typed return/exception, actual status/exit/cleanup, Python identity, CPU/RSS and duration, bound to an unpredictable invocation nonce and source/input/symbol identity. Memory/resource/setup/parse errors are infrastructure failures, not target exceptions or successful reproduction.

Both sides must complete the declared repetitions with identical procedure/environment/input identity and stable outcomes. Different environments, unstable outcomes or an incomplete pair are inconclusive. A different exception at an earlier HEAD statement cannot support an unreached alleged operation. `supported` additionally requires exact candidate expected/actual outcomes. Existing citation/reachability/authority validators can still withhold; an authentic runner observation is retained even when its downstream disposition is unresolved.

Artifacts contain CheckSpec ID, exact source hashes/revisions, inputs/expectation, boundary qualification, per-side observations and scoped classification. A backend-owned same-process receipt registry attests actual producer work; editing and rehashing JSON does not create execution authority. Unknown, altered, wrong-source/hypothesis/review and cold receipts fail qualification. Persisted artifacts are inspectable history; a new process must reexecute to regain current proof. No artifact loader runs target code automatically. Artifact files stay outside implementation commits.

## Validation and honest loss attribution

The same generalized, independently specified `tally(None)` probe fails on the exact Phase 05 projection (`UNCERTAIN`, no execution method), and passes on Phase 06 with an owner-admitted actual check. Logs: `proper-probe-before.txt` (exit 1), `proper-probe-after.txt` (exit 0). A first probe invocation accidentally used current repository imports and passed; it is preserved as `probe-before.txt` and is not used as baseline evidence. Correct reruns used explicit isolated projection roots and no repository conftest injection.

Controlled actual tests cover removed guard, integer boundary, equivalent behavior, repair, same pre-existing failure, exact candidate outcome mismatch, operation not reached, runtime publication and unresolved withholding, full-function citation scope, source/requirement/review/hypothesis identity, missing sandbox, timeout/cleanup, socket/allocation/output restrictions. Scripted tests separately cover environment mismatch, unstable repetitions and partial-pair failure; they do not qualify real execution. Unsupported cross-file/signature/decorator/dynamic inputs are explicitly rejected. Default source/contract/promotion and historical compatibility regressions remain unchanged.

Final focused qualification: **37 passed / 0 failed / 0 skipped**, exit 0, 6.37 seconds. Final exact clean projection: **1294 passed / 0 failed / 21 existing skips**, exit 0, 119.79 seconds. The latter excludes the six closed-investigator tests. Full command (from the clean projection): `.venv/bin/python -m pytest tests -q -ra -p no:cacheprovider --basetemp <fresh-root> --junitxml <receipt>`, with a private HOME, cleared credentials, offline package mode and provider endpoint `127.0.0.1:9`. Reproduction entry points are `final_validation.py`, `final_followup.py`, `final_focused.py` and `run_probe.py` in the local validation directory; use fresh output directories rather than overwriting receipts.

The final focused run contains **14 actual controlled BASE/HEAD pairs, 56 target observations**, three separately scripted pair-protocol cases and two unavailable/deferred receipts. Every actual pair followed all 13 successful qualification checks. Maximum observed child RSS was **16128 KiB**, child CPU **0.016424 seconds**, process wall **0.045815 seconds**; these are fixture measurements, not repository-scale performance. Actual pair receipt files total **116629 bytes**. Source/fixture Git inputs, commands, qualification results and measurements are integrity-recorded. The trusted network/memory/output/timeout boundary probes are separate from eligible target observations.

The 21 skips are exactly five Docker qualification cases, three dedicated historical 03A/03B/03C evaluations, six preserved 00C replay-mount cases, one pre-implementation source mount and six frozen diagnostic-input cases. None is counted as executed. The host environment is not a digest-pinned Docker image.

Final counts/commands are recorded in `qualification-summary.json` and the corresponding JUnit/log files under `.validation/phase06-20261220/`. The first clean Phase 06 full projection passed **1290 / 0 failures / 21 unchanged skips**; four extra resource/protocol controls were then added and a final full rerun was required. Intermediate failures (a test dataclass/Pydantic misuse, a wrong observation map and one nonexistent test path) are preserved; assertions/policy were not weakened.

Independent source and contract reviews found and corrected stale expectation identity, inaccurate operation bounds, profile identity, cleanup, actual root read-only probing, hypothesis joins, whole-file countercitations and incomparable expectation scopes. Final review found no remaining blocking source issue in the supported domain. Reviewers did not execute targets or claim sandbox qualification; actual coverage comes from command receipts. Integrity records bind reviewed production files, proposed projection and executed logs.

## Algorithms and engineering concepts

AST selection is syntax inspection: it determines a unique bounded operation without importing the module. Source hashes bind bytes; snapshot/revision identities bind origin. These are authenticity, not proof of the expected behavior. A trusted expectation is an independent authority input. Runtime outcomes are input-scoped observations, not universal semantics.

Eligibility/admission is O(n) in bounded AST/source size. Each check uses O(r) process launches, r≤4 target repetitions plus qualification; comparison is O(r), source hashing O(n), memory O(n + capped output). The child is bounded by fixed memory/CPU/wall/process limits. Receipt validation and JSON comparison are linear in bounded artifact size. Artifact persistence grows with owner-bounded checks; process-local receipt retention is intended for a review worker lifetime, not a durable global proof database.

Interview questions: Why does a difference not prove a defect? It lacks qualified requirement authority. Why is a hash insufficient execution proof? Anyone can hash invented JSON; producer attestation and exact scope are also necessary. Why can an authentic supported execution record be withheld? Current source, claim scope and publication gates may independently reject it.

## Acceptance and next boundary

Phase 06 deterministic supported-domain implementation is submitted for owner acceptance, not production or native analytical acceptance. No paid/local native inference, API spend, dependency installation, arbitrary external target execution, prompt changes or Phase 07 work occurred. Original Phase 04 precision/recall remains outstanding; historical Sol two matching TP/one assessed FN/zero published FP plus separate C06 analysis failure is unchanged.

Proposed clean implementation is one atomic six-file code/test boundary (backend + canonical validation + runtime joins + regressions), based on current Phase 05 HEAD. `.validation/phase06-20261220/phase06-code-test.patch` excludes all closed-investigator runtime hunks; `checkpoint-proposal.json` records exact approved-for-review bytes/modes and prospective tree. Do not partially release the runner without its canonical validation and authority joins. Phase 06 remains unstaged/uncommitted; Markdown and artifacts remain local.

Phase 07 entry requires owner acceptance of this limited executable method, carrying the native quality gate forward. Small next original scope: inventory existing attribution/method/report fields, complete a deterministic policy truth table for independently supported blockers versus incomplete discovery, retain material uncertainty, and expose scope/authority/reproduction status in existing report paths. No unconditional block from BASE/HEAD differences, no silent clean review on unavailable checks, no automatic merge or changed publication SHA safeguards. Full OS-image isolation and unsupported execution domains remain explicit limitations rather than implicit Phase 07 completion.
