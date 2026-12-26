# Four-case post-overhaul evaluation

**PARTIAL.** The offline broker and eight canonical runtime round trips qualified. OpenAI metadata returned HTTP 401 `expired_secret_key`. The private replacement form timed out. No generation request was sent. All four native cases remain operationally unattempted and analytically unassessed. Native precision, recall, defect recovery, cache use, token counts and latency are undefined.

Reviewer freeze `a477be3dfa86dcc33b25e2dc10931801da168de5`, tree `64595e7b69807f5a099591ee1b21d57915cc6c8c`, on `vnext/01d-input-identity`. The 777-entry projection and prior qualification artifacts reauthenticated. This task changed the experimental harness and engineering records. The committed reviewer and production policy are unchanged. No target repository code was executed. No staging, commit, push, consolidated change or publication occurred.

## Broker qualification

The batch broker (private validation artifact retained locally) accepts the canonical gateway's prepared request through a local Unix socket. It validates Sol, low effort, the request format, prompt and output limits, no storage and disabled truncation. The isolated reviewer has no real credential. A serial outer authority durably records the case reservation and exact request digest before a send, then reconciles the provider response before accepting another. The reviewer also keeps its production gateway ledger. A broker refusal can appear as a failed provider attempt in that shadow ledger. The outer journal identifies whether a wire transmission occurred and governs any next case.

The broker enforces the 12-request and 300-second per-review limits, per-case caps and the [private account amount omitted] aggregate. Admission uses the frozen UTF-8-bytes/3 estimator on the full serialized body and reserves the highest priced supported cache-write bucket plus the full output allotment. This is an estimate. Reconciliation checks the model, service tier, input/output counts and cache buckets, including nested 30-minute and 12-hour writes. Missing or unpriced usage retains uncertain authority and stops the batch. An input, output or dollar shortfall records any known charge and stops the batch. A cap denial before a send can stop only that case when the aggregate ledger remains safe. A request-body digest cannot be sent twice within one case. The fixed HTTPS transport has no redirect or resend path and checks the deadline and peer again after TLS setup. On an abrupt stop, raw wire captures and the durable journal survive. An unfinished reviewer result may be absent. A native run directory cannot be resumed automatically.

All **17 broker tests passed**. They covered simultaneous single-slot reservation, serial reconciliation, duplicate requests, both cache-write lifetimes, malformed and missing usage, unpriced tier/model, token and dollar shortfalls, cancellation before and after reservation, late TLS, in-flight timeout, aggregate exhaustion, the 13th request, persistence failure and retention of an earlier settled result during a later transport failure. A read-only reviewer identified a post-reservation disconnect risk, the missing post-TLS deadline check, overly permissive usage defaults and whole-repository mount scope. The final harness addresses these and keeps the abrupt-result limitation explicit.

Commands and outcomes, from the project root:

```sh
.venv/bin/python -B .validation/post-overhaul-batch/inputs.py
.venv/bin/python -B .validation/post-overhaul-batch/run.py exploration
.venv/bin/python -B .validation/post-overhaul-batch/run.py proof
.venv/bin/python -B .validation/post-overhaul-batch/qualify.py
.venv/bin/python -B .validation/post-overhaul-batch/run.py native
```

The first four commands exited 0. The native launcher exited 2 at metadata preflight, before creation of a native run directory. Initial offline attempts are preserved. They exposed an overly broad home-path assertion and a bare Git directory that the runtime could not use as a worktree. The final runs used object-only worktrees and passed the reviewer namespace checks on every case. A qualifier assertion initially expected a different spelling of the discovery protocol. The final check uses the actual `semantic` value. The two original broker arithmetic assertions were corrected to the independently calculated 531,000 nano-USD for the synthetic usage fixture. Qualification seal (private validation artifact retained locally) · Broker test log (private validation artifact retained locally)

## Source authentication and model separation

Only two exact commits and their validated tree/blob objects were mounted per case. The mount uses a minimal Git config and has no working source checkout, remote refs, benchmark harness, evaluator labels or fetched PR discussions. The process has no general network and can reach only the broker socket. The evaluator reads annotations separately after transport capture. The artifact manifest binds the reviewer, dependency lock, installed distributions, both revision trees, every source blob, scorer and protocol. Ragas was authenticated against its existing freeze. Dask is the initial PR revision and its only changed path is `dask/base.py`. The later Dask revision was excluded.

| Case | BASE | HEAD | Unique verified blobs |
| --- | --- | --- | ---: |
| Falcon #2540 | `4f8596c` | `27b721b` | 408 |
| Metaflow #2441 | `a7e34cb` | `dab31a7` | 731 |
| Ragas #2331 | `49f47f1` | `3e3a64e` | 501 |
| Dask #12144 initial | `cd5e429` | `df98424` | 608 |

