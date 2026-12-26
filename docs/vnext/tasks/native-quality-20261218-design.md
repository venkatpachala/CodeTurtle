# Native quality checkpoint — six-case development diagnostic
Status: DESIGN READY; execution requires owner approval. Prepared 2026-12-18.

## Acceptance and identity
Owner accepted Phase01.3:877 passed, zero failures, five existing Docker skips;468 exact CI passes overlap the suite. This establishes deterministic implementation validation, not real-model precision, recall, latency or production readiness. The accepted report remains unchanged.

All607 source entries and five sealed engineering documents matched before the lifecycle STATE update. Base873ba37b403b3ecb98a2d235c9564341403e268b, branch vnext/01.3-qualification, index empty. Exact14-member proposal: `.validation/native-quality-design-20261218/checkpoint-proposal.json`, each with SHA256 and byte source. Proposed branch vnext/accepted-01.3 is available; proposed message: `Implement Phase 01.3 qualification gate reliability`. Six production files, three tests, five documents only. STATE uses saved reviewed STATE-before.md bytes; newer working STATE remains intact. No staging/commit executed or authorized by this preparation. Preparation artifacts and unrelated user work are excluded.

Model metadata GETs verified endpoint http://172.31.160.1:11434, Ollama0.40.22, qwen2.5-coder:7b, digest dae161e27b0e90dd1856c8bb3209201fd6736d8eb66298e75ed87571486f4364, Q4_K_M. No model currently loaded. Effective requested context remains8192, irrespective of model advertised32768. All7671 historical dependency fingerprints match. Existing stale editable metadata, extra distributions, unqualified clean-lock reconstruction and Docker limitations remain. No downloads, installs or generation occurred.

## Remaining foundation plan
No numbered Phase01.4 is defined. Original01A directional rejection and01B typed provenance are substantially addressed by accepted work; remaining closure is not silently declared complete. Original01C native traces and separate attempt/survivor quotas still needs explicit closure: MAX_VERIFY currently counts survivors, not attempts. Original01D remote API patch inventory reconciliation against sealed Git diff and reliable reviewer identity remains outstanding. This diagnostic is separately named native-quality, not a roadmap replacement. ROADMAP and foundation plan are unchanged.

## Treatment and reproducibility
Reuse exactly `.validation/vnext-00c-20261216T073835Z/inputs/manifest.json`, all six Git repositories and original public requirements. Fixed order C01–C06, one native review each, no retry, warmup, smoke inference, oracle execution or model repair call. Verify manifest revisions, trees, source/requirements/diff hashes before execution; preserve original selection and oracle labels. Never execute target imports, tests or probes. Reviewer only reads pinned Git content.

Current accepted production projection includes all current core/cli modules, config.py, pyproject.toml, uv.lock and required runtime resources, with each byte bound to the accepted607-entry manifest. Exclude tests, docs, evaluation labels, old answers and their Git blobs. Do not reuse the old175-file reviewer projection. Do not mount host .git. Until separately authorized checkpointing, use minimal label-safe Git metadata for base873ba37 plus actual modified runtime bytes, accurately reporting dirty source. External manifest hashes establish candidate identity; base commit alone does not. Missing Git metadata is unacceptable because current _provenance ignores exit codes and can misleadingly report clean. Do not synthesize a commit or stage an index during this preparation.

Use original native `cli.main review-local`, whose ReviewRuntime owns real agent calls. No injected callbacks or historical responses. Minimal runpy wrapper invokes cli.main under existing diagnostics.capture and exports sidecar in finally, preserving SystemExit. CLI has no diagnostics flag. Build this narrowly scoped supervisor/wrapper after approval, validate boundaries without inference before first case, and seal its exact bytes before forwarding any POST. Do not reuse old inside.py wholesale: it contains smoke and executable oracle actions. Old execute.py supplies isolation/broker structure, not permission to run its old actions. This is a design/command specification, not an already executed harness.

Generate exact CLI argv per case from sealed manifest; machine-readable arrays are in `commands.json`. In the isolated namespace the invocation is:

```text
.venv/bin/python -m cli.main review-local --repo /inputs/C01/repo --base 0282f72680334c55441ea6acc36e702b9f44d9ad --head 9d9b185050c14621d4528b422f8b62432d2b6759 --requirements /inputs/C01/requirements.json --requirement-strategy investigate --max-requirements 8 --bundle-max 4 --agent-max-steps 4 --json-output /artifacts/result.json
```

Diagnostic wrapper runs the identical argv via runpy; no product request/configuration changes. Keep native system instructions, schema, temperature0, context8192, stage output caps400/1100/1400, original scheduling and shared12-call/120000-prompt-character/300-second admission budgets. Accepted transport and qualification naturally change request contents/counts; fresh answers must come from actual corresponding requests. No request equality claim against00C and no ordinal answer matching.

## Isolation and exact bounds
Use original corrected Bubblewrap profile: unshare-all including network; nonroot uid/gid1000; drop ALL capabilities; disable/assert nested user namespaces; die-with-parent; clear environment. Mount production projection at canonical repository path read-only, venv and Python base read-only, frozen inputs read-only, /usr read-only, private proc/dev,512MiB /tmp and one private case artifact directory writable. Protect every exposed source alias, including any beneath writable artifact roots. No host HOME, credentials, Docker socket, evaluator directory or broad repository mount. Direct network is unavailable; private loopback relay connects only to model-only Unix broker.

