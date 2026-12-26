# Original Phase 09 — local single-user report-only developer preview

Status: implemented and deterministically qualified within the installed-environment Linux preview scope; owner acceptance pending. Dependency-cold external installation, live Actions runs, consented external developer trials and native analytical quality remain UNQUALIFIED. Original Phase08 absolute synchronous interruption/durable cross-process finance gates remain PARTIAL. No Phase10.

## Entry checkpoint

Owner accepted Phase08's demonstrated hardening with limits. Exact16-member proposal SHA256 `0f1a1d11b71908c9a946dbce33c2cd1b19eae6497e0c5b88642f68a277de253f`, patch `061cce818be467a76a9a53c335303549e1f529804e16db37bc55b41a40a3a522`, parent `678301740f8aa82277507451d13236b2068a97da`, tree `ef51ad4802a642ced81f31ed89d66f153e198f16` and all765 entries were verified. Atomic local commit: `86c4e3ffcfe0936dea014bfe622504a8acfd12d4`. Postcommit parent/tree/member/projection,824 starting working-file bytes and empty index verified. Consolidated unchanged; no push. Receipt `.validation/phase09-20261221/phase08-checkpoint-receipt.json`.

## Actual gaps and reuse

Original09 card requires packaging/doctor/example, one skill/narrow MCP on the same application service, CI/report exits and external trial qualification. Existing canonical ReviewRuntime, pinned Git/GitHub acquisition, final verification/policy, report renderer, worker/job commands, privacy and publication guards were reused. No new analytical architecture, datastore, retrieval service or model routing.

Confirmed gaps: no product doctor/MCP/skill; local/remote legacy process exits differ from canonical policy; remote CLI lacked static mode; CI defaulted to write permission/publication and an unapproved model, with a wrong tool revision taken from the target repo; init token input was unmasked/config storage umask-dependent; evaluator/package journey missing. The initial investigator-import concern was corrected: only preserved dirty experimental edits import it; accepted clean source does not. It is neither a clean defect nor part of this implementation.

## Files, APIs and execution flow

- `core/review/preview.py`: thin shared `local_review`, `profile_settings`, `load_report`, `report`, `doctor` facade. Existing GitSnapshotProvider resolves immutable source, existing Runtime runs static by default, canonical JSON is written atomically, reports reauthenticate pinned source. Optional model use is explicit; paid admission still fails closed. Calls≤12/seconds≤300 only lower existing caps.
- `core<isolated-runtime>/review_runtime.py`: trusted optional `review_limits` survives per-run budget reset; actual serialized budget proves enforcement. Only three new hunks enter the clean projection; closed-investigator changes remain separate.
- `cli/commands/preview.py`, `cli/main.py`: verified preview local/pr/doctor/MCP/plan-evaluation/evaluate-static/score commands. Policy exits0/1/2/3 distinguish no-blockers/block recommendation/needs-review/inconclusive. Existing legacy review/jobs retain artifact-generation exit compatibility, explicitly documented. Trace locals are disabled.
- `cli/commands/review.py`: existing GitHub pipeline gains static and preview-only switches; rejects preview execution/publication, verifies supplied BASE/HEAD, suppresses implicit indexing, model overrides, automatic repo YAML, memory and telemetry. Same source preparation/API inventory and canonical Runtime remain. Existing legacy capabilities are not repurposed into preview tool authority.
- `core/review/preview_mcp.py`: owner-launched stdio server; four tools review_local/report/status/explain. Static only, one review admission, no queued extra work, no execution/model/configuration/publication tools. Paths and authoritative Git root must lie inside explicit workspace; output is a new JSON artifact. Reports constrain their source repository too. SDK2.1.1 is actually qualified; v1 fallback is unqualified.
- `core/review/preview_evaluation.py`: bounded frozen-plan/static execution and independent offline scoring. Pins source/reviewer/config/requirements, rejects labels from reviewer manifest, validates rehashed structures/path IDs, preserves every planned outcome, binds result artifacts and denominators. Scorer is not semantic adjudication and cannot create publication authority.
- `core/user_config.py`, `cli/commands/init.py`, `config.py`: masked token prompt, private atomic config writes, preserved provider/model selection, persisted existing OpenAI model setting, preview ignores untrusted cwd.env. Doctor validates without contacting provider/accounts or disclosing key values. Secure owner environment/user config remains available.
- `core/review/artifacts.py`, `cli/commands/report.py`: share bounded regular/no-follow reads for reports, config validation and evaluator artifact hashing; preserve cold execution as unqualified observations.
- `core/ci.py`, workflows/examples: report-only defaults, read-only permissions, audited reviewer revision independent of target SHA, pinned PR BASE/HEAD, no model secrets, no target execution or publication. Canonical status is logged/exported; artifact-generation success is not approval. Actual Actions execution is unqualified.
- `pyproject.toml`, `uv.lock`: qualified Graphify0.9.50 pin with unchanged resolved dependency graph; package includes product skill/guide, excludes internal AI context. Offline lock check passed. No dependency upgrade/installation into the working environment.
- `README.md`, `docs/DEVELOPER_PREVIEW.md`, `skills/codeturtle-preview/SKILL.md`: legitimate product documentation/skill; internal .agents/.codex/planning remain excluded. License and project references preserved.
- `tests/test_developer_preview.py`, `tests/test_phase63_action.py`:19 new preview journey/security/transport cases plus revised report-only CI contracts; positive finding/authentication checks remain in the existing full suite.

