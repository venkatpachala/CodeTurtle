# R8–R10 — Investigation, proof scheduling and source tools

Submitted for owner acceptance. Implementation base `8a2242ae586102e6c13114bec845b318fc5aaebb`. The developer preview and historical native evaluations remain separate qualification records. This work used inert pinned Git fixtures and scripted responses.

## Historical failure mechanisms

| Case | Archived first loss | Qualification consequence |
| --- | --- | --- |
| Falcon | Two discovery responses consumed case headroom before the next request. The independent broker declined that reservation. The requested caller lookup left no execution record. | Two evidence admissions and no proof response. The new ordering can protect a proof opportunity. The archive cannot establish what an earlier proof would have concluded. |
| Metaflow | Each revision supplied a complete `S3Ops.list_prefix` body with unresolved attribute, decorator and call dependencies. The resolver recorded two incomplete path requirements and two incomplete observation references. The related-test request got `invalid_graph_entries`. | All four obligations still apply to the historical trigger. A complete function is available, while bounded evaluation of the supplied invocation remains unsupported. The historical supporting proof produced no candidate. |
| Ragas | Receiver resolution was ambiguous. Its result did not reach a follow-up. The import request never ran and the next reservation was denied. | The new tool record explains deferral and failed delivery. Repair recognition still needs appropriate import evidence and model judgment. |
| Dask initial | Both graph sides degraded; complete helper bodies reached discovery. The model misinterpreted equivalent formatting. | This is a reasoning bottleneck. No allegation was made in the reviewed scope. |

Across the archived four cases, discovery matched two annotated roots, one proof supported a violation, and no candidate or finding reached independent verification. Graphify supplied 42 leads, two local graph-attributed observations and zero graph-attributed observations at the provider boundary. These remain exposed development observations. [Frozen historical report](20261226-post-overhaul-native-results.md).

## Implementation

- **R8** — `core/review/investigation.py` owns `ObligationScope`, source reuse, lifecycle and withholding. Each ID includes the hypothesis and root, snapshot, directional revision, path, operation, role, source range, expected scope and evidence reference where applicable. `core/review/evidence_transport.py` independently replays exact operation scope. A complete same-revision file can replace a physical partial reference inside its uniquely identified function when the lexical closure check supports it. The original observation remains truncated in the ledger. A concrete direct invocation can defer only local coverage obligations to final verification when authenticated BASE and HEAD outcomes agree with the proposed transition. Unresolved caller, authority and dependency questions remain applicable when the invocation is unsupported. Typed candidate formation is followed by the existing strict verifier.
- **R9** — `core/agent/semantic.py` registers unique scoped hypotheses before spending directed retrieval for them. One authenticated two-sided operation pair per adaptive bundle can receive proof priority ahead of the next discovery packet. Discovery then resumes within existing limits. `core/agent/bundle_agent.py` adds the schedule record. `core/runtime/review_runtime.py` prices native final and contract verification through the same gateway. `core/review/budget.py`, `core/gateway/gateway.py`, `core/gateway/spend.py` and `core/gateway/providers/openai_provider.py` share non-reserving prepared-request advice and the existing atomic reservation protocol. An unsent reservation is released if cancellation or deadline is detected during the last admission check. After possible transmission, reconciliation or the existing uncertainty path owns the reservation.
- **R10** — `core/review/source_tools.py` tracks validated request, origin, snapshot, actual work, physical capture, outcome and delivery independently. Distinct origins can reuse the same observation with zero new queries or spans. Same-origin duplicates and competing requests get terminal records. Lookup errors can inform a bounded follow-up. Invalid parent assessments do not authorize an attempted lookup. `core/review/context_selection.py` records exact packing omissions and keeps directional required evidence ahead of navigation responses. The semantic runtime confirms full-packet equality after completion, including source bytes and revision. Provider failure can leave transmission unknown. `core/repository_knowledge/snapshot_graph.py` preserves graph edges when lexical results share a location. Exact follow-up reads can carry the earlier graph lead separately from their source provenance.

Example. A model assessment asks for an unchanged caller while alleging that a removed guard changes `size(None)`. The tool reads the HEAD Git blob, authenticates the observation, and attaches it to the requesting unit. The proof packet contains both operation sides, the caller result and the original authority when available. The proof response selects existing source spans. The canonical verifier still reauthenticates the candidate and determines what can be verified. In the scoped positive fixture, it independently confirms the local guard defect and reports a nonblocking medium finding. The missing-caller control returns a failed lookup result to the proof step and remains unresolved.