Full source freeze (private validation artifact retained locally) · Authentication log (private validation artifact retained locally)

## Canonical execution and Graphify contribution

All eight cells ran the production semantic runtime through the prepared OpenAI wire boundary. The first arm requested navigation from the submitted packet. The second generated a synthetic mechanical hypothesis, entered investigation, delivered one proof request per case and abstained. Production verification and policy remained enabled. The scripted abstentions yielded no typed candidate and no independent verification attempt. These are workflow results with no native reasoning or defect verdict. Each case had one bundle in both arms. Two-worker capacity was enabled. The observed bundle worker and transport overlap were both zero on this four-case dataset.

| Case | Graph files / omissions per side | Graph calls / returned leads, explore → proof | Lexical calls / matches, explore → proof | Graph-derived wire observations, explore → proof | Witness lines on wire, explore → proof |
| --- | --- | --- | --- | ---: | --- |
| Falcon | 200 / 65 | 4 / 0 → 18 / 9 | 4 / 34 → 15 / 129 | 0 → 1 | 25/40 → 25/40 |
| Metaflow | 200 / 278 | 17 / 18 → 13 / 12 | 10 / 107 → 10 / 107 | 0 → 0 | 48/165 → 48/165 |
| Ragas | 200 / 34 | 9 / 36 → 7 / 30 | 7 / 124 → 7 / 124 | 0 → 0 | 38/103 → 45/103 |
| Dask initial | Both sides degraded | 0 / 0 → 0 / 0 | 11 / 135 → 10 / 134 | 0 → 0 | 31/46 → 31/46 |

Graphify actually loaded both revisions on Falcon, Metaflow and Ragas. Falcon's one graph-derived observation was the changed API operation referenced by changed tests. It did not recover the missing unchanged test window. Graph neighbors returned several leads in Metaflow and Ragas. Those leads yielded no trace-attributed graph observation on the wire. Exact source overlaps with lexical matches and without graph observation IDs numbered 0, 0, 2 and 3 in the exploration arms, and 0, 0, 1 and 2 in the proof arms. These counts represent associated wire observations. Shared AST validation, fallback and reusable source make unique causal attribution unavailable without a matched treatment comparison. Prior lexical controls for Falcon and Metaflow are preserved under the previous protocol.

Dask's standalone extraction built both artifacts from 115 files per side, omitting 248. Each projection was just under 2 MB. The exact canonical ephemeral preload reproduced `retrieval_deadline` on both sides at about 7.50 seconds. Standalone cold build took 6.76 and 5.58 seconds per side when run sequentially with the longer standalone allowance. The canonical failure is a bounded cold-preparation issue. The team made no cap or timeout change during this freeze. Dask cold deadline trace (private validation artifact retained locally) · Standalone Graphify receipts (private validation artifact retained locally)

| Case | Serialized packets, explore / proof arm | Local queries, explore / proof | Packed prompt characters, explore / proof | Wall seconds, explore / proof |
| --- | ---: | ---: | ---: | ---: |
| Falcon | 4 / 5 | 9 / 33 | 87,480 / 109,160 | 10.0 / 12.3 |
| Metaflow | 3 / 3 | 27 / 23 | 64,266 / 63,703 | 11.4 / 11.6 |
| Ragas | 2 / 3 | 17 / 14 | 87,390 / 50,390 | 8.0 / 7.9 |
| Dask initial | 3 / 2 | 12 / 10 | 45,911 / 34,313 | 12.9 / 12.9 |

Packed characters reflect the review budget's recorded attempts. Ragas made four local review reservations in the exploration arm. The broker forwarded two distinct bodies and denied a duplicate. The raw trace retains the mismatch. The same arm shows a captured Ragas source read that was omitted before a subsequent serialized prompt. Falcon and Dask delivered a directed graph lookup outcome followed by a directed source read. Metaflow retained an undelivered graph source result and a later deferred lookup. All four proof packets contained at least one complete directional operation pair verified against their pinned Git bytes. The metric files retain per-request AST symbols and ranges, graph anchors, lexical matches, source evidence IDs, role/capture/delivery outcomes, adaptive tier changes and context omissions. There were zero invalid scored source anchors. Exploration metrics (private validation artifact retained locally) · Proof metrics (private validation artifact retained locally)

## Native matrix and financial reconciliation

| Authorized order | Scope | Case ceiling | Native status | Known new charge |
| --- | --- | ---: | --- | ---: |
| Falcon #2540 | Introduced public API regression | [private account amount omitted] | Unattempted | [private account amount omitted] |
| Metaflow #2441 | Introduced cross-file behavioral regression | [private account amount omitted] | Unattempted | [private account amount omitted] |
| Ragas #2331 | Intentional runtime-name repair | [private account amount omitted] | Unattempted | [private account amount omitted] |
| Dask #12144 initial | Public RGB-byte refactoring scope | [private account amount omitted] | Unattempted | [private account amount omitted] |

