# Post-overhaul analytical validation

**PARTIAL.** The requested native batch remains unattempted. A metadata-only OpenAI request for the configured `gpt-6.2-sol` returned HTTP 401 with `expired_secret_key`. The secure credential form timed out. No model requests went out, no charges were incurred, and no findings were published. The four case outcomes are operationally unattempted. Native precision and recall have no adjudicated denominator.

## Reviewer and input identity

The offline evaluation reused the sealed 777-entry committed projection of `a477be3dfa86dcc33b25e2dc10931801da168de5`. The reviewer was isolated from the working checkout, network, credentials and scorer. The two archived Git inputs were reauthenticated against both tree manifests and all unique blob hashes. The separate evaluator checked exact line bytes, side, revision, file hash and observation identity in the serialized OpenAI requests. The frozen comparison settings use Sol with low effort, canonical combined retrieval, AST analysis, adaptive retrieval, directed tools and normal proof and policy. No application code or production limits changed.

## Missing witness traces

- **Falcon, BASE, `tests/test_query_params.py:102–116`.** The file is available, selected under the default cap, and has an extracted `test_default` node at line 102. Graphify emits the call to `simulate_request` at line 106. It does not emit an incoming edge to the changed method from the call through `resource.captured_req` at line 116. The receiver comes through fixture setup and an attribute. The graph queries return no lead for the test file. Lexical search reaches the file but keeps one representative hit per file and selects the earlier matching assertion at line 100. The caller relevance filter cannot establish the required relationship from the selected lead. No scored line from the missing window entered authenticated capture, admission or wire delivery. Increasing both projection limits leaves the trace and the coverage unchanged. The existing exact read and literal search tools supply routes for a reviewer to investigate such leads. The cause supports a future bounded comparison of multiple distinct lexical matches per file.
- **Metaflow, HEAD, `metaflow/plugins/datatools/s3/s3.py:707–751` and `:602–655`.** The file is available and selected under the default cap. Graphify extracts `list_recursive`, `_read_many_files`, `_url_and_range` and `_url`. It extracts `_url_and_range → _url` and `_read_many_files → _s3op_with_retries`. The preserved graph does not connect the nested public entry point through its callback and subprocess dispatch to the changed `S3Ops.list_prefix`. Queries seeded at the changed operation and its immediate context return no lead for the missing file windows. Automatic lexical lookup reaches the file on a generic `S3` match at line 62, away from both windows. The runtime retains an ambiguous decorated-member dispatch lead and the matching `s3op.py` dispatch window. Neither public window reaches authenticated capture or admission. The proof packet cap is downstream of the first failure. Resolving the full chain would require preserving the subprocess command, dispatch key, nested caller and URL callback as source leads with uncertainty.
- **Why the extra graph work yielded zero marginal witness coverage.** Default Falcon delivered one graph-derived observation with no unique annotated lines beyond lexical. Default Metaflow delivered zero graph-derived observations. Both missing paths were selected and had their definitions indexed. The missing relationships and fallback candidate selection explain the measured gap. Raising caps adds unrelated files and fails to recover any missing witness. There is no demonstrated basis for raising production caps or treating these dispatch patterns as established call bindings.

## Extraction and delivery measurements

Standalone probes crossed the default 200-file and 2 MB limits independently and together, using 480 files and 6 MB as diagnostic ceilings. They kept the extractor and remaining artifact and process limits unchanged. Timings include cold projection, extraction and validation. The two-side artifact column is actual persisted bytes.

| Case and configuration | Selected BASE / HEAD | Source MB BASE / HEAD | Cold seconds BASE / HEAD | Artifact MB |
| --- | ---: | ---: | ---: | ---: |
| Falcon default | 200 / 200 | 1.518 / 1.521 | 3.62 / 2.76 | 5.58 |
| Falcon bytes only | 200 / 200 | 1.518 / 1.521 | 3.26 / 2.90 | 5.58 |
| Falcon files only | 261 / 260 | 1.998 / 2.000 | 4.54 / 3.48 | 7.38 |
| Falcon both | 265 / 265 | 2.053 / 2.055 | 4.57 / 3.74 | 7.50 |
| Metaflow default | 200 / 200 | 1.958 / 1.960 | 4.32 / 3.78 | 6.90 |
| Metaflow bytes only | 200 / 200 | 1.958 / 1.960 | 4.25 / 3.71 | 6.90 |
| Metaflow files only | 212 / 214 | 2.000 / 2.000 | 5.29 / 3.75 | 7.01 |
| Metaflow both | 472 / 472 projected | 4.091 / 4.094 | 8.97 / 7.97 to failure | 0 |