## Budgets and authority

| Owner | Existing limits and responsibility |
| --- | --- |
| `SnapshotLeadRetrieval` | One shared local budget. Development profile starts at 16 queries, 80 spans, 100,000 characters, depth 2 and may expand up to 64, 256, 500,000 and depth 4. Directed lookup, repeat suppression and snapshot caching share that budget. |
| Restricted Graphify | Existing source projection, one extraction worker, 2 GiB address-space, 60 CPU seconds and 120 seconds wall. Structural edges carry artifact and source identities and remain navigation leads. |
| Semantic packer | Default 22,000 serialized prompt characters. Existing per-stage output caps of 1,100 for discovery and 1,400 for proof. Original six-line citation scope and source caps still apply. |
| `ReviewBudget` and supervisor | Default 12 model calls, 120,000 aggregate prompt characters, 300 seconds wall, and three final verification attempts/survivors under their existing checks. At most two concurrent analytical workers use common authority and independent evidence views. Source-rule verification can be deterministic. |
| Gateway and spend ledger | Prepare exact body and schema, estimate from serialized UTF-8 bytes with no assumed cache hits, then reserve atomically under lane and overall limits. Settle from reported usage. Missing, unpriced or greater-than-reserved usage stops authority according to the existing safeguards. The case broker can independently refuse admission. |

Advice reads ledger headroom in constant time after serializing/pricing the request. Source reconciliation indexes complete observations by side, revision and file hash, then checks source references and parses each applicable replacement once per invocation. Independent review distinguished financial admission, transmission, completion and semantic delivery. These are separate events.

## Offline results

| Matched probe | Integrated base | R8–R10 |
| --- | --- | --- |
| Partial HEAD reference with authenticated compatible full file | 6 obligations, 1 unresolved transport obligation, 0 candidates | 5 obligations, 0 unresolved transport obligations, 1 candidate still subject to verification |
| Ready proof and remaining discovery | Second request was discovery | Second request was proof. Discovery resumed. |
| Injected unaffordable proof | Historical shape modeled separately | Recorded `spend_lane_limit`, 0 proof transmissions, discovery retained permission to proceed. |
| Competing navigation | 2 returned requests, 1 terminal row, 1 capture and delivery, 3 local queries | 2 terminal rows including 1 explicit deferral. Same capture, delivery and query counts. |
| Positive caller delivery | 1 root, 2 requests, 1 tool result on wire, 1 candidate, 1 independently verified finding | Same. Proof prompt 18,285 → 18,384 characters. |
| Missing-caller control | 1 root, 2 requests, 1 failure result on wire, 0 candidates/findings | Same. Proof prompt 11,140 → 11,159 characters. |

The positive and missing-caller controlled runs used identical scripted decisions on both builds. They exercise the canonical path and show no finding lift on those two fixtures. The positive caller was relevant context for the local claim; the fixture does not establish the caller was necessary to verify it. A separate canonical probe built both graph sides with restricted Graphify and delivered a graph-origin unchanged caller from `graph_neighbors` into the actual proof HTTP body. The same fixture's `find_callers` route reported AST origin. Injected-edge tests separately exercised provenance across an exact follow-up source read. Parallel scripted worker tests and a separate atomic reservation race qualify distinct mechanisms. No aggregate runtime gain is inferred from one matched fixture run.

In a shape-only Falcon counterfactual, the frozen proof-shaped request reserved about $0.05691 under the historical broker estimate. Adding it after the first reported discovery would have reserved about $0.08136 in total under the $0.10 case limit. Adding it after both discoveries would have required about $0.10668. These are broker estimate counterfactuals with fixed request shape. The application estimate uses a separate pricing treatment and can report capacity when the broker refuses.

## Independent review and remaining limits

Independent source and evaluation reviews confirmed the final verifier still rejects unresolved required transport before source rules, approved execution or model verification, and that advice cannot replace serialized financial reservation. Findings drove fixes for same-worker cross-origin reuse, tool work before hypothesis admission, preservation of authenticated capture on late cancellation, rejected parent responses, and exact withholding reasons. Evaluation reviewed the archived denominators and distinguished local headroom estimates from broker decision receipts.

R8 remains partial for open-ended dependency closure. A second proof turn can inspect newly captured lead bytes but keeps the original selectable operation spans and evidence authority unless the existing role path independently satisfies the obligation. R9 applies one priority opportunity per bundle. It makes no financial earmark for final verification and does not score all ready hypotheses by expected analytical value. A lead found ineligible during early proof admission does not get a second automatic attempt. Hard cases may still lack an affordable proof or suffer uneven allocation across parallel bundles. R10 can confirm exact feedback in a completed provider round trip; without a response, some transports cannot establish receipt. Graph extraction coverage, true dynamic dispatch, exact provider token parity, durable cross-process financial enforcement and hard interruption of synchronous provider work remain unqualified.