The owner confirmed [private account amount omitted] available credit and [private account amount omitted] aggregate admission authority, with [private account amount omitted] intended reserve. Historical expenditure of [private account amount omitted] is distinct. New measured charges and outstanding reservations are [private account amount omitted]. Synthetic reconciliation totals in both arms are fixture arithmetic and incurred no charge. Native outcome matrix (private validation artifact retained locally) · Metadata receipt (private validation artifact retained locally)

| Case | Discovery reserves seen across scripts, at 12h stress | Captured proof reserve | Maximum previously settled spend before that proof |
| --- | ---: | ---: | ---: |
| Falcon | [private account amount omitted]–[private account amount omitted] per call | [private account amount omitted] | [private account amount omitted] |
| Metaflow | [private account amount omitted]–[private account amount omitted] per call | [private account amount omitted] | [private account amount omitted] |
| Ragas | [private account amount omitted]–[private account amount omitted] per call | [private account amount omitted] | [private account amount omitted] |
| Dask initial | [private account amount omitted]–[private account amount omitted] per call | [private account amount omitted] | [private account amount omitted] |

Each first captured request fits its ceiling. The proof arm sums of stress reservations are about [private account amount omitted], [private account amount omitted], [private account amount omitted] and [private account amount omitted] respectively. Those are cumulative estimates if every request fully used its reservation. The serial broker instead uses actual settled charges plus the next reservation. Falcon's previous discovery alone charged [private account amount omitted], slightly above the [private account amount omitted] headroom needed to reserve this proof packet after four similar calls. Falcon reaching proof is borderline. Metaflow has plausible headroom after two discovery calls. Ragas and Dask can plausibly complete a scoped review with few calls, and both are sensitive to exploration or proof expansion. The Dask proof reservation leaves [private account amount omitted] for all earlier calls. No cell can be assured of full completion. Independent verification would add a separate reservation. A 22,500-byte serialized example with its 96 output-token limit reserves [private account amount omitted] at 12-hour stress. No such verification request was captured in the scripted cells. Per-request estimates (private validation artifact retained locally)

## Stage losses and next experiment priorities

These are offline evidence losses. Correctness of raw hypotheses, candidate precision, investigation findings and allegations against the controls require a native result and separate adjudication. The evaluated controls are scoped. The two positive roots remain unattempted. There is no analytic miss or incorrect allegation to count yet.

1. **Metaflow public caller and URL/range contract.** Both public windows were indexed and their definitions exist. Neither entered capture. The 18-line dispatch witness delivered by the earlier script also remained absent in these arms. Prior source tracing found the gap through a nested callback and subprocess dispatcher before it could reach the changed operation. In `core/review/navigation.py` and `context_selection.py`, test a bounded extension that preserves exact command, dispatch key, nested callback and caller candidates as contextual leads with uncertainty. Use a generalized callback/CLI fixture that has both a matching literal dispatch key and a dynamic alternative. Measure complete public-operation windows recovered at the same query and prompt limits.
2. **Falcon unchanged test.** The indexed test node has no edge through the fixture-provided attribute to the API method. Lexical search selects the earlier assertion in the same file. In `core/input/impact.py`, test bounded selection of distinct enclosing scopes per file, alongside the existing rank. Add a two-test-file fixture with early and later assertions plus ambiguous fixture receiver provenance. Measure the second complete test window and require unresolved receiver attribution to stay explicit.
3. **Ragas repair context and directed delivery.** The defining class and documentation windows never reached capture. A separate directed read was captured but was omitted at packing. Use a small fixture in `core/agent/semantic.py` and `core/review/context_selection.py` where a cross-file runtime import distinguishes a repair from a regression. Check whether a single authenticated response to the latest tool request survives when optional duplicated context reaches the packet cap. Measure source-response delivery and distinct request bodies.
4. **Dask cold graph latency and same-file caller context.** The default cold graph missed its deadline, yet lexical/AST recovered both changed operations. The 15-line scoped public caller window remained uncaptured. Measure an authenticated prebuilt artifact against the exact same snapshot and query budget via `core/repository_knowledge/graph_artifacts.py`; exercise partial, stale and unavailable artifact controls. Then test same-file caller selection with multiple arithmetic helpers in `core/review/context_selection.py`. Measure both latency and whether the missing public window is actually acquired. Recovering the graph alone does not demonstrate a witness gain.

The key distinction for interpreting the run is whether source is absent, indexed without an edge, found without capture, captured without delivery, or delivered without a correct downstream claim. The current evidence supports the first four distinctions at individual boundaries. It cannot yet identify a native reasoning or verification failure.