A separate repeat preserved the underlying exception. Both sides exceeded the bounded extractor output. The child peak RSS in this repeat reached approximately 56 MiB. This was an output limit, with no evidence of memory exhaustion.

| Canonical scripted run | Graph / lexical queries | Delivered lines / complete windows | Wire requests | Wall seconds | Runtime peak RSS |
| --- | ---: | --- | ---: | ---: | ---: |
| Falcon default | 18 / 15 | 25/40, 4/5 | 4 | 10.67 | 109 MiB |
| Falcon expanded | 18 / 15 | 25/40, 4/5 | 4 | 11.98 | 128 MiB |
| Metaflow default | 13 / 11 | 66/165, 3/5 | 3 | 10.11 | 117 MiB |
| Metaflow expanded, degraded | 0 / 14 | 66/165, 3/5 | 3 | 10.04 | 69 MiB |

Both complete directional operations reached the same serialized request in all four cells. The unassessed script and the sealed admission runs establish transport and deterministic runtime behavior. They contain no measured native tokens, costs or reasoning outcomes. The four prior scripted admission probes reached proof and abstained. Unresolved and omitted context remained visible.

## Native admission and remaining setup

Owner-confirmed available credit is [private account amount omitted]. New authorized ceilings are Falcon [private account amount omitted], Metaflow [private account amount omitted], Ragas [private account amount omitted], and scoped initial Dask [private account amount omitted], with [private account amount omitted] aggregate and [private account amount omitted] intended reserve. Historical tracked expenditure of [private account amount omitted] remains separate. The unseen independently annotated case has no authorized expenditure.

Applying the existing three-byte estimator to actual serialized bodies, the 30-minute write price, and maximum reserved output gives approximately [private account amount omitted] per discovery request in these scripted runs. Falcon's four represented requests total [private account amount omitted], above the [private account amount omitted] ceiling if all reservations were charged. The broker must reserve before each send and reconcile actual usage before admitting another. Actual usage can release a reservation. A complete review within the case ceiling is uncertain. Metaflow's three represented requests total [private account amount omitted] before any further exploration or proof. That leaves about [private account amount omitted] headroom under the all-reservations-charged scenario. Ragas and Dask lack new canonical wire estimates. Their authorized maxima remain admission ceilings, with per-request reservations and no automatic replenishment.

The earlier Falcon broker demonstrates isolated serialization and serial financial reconciliation for its prior commit and lexical treatment. Its hard-coded reviewer, lane ceilings and treatment make it unsuitable as-is for this batch. A working Sol credential and an offline-qualified batch broker with the new per-case and aggregate ceilings remain necessary. The Falcon and Metaflow snapshots and scorer are frozen in this cycle. Ragas and Dask still need canonical runtime and source preflight before forwarding. Paid execution must stop on missing usage, unpriced usage, shortfall, financial uncertainty or exhausted authority. All four remain explicitly unattempted.

Artifacts are preserved in `.validation/post-overhaul/`. No evaluator annotations entered the reviewer namespace. No target code ran and no historical qualification or spend record was overwritten.

## Focused validation

With `CT_MEASURE_EXTRACTION=1`, the existing isolated supervisor ran these selections from the committed projection. Both commands exited 0.

```sh
.venv/bin/python -B .validation/engine/test_projection.py qualified tests/test_engine_retrieval.py tests/test_repository_exploration.py tests/test_source_recovery.py tests/test_snapshot_graphify.py tests/test_semantic_review.py -q -r s
.venv/bin/python -B .validation/engine/test_projection.py qualified tests/test_parallel_review.py tests/test_03c_admission.py tests/test_proof_batches.py tests/test_runtime_reliability.py -q -r s
```

The selections passed 169 and 64 tests respectively. They cover actual restricted graph extraction, provider-schema tools, iterative find-then-read and failed-read recovery, canonical runtime navigation, shared authenticated source reuse, independent worker overlap and partial failure, deferred proof work, and local and financial admission. The archive runs additionally exercised the actual prepared OpenAI wire serialization with a nonforwarding transport. A live broker and native worker behavior remain unqualified for this batch.

The practical distinction is between a file being indexed, a useful relationship being returned, a source observation being admitted, and those exact bytes reaching the model. Here the missing windows never became observations. Prompt packing cannot recover source that never reached capture.