Resource command prefix:
```text
prlimit --as=3221225472:3221225472 --cpu=300:300 --nproc=256:256 --nofile=512:512 --fsize=33554432:33554432 --core=0:0 bwrap
```
The supervisor applies absolute monotonic deadlines:160seconds per upstream request,600seconds per case,3900seconds entire controller including setup/metadata. Existing provider120second timeout is unchanged. urllib inactivity timeout alone is insufficient; terminate upstream worker at absolute deadline.12 POST attempts/case,72 total, counting failures before forwarding. No automatic retries.8MiB captured case log,2MB request/response body,32MiB individual file,3GiB reviewer address space,300CPU seconds/case,256processes,512descriptors. Model server/GPU memory is outside these reviewer limits and must be reported separately; unavailable peak usage stays unknown. No invented token ceiling: collect actual prompt/completion usage, null when absent.

Cleared environment restores only original PATH/VIRTUAL_ENV/PYTHONPATH, private HOME/CODETURTLE_HOME, offline/no-download uv settings, no-bytecode, Git no-system/no-global config and safe-directory, locale, LLM_BACKEND=ollama, OLLAMA_MODEL=qwen2.5-coder:7b, OLLAMA_CONTEXT_TOKENS=8192, OLLAMA_BASE_URL=http://127.0.0.1:11434, EXECUTE_TESTS/INSTALL/NETWORK=false, GRAPHIFY_ENABLED/NEO4J_ENABLED=false. No risk analyzer activation.

Broker permits metadata GET /api/version,/api/tags,/api/ps and POST /api/chat only, fixed upstream, no proxy/redirect/model pulls. Verify exact model and context/options against existing stage settings without rewriting payloads. Record every attempted request, raw bytes, response/error, timestamps, usage and hashes. Repeat metadata checks before/after cases without generation. Stop entire run on source/input/digest/config drift, isolation failure, unauthorized route, count/deadline/resource violation, controller error or lost artifacts. Preserve failure and mark remaining cases NOT_ATTEMPTED. Ordinary analytical partial results continue through the six cases. No target-code execution under any outcome.

## Evaluation and baseline table
Evaluator alone reads original annotations after prediction artifacts are sealed. Read historical2.4 JSON as generated; do not run old evaluate.py, which asserts zero findings and old SHA, or reinterpret baseline through current compatibility adapters. Match one-to-one by root cause, trigger, observed failure and compatible location/attribution. Classify unmatched findings independently as additional valid defect, incorrect, duplicate or UNKNOWN; scoped controls are not universal clean repositories.

Recall=matched gold/3; missed gold=3-matched, with unavailable cases separately marked. Precision is null with zero predictions. Unresolved adjudication means point precision UNKNOWN; publish known counts and bounds. Additional valid defects do not inflate frozen-label recall. Mechanical citation/protocol success is distinct from semantic correctness. Correct source quotes alone do not prove entailment.

| Case | Baseline matched/missed | Health / policy | Calls | Prompt/completion tokens | Seconds | Fresh |
|---|---|---|---:|---:|---:|---|
| C01 |0/1|partial/COMMENT|5|6742/1245|69.319|NOT_ATTEMPTED|
| C02 |0/1|partial/COMMENT|4|6766/834|49.881|NOT_ATTEMPTED|
| C03 |0/1|partial/COMMENT|5|6687/1183|66.761|NOT_ATTEMPTED|
| C04 |N/A scoped control|completed/COMMENT|2|2369/658|42.847|NOT_ATTEMPTED|
| C05 |N/A repair control|partial/COMMENT|5|7787/1295|79.843|NOT_ATTEMPTED|
| C06 |N/A scoped control|completed/MERGE|3|3626/766|66.142|NOT_ATTEMPTED|
| Total |0/3; precision null; recall0|2completed/4partial;1MERGE/5COMMENT/0blocking|24|33977/5981|374.793|NOT_ATTEMPTED|

The machine-readable worksheet includes fresh columns for hypotheses, candidates retained, qualification admitted/rejected/unresolved with reasons, evidence available/gaps/authentication, verification attempted/protocol valid/semantically correct/refuted/unresolved, promotions, matched/missed/unmatched/adjudication, review health/policy, calls/errors/tokens/latency and branch-specific first loss with artifact references. Unknown counts remain null.

C01/C03 baseline native discovery assessment loses the lead, while requirements recover a candidate lost at final validation. C02 native imprecise hypothesis/proof loss and separate requirement citation failure are distinct branches. C05 incorrect requirement concern is not a missed gold defect. Preserve C04 completed/COMMENT discrepancy. Trace discovery → qualification → evidence resolution → independent verification → authenticated disposition → promotion → deterministic policy; do not collapse an earlier recovered loss into the final first-loss stage.

## Interpretation and limitations
More retained candidates alone is not improved correctness. More matched defects with authenticated semantically correct verification suggests diagnostic improvement on these development examples. More unsupported findings suggests a precision problem. More explicit partial outcomes can expose previously hidden uncertainty. No change can mean remaining reasoning/evidence/verification loss; inspect branch traces rather than claiming transport failed. A failure/timeout is availability evidence, not reasoning evidence. Compare cold-load latency explicitly; selected model was unloaded at preparation. One six-case stochastic run cannot isolate causal contributions of01.1/01.2/01.3, establish significance, general recall, production readiness or held-out quality.

## Independent review and next action
Focused read-only native_protocol_audit and roadmap_quality_audit reconciled original protocol, bounds, provenance risk, remaining tasks, matching and baseline metrics. Their cautions are incorporated. No production changes, inference, target execution, stage or commit occurred. Approve only the bounded six-case native experiment described here; checkpoint execution remains separately authorized. Build/seal supervisor and validate boundaries before any approved inference. Preserve all attempts and stop after evaluation; do not start another phase.