A concrete learning check is to explain why a complete function body can leave the module's dependency coverage open, how advisory and atomic financial admission differ under concurrency, and why a captured source ID cannot establish delivery without checking the serialized packet. Each boundary has an independent consumer and failure outcome.

## Upstream design references

- Alibaba Open Code Review uses source-side tools, bounded related-file work and explicit tool completion. [Pinned implementation](https://github.com/alibaba/open-code-review/tree/0ec4f613d66e1d291b7d424f154235bebafc58bb).
- Aider keeps a compact symbol/navigation map and budgets its representation. CodeTurtle keeps exact source separate from map summaries. [Pinned repository map](https://github.com/Aider-AI/aider/blob/5dc9490bb35f9729ef2c95d00a19ccd30c26339c/aider/repomap.py).
- OpenHands SDK separates pending tool actions, confirmation and execution observations. The tool lifecycle here uses a closed read-only registry and canonical source authentication. [Local conversation implementation](https://github.com/OpenHands/software-agent-sdk/blob/main/openhands-sdk/openhands/sdk/conversation/impl/local_conversation.py).
- Claude Code documents pre-tool admission and post-tool hooks as distinct events. This is a public interface observation. [Hooks reference](https://code.claude.com/docs/en/hooks).
- Installed Graphify `graphifyy 0.9.50` remains pinned to upstream `43d54acbfa9e731f7a592bb582c1f4b9d48ed73e`. Scope and direction remain explicit. [Accepted extraction record](02A-20261218-feasibility.md).

## Next qualification gate

Freeze the exact reviewer tree, effective configured model and reasoning setting, pinned Falcon and Metaflow source and a Ragas repair control as budget permits. Seal the scorer and annotations outside the review process. Repeat the existing combined profile and rules. Record attempted and returned calls, proof admission and broker receipt, candidate fate, unresolved roles, verification loss, request-side evidence, latency and provider-reported usage. Stop on missing or unpriced usage, price shortfall or insufficient authority. Compare descriptively to the archived exposed runs.

Illustrative planning estimate for a Falcon-first diagnostic is $0.08–$0.11 from the historical first-discovery amount and one to two further roughly $0.03 estimated requests. Check the prepared bodies, current pricing and remaining authority before proposing any cap. The broker's existing reserved headroom may be higher. Additional cases need separately priced, explicitly authorized ceilings. No native run was started. Native analytical quality and the earlier precision/recall gate remain unqualified. R11–R13 entry depends on discriminating remaining first losses from focused native traces. No later analytical phase began.

## Validation and commits

Focused integrated suite — **179 passed**, exit 0. It covered the four new regression modules and existing semantic, exploration, parallel review, policy reporting and verification quota tests.

Clean detached code projection `08d2cad56c7f3777ff764e51ab18005071b94584`, tree `baabeceb9b667732ff64314367579cee8fae16ce`, 859 entries. Run via `CT_MEASURE_EXTRACTION=1 python3 <receipt-dir>/validate.py <clean-checkout> -q -rs` using managed Python 3.12, the existing locked environment, Bubblewrap with cleared environment, read-only source and Git objects, isolated network, and fresh writable fixture/artifact directories. **1,599 passed, zero failures or errors, 21 unchanged skips**, exit 0 in 128.80 seconds. Forty additional regression executions, with no removed tests. The skips were five live Docker tests, three dedicated frozen evaluation modules, six 00C replay mounts, one pre-implementation source mount and six frozen diagnostic inputs.

The initial archive-only validation gave two failures and two setup errors in Git identity tests because the archive omitted checkout metadata. It was superseded by the same tree in a verified clean Git checkout. One focused rerun also exposed reused test artifact directories; rerunning with fresh per-invocation directories resolved those fixture collisions. Commands, exact membership, failure logs and matched probe outputs are retained locally in `.validation/r8-r10-20261226` with checked SHA-256 hashes. The subsequent documentation commit carries the recorded result.

- `6e1ad5f` — fix(gateway): coordinate stage-aware financial admission and reservations
- `87cfa0c` — feat(agent): trace repository tools and preserve authenticated results
- `08d2cad` — feat(review): resolve scoped evidence and schedule proof-ready hypotheses