CLI/MCP/evaluator use the same Runtime, source readers, budget, evidence and policy. The facade constructs context; it does not independently discover, qualify or verify defects. GitHub preview reuses the existing acquisition pipeline and authenticated inventory. Repository text and configuration are not privileged instructions. No target code is imported/executed and no default model request is made.

## Capability matrix

| Interface | Demonstrated capability | Limits |
|---|---|---|
| preview local | Committed BASE/HEAD, static default, profiles, lower call/wall limits, JSON | Dirty/untracked source excluded; optional model path explicit and unqualified |
| preview pr | Controlled API ingestion + real controlled Git snapshots, expected SHA rejection, static output | No real GitHub call/publication qualification; token/account availability unverified |
| report/explain/reproduce | Canonical Markdown, source evidence, policy exits; reproduction description only | Pinned source needed; cold execution receipts do not regain proof |
| jobs | Existing progress/status/metrics/cancel/checkpoints | Existing process/finance limits; no remote billing interruption guarantee |
| MCP/skill | Actual stdio handshake/list/review/status; same static/report facade | Explicit local workspace; one review at a time; no native/execution/publication authority |
| CI | Parsed/tested safe workflow and helper contracts, artifact export | Read-only report workflow not a merge gate; live Actions not run; audited Phase09 commit must first be made available by owner |
| evaluation | Executable plan/static/index/manual scoring procedure | No paid/local native study or external target execution; oracle storage separate |

## Qualification and engineering learning

Exact clean772-entry projection: **1399 passed /0failed/21existing skips**, exit0,124.75s pytest (125.48s supervisor). Focused170passed/0failed/0skip,12.39s. Existing skips:5 Docker,3 dedicated historical evaluation modules,13 historical replay/source/input mounts. Focused/full overlap; not additive. Six closed-investigator tests are excluded. No skipped/mocked operation is counted as real model or target execution.

Actual installed SDK stdio roundtrip ran a controlled static review and status call, with zero model calls. Controlled GitHub tests use a fake API object but real Git revisions; stale pins are rejected and publication/indexing calls prohibited. Scripted HTTP failure/exhaustion tests forward one loopback fixture request under a one-call cap and preserve incomplete state; these are not native reasoning or latency measurements.

Wheel: `codeturtle_review-0.5.0a1-py3-none-any.whl`, SHA256 `e0e9f4b28d2901d9388a6f63fcc75226b2d98d824af574050f0493005d22bc23`,333 members,326 application source files plus2 product documents byte-matched to the tested projection; license included; no investigator/internal AI files. Built using existing cached Hatchling1.33.0 and cached build tools, with no downloads. Own wheel installed offline/no-deps in disposable venv; existing dependencies borrowed, not freshly resolved. Asserted cli/core/config resolve from wheel. Help/doctor/bounded static Git review/JSON/readable report all pass. This is not a dependency-cold install or external user adoption.

Verified commands and actual argv/cwd are recorded in `wheel-smoke-final.json`, `r3-run.json`, `focused-run.json`, `boundary-a-run.json`. Main qualified install command: `uv pip install --offline --no-deps --python <disposable-venv>/bin/python <built-wheel>`. Public pip instructions are standard metadata-based installation guidance, not a claim that online dependency installation was performed. `uv lock --offline --check` succeeds without modifying installed packages.

Intermediate failures retained: MCP API renamed FastMCP/MCPServer, client result alias changed, wrong dependency-path config shadowing during first wheel harness, missing test filename, and actual cap reset caught by independent review. Corrections do not weaken canonical evidence or promotion. Root/config/plan traversal and invented denominators have negative regressions. No archived native response is reused as fresh quality evidence.

Complexity: context creation/source authentication uses existing bounded snapshot work; profile state is serialized within this single-user process. MCP rejects extra concurrent review admission rather than creating another queue. Evaluation≤20 cases, serial static execution; scoring is linear in cases/validated artifacts, not an automated semantic evaluator. Packaging operates on the exact reviewed source tree. Hashes establish integrity, not analytic correctness or proof that execution occurred.

Interview concepts: policy exit is not artifact-write success; a requested subdirectory may resolve to an outside Git root; a self-consistent hash does not authorize an evaluation plan; source/model availability is different from offline configuration syntax validation; private config must not silently change the selected model.

## Boundaries and remaining gates

Two coherent proposals:13 runtime/CLI/security/test files, then10 dependent packaging/CI/product documentation files. Intermediate runtime boundary independently passes37 tests with the old CI contract; final complete boundary passes full suite and wheel qualification. Exact patches/modes/trees and all772 bytes are in `.validation/phase09-20261221/checkpoint-proposal.json`. No Phase09 commit/staging/push or consolidated update. The product SKILL is intentionally included; internal development instructions and planning Markdown are not.

Supported preview scope is demonstrated. Cold external dependency installation, Python3.11/Windows, MCPv1, live CI/public GitHub service behavior, human external install/review/reproduce/repair trial and consented feedback remain unqualified—not fabricated. Original09D external trial is not closed. Native analytical quality and Phase04 precision/recall remain UNQUALIFIED; historical Sol/negative diagnostics unchanged. Original Phase08 PARTIAL gates, conservative spending and Phase06 isolation/whitelist remain. No model change, retrieval-budget expansion, distributed billing, arbitrary external target execution, real publication or Phase10 implementation.

The minimal public demo and report-only historical public-PR procedure are in the shipped developer guide. Annotation/known-fix data remain evaluator-only, all planned/inconclusive/unassessed denominators survive, and later native evaluation requires separate owner authorization and qualified spend authority. Stop for owner acceptance.
