# OpenAI provider migration and bounded Sol baseline — 2026-12-20

Status: implementation and one bounded native baseline are complete for owner review. The graph-assisted arm was attempted and is not a graph comparison. Native analytical quality is not accepted. No commit, push, or `vnext/consolidated` update. Further paid calls are stopped: the remaining authorized spend is about [private account amount omitted], and the graph lane has about [private account amount omitted] left.

Base checkpoint remains `e2d559ca4f6ba90f083a880b364ce1bba249d2b1` on `vnext/01d-input-identity`. The 04A corrections stay unstaged and are not restaged here. Semantic discovery stays the default. The investigator experiment stays closed.

Artifacts: `.validation/openai-sol-20261220/`. These files, credentials, and experimental data stay out of any later clean commit.

## 1. Repository intelligence that actually runs

A vNext review resolves an immutable Git snapshot, then builds change units and a bundle. `ReviewRuntime` uses `GitSnapshotProvider` and `SnapshotImpactIndex`. For a native semantic plan it uses `SnapshotLeadRetrieval` in [core/repository_knowledge/snapshot_graph.py](../../../core/repository_knowledge/snapshot_graph.py).

`retrieval_mode` in [core/repository_knowledge/retrieval_profile.py](../../../core/repository_knowledge/retrieval_profile.py) chooses the profile:

- `auto` attaches graph leads only when `graphify_enabled` is true and `graphify_snapshot_artifact_dir` is non-empty. Otherwise it is lexical. This preserves the previous default.
- `lexical` is the experimental control and ignores `graphify_enabled`.
- `graph_assisted` requests the graph even if the flag is off. A missing or mismatched artifact records retrieval stage `degraded` / `graph_artifact_unavailable` and continues with lexical fallback. Missing edges stay limitations. They are not evidence that a caller is absent.

`SnapshotGraphProvider` loads a sealed artifact. Review does not build a graph. Artifact identity includes `snapshot_id`, revision, source manifest, provider identity, and extractor configuration. `snapshot.id` depends on the config passed to `GitSnapshotProvider.resolve()`.

One `query(..., providers="both")` calls `RetrievalBudget.reserve()` twice: once for the graph and once for lexical fallback. Defaults remain `max_queries=4`, `max_spans=20`, `max_chars=16000`, `max_seconds=30`, with leads sliced at 40. Two combined lookups exhaust the four query slots. Duplicate windows collapse by span key. Those caps were measured and were not raised. A combined lookup that looks cheap in query count is already two budget charges.

Context packing stays mandatory-first. The character cap is `settings.context_character_limit`, default 22,000, in [core/review/context_budget.py](../../../core/review/context_budget.py). The first Sol comparison kept that default so the model change is separable from a later budget change. Authenticated evidence, revision identity, and explicit omissions remain. The larger OpenAI window is not a reason to send the repository.

Static Python call-binding facts in `core/intelligence/call_binding.py` remain the 04A structural leads. They are not findings and were not reopened.

Qdrant (`core/knowledge_base.py`), Neo4j (`neo4j_enabled` default false), hybrid retrieval, and reranking are not imported by `core/runtime`. `add_repo.py` can use `RepositoryIntelligenceService`. That is not the vNext review path. No new vector database, embedding pipeline, or graph abstraction was added.

Historical Graphify qualification is unchanged: 40/50 relevant witnesses versus lexical 18/50 under the same budget, with strict relationship precision and complete-edge gates failed. Graphify remains a contextual lead provider.

## 2. OpenAI provider and configuration

The existing `AIGateway` now selects OpenAI through the rewritten [core/gateway/providers/openai_provider.py](../../../core/gateway/providers/openai_provider.py). It posts to `https://api.openai.com/v1/responses` with the standard library. The optional `langchain-openai` extra is not required. There is no second gateway.

`config.Settings` keeps Ollama as `llm_backend` default and as the offline comparator. OpenAI fields are explicit: `openai_model` default `gpt-6.2-sol`, `openai_reasoning_effort` default `low`, timeout 180 seconds, spend lane `sol_baseline`, and the nano-USD caps below. One model is used across analytical stages. There is no multi-model router.

Verified short-context Standard text rates, per 1M tokens, input / cached input / output, used when input tokens are at most 272,000. At 272,001 or more, the long rate applies to the whole request. Prices are in [core/gateway/pricing.py](../../../core/gateway/pricing.py):

| Model | Role | Short in / cached / out | Long in / cached / out |
|---|---|---|---|
| gpt-6.2-sol | primary analytical reviewer | [private account amount omitted] / [private account amount omitted] / [private account amount omitted] | [private account amount omitted] / [private account amount omitted] / [private account amount omitted] |
| gpt-6-luna | qualification only | [private account amount omitted] / [private account amount omitted] / [private account amount omitted] | [private account amount omitted] / [private account amount omitted] / [private account amount omitted] |
| gpt-6.1-terra | configured, not used in this run | [private account amount omitted] / [private account amount omitted] / [private account amount omitted] | [private account amount omitted] / [private account amount omitted] / [private account amount omitted] |
| gpt-6.3-astra | reference, refused unless `OPENAI_ALLOW_REFERENCE_MODEL=1` | [private account amount omitted] / [private account amount omitted] / [private account amount omitted] | [private account amount omitted] / [private account amount omitted] / [private account amount omitted] |

The request omits `temperature` and `top_p`. Official reasoning models can reject `reasoning.effort=none` and can reject sampling parameters. Omitting effort would default to medium, so the implementation sends `low`. `store` is false. No tools, web search, or `previous_response_id`. Structured output uses `text.format` `json_schema` with `strict: true`. The schema walker keeps `properties` and `$defs` field names. An earlier walker dropped them and produced an empty object schema; that bug is fixed and covered by a test that requires `ContractAnswer` fields to survive.

Reasoning tokens are billed as output and count against `max_output_tokens`. The provider maps incomplete `max_output_tokens`, refusal content, non-200 responses, timeouts, cancellation, and malformed JSON to `ProviderFailure`. Error text returned to callers uses the provider error type and code, not the response body. The API key is read from `OPENAI_API_KEY` or an injected callable. It is not written into the payload, logs, or evidence. The local variable is cleared after the call.

`AIGateway` forces `attempt_limit=1` when the provider module name ends with `openai_provider`. A retry would reserve and spend again. Ollama retry behavior is unchanged. Ollama `num_ctx`, temperature, and top_p are not copied.

Token admission for OpenAI stays `unavailable`. The input estimate is `max(1, (utf8_bytes + 2) // 3)`, status `estimated_utf8_bytes_div_3_not_exact`. It is not a tokenizer and it is not a proven upper bound. The reserve uses that estimate plus the full `max_output_tokens` at the uncached input and output rates. Cache writes are not reserved when `store` is false.

[core/gateway/spend.py](../../../core/gateway/spend.py) reserves before send and reconciles provider-reported usage after. Lanes are predeclared. A reserve fails if the ledger is halted or if committed plus quote would exceed the lane or the [private account amount omitted] overall cap. Missing or malformed usage keeps the reservation and halts. If actual nano-USD exceeds the reservation, the actual cost is recorded and the ledger halts. An input-token estimate that is low, while the dollar reservation still covers the bill, increments `estimator_shortfalls` and does not halt. There is no silent model substitution and no budget increase.

## 3. Graphify profile and the failed comparison

The selectable profile is implemented as specified above. The experiment script built 12 BASE and HEAD artifacts with `RestrictedGraphifyExtractor` and zero build errors, recorded in `graph-build.json`. Review then resolved snapshots with a different config than the builder's `{"arm": "graph"}`. The artifact digest did not match, so every inspected graph query has `graph_status=unavailable` and `graph_reason=artifact_or_source_unavailable`. `graphify_s` is 0. Lexical fallback still ran where the budget allowed.

Those 12 Sol calls are model calls made while graph leads were unavailable. They are not a graph-versus-lexical comparison. The product was not changed to hide the mismatch. The four-query, span, and character caps were not increased, because this run never reached a successful graph lookup on which their effect could be measured.

## 4. Changed files and deterministic validation

New, untracked, and attributable to this migration:

- [core/gateway/pricing.py](../../../core/gateway/pricing.py)
- [core/gateway/spend.py](../../../core/gateway/spend.py)
- [core/repository_knowledge/retrieval_profile.py](../../../core/repository_knowledge/retrieval_profile.py)
- [core/review/context_budget.py](../../../core/review/context_budget.py)
- [tests/test_openai_cost_and_retrieval.py](../../../tests/test_openai_cost_and_retrieval.py)

Modified on top of already dirty trees. Only the OpenAI, spend, retrieval-profile, and context-cap hunks belong to this migration:

- [config.py](../../../config.py)
- [core/gateway/gateway.py](../../../core/gateway/gateway.py)
- [core/gateway/providers/openai_provider.py](../../../core/gateway/providers/openai_provider.py)
- [core<isolated-runtime>/review_runtime.py](../../../core<isolated-runtime>/review_runtime.py)
- [core/review/worker.py](../../../core/review/worker.py)
- [core/agent/semantic.py](../../../core/agent/semantic.py) and [core/review/context_selection.py](../../../core/review/context_selection.py) also contain the unstaged 04A hunks
- [cli/commands/local_review.py](../../../cli/commands/local_review.py) and [cli/commands/review.py](../../../cli/commands/review.py) now default the OpenAI model name to `settings.openai_model`

`tests/test_openai_cost_and_retrieval.py`: 9 passed in 0.18s after the schema-walker and halt-rule fixes. The tests cover short versus long rates, the non-exact estimator, the Responses body and a strict `ContractAnswer` schema, refusal of Astra and of effort `none` before send, usage reconciliation, missing usage halting the next reserve, incomplete versus refusal versus HTTP 401 without echoing the key, a single OpenAI attempt when the gateway asks for three retries, the retrieval-profile matrix, two combined lookups exhausting four query slots, and the 22,000-character default. The full 1,214-pass suite was not rerun after these edits. That suite remains the accepted 04A result and was not regenerated.

No archived model response was replayed against a changed request as quality evidence.

Logical boundaries, all still unstaged: 04A verification-interface and discovery-fact patches; this OpenAI provider, pricing, and ledger; the retrieval profile and context-cap hunks. `semantic.py` and `context_selection.py` contain both 04A and the context-cap change, so a later commit must split those hunks. Nothing was staged or committed.

## 5. API spend and remaining budget

Authorized cap [private account amount omitted]. Lane caps: qualification [private account amount omitted], Sol lexical [private account amount omitted], Sol graph [private account amount omitted]. Auto-reload stayed off. No credits were purchased. The account balance was not re-queried after the runs. The figures below are the local ledger.

| Lane | Requests | Spent | Notes |
|---|---:|---:|---|
| qualification, gpt-6-luna | 2 | [private account amount omitted] | First call [private account amount omitted] returned an empty object because the schema walker dropped properties. Second call [private account amount omitted], `accepted=true`, `note=ok`, 52 prompt / 16 completion / 0 reasoning. |
| sol_baseline, gpt-6.2-sol | 25 completed | [private account amount omitted] | Estimator shortfalls 12. Failures, incomplete, refusals, and missing usage: 0. Reserved [private account amount omitted]. Recorded latency sum 107.978s. |
| sol_graph, gpt-6.2-sol | 12 completed | [private account amount omitted] | Estimator shortfalls 7. Same zero failure counts. Reserved [private account amount omitted]. Latency sum 50.671s. Graph leads were unavailable. |
| Tracked total | 39 | [private account amount omitted] | Halted false. Outstanding [private account amount omitted]. |

Remaining authorized spend: [private account amount omitted]. Graph lane remaining: [private account amount omitted]. Both are below one full six-case Sol review. Stop. Do not start another paid call on this authorization.

`spend-graph.json` assigns the preloaded [private account amount omitted] to the qualification lane because the baseline dump had no per-lane nano map at preload time. Use `spend.json` for the lexical split and the sol_graph line above for the graph-arm increment. Do not add those files together a second time.

The byte estimator exceeded the reported input on 12 of 25 lexical requests and 7 of 12 graph-arm requests. Dollar reservations still covered the bills because the full output ceiling is reserved. That is not exact token safety.

Result-file usage, unique per case and matching the request counts: lexical 59,758 prompt and 7,436 completion tokens, reasoning 0, cached 0. Graph-arm files 30,907 prompt and 3,506 completion, reasoning 0, cached 0. The ledger, not these sums, is the cost authority. Historical Qwen usage of about 43,285 prompt and 6,485 completion over 20 requests is a reference observation, not a paired control.

## 6. Native evaluation

Context construction for the lexical arm used the existing 22,000-character profile, `retrieval_profile=lexical`, and `graphify_enabled=false`. Order was C01–C06. Discovery protocol was semantic. Requirement strategy was investigate. The same development fixtures under `.validation/vnext-00c-20261216T073835Z/inputs/` were used. `eligible_for_headline_metrics` remains false.

Scores below are descriptive against the frozen requirements. They are not a preregistered paired experiment and they do not accept native quality.

### Lexical Sol arm

| Case | Decision | Published | Reading against the frozen requirement |
|---|---|---|---|
| C01 | REQUEST_CHANGES, `verified_blocker`, health partial | 1 verified defect | Hypothesis H-001 and the published claim match the removed `None` guard: BASE returns 0, HEAD calls `len(items)`. Five unresolved obligations remain, including no runtime confirmation that `len` is the built-in and `unsupported_change_or_dynamic_call`. Descriptive true positive, not a clean bill. 5 calls, 14,321 / 1,514 tokens, 12.095s. |
| C02 | COMMENT, `partial_analysis` | 0 | No hypothesis. Assessment rejected because base evidence does not cover the applicable operation. Unresolved: complete HEAD `client.py` for whether `render`'s `greet` resolves to `api.greet`. The known zero-argument `render` defect was not published. Completed false negative on the historical three-defect denominator. 3 calls, 8,592 / 1,353, 2.763s. |
| C03 | REQUEST_CHANGES, `verified_blocker`, health partial | 1 verified defect | H-001 observes `>= 18` replaced by `> 18`. The published claim is `can_register(18)` BASE True, HEAD False, required True. A second candidate did not pass existing gates and stays unresolved, with no runtime test and `unsupported_change_or_dynamic_call`. The requirement-assessment record itself is `unverified` for that dropped candidate. Descriptive true positive with leftover obligations. 6 calls, 14,391 / 1,513, 15.342s. |
| C04 | COMMENT, `partial_analysis` | 0 | No hypothesis. Unresolved: HEAD body of `size` and other `_size` call sites are not shown; module-level conclusive evidence must cover captured scope. Not counted as a confirmed false negative in this report. 4 calls, 11,093 / 1,188, 5.365s. |
| C05 | MERGE, `complete_no_findings` | 0 | Requirement is that `permits` enforces UTF-8 byte length. The assessment status is verified and describes that behavior. The historical UTF-8 false positive was not published. 3 calls, 4,574 / 741, 1.421s. |
| C06 | decision none, `analysis_failed`, health failed | 0 | A narrative assessment says both sides return 0 for `None`. The proof stage is `INVALID_SCHEMA`: `explicit contract has no supplied requirement authority`, then a repair request for the same unit. Agent assessment status is `unknown` / `assessment_unavailable`. This is not a verified non-finding. 4 calls, 6,787 / 1,127, 4.236s. |

On the historical three-defect denominator (C01, C02, C03), this descriptive score is 2 published claims matching the known defects, 1 completed miss (C02), and 0 published false positives. C04 is unresolved. C06 is an analysis failure, so it is not credited as the historical verified non-finding. Precision and recall are not promoted to an accepted quality result. Each published case still carries unresolved obligations, and verification here is the existing source-contract gate, not an execution.

Relevant-context-retrieved versus delivered was not given a new witness fraction. Coverage on every lexical case is 1 unit packed and 0 omitted. Graph queries on this arm are `unavailable` because the profile was lexical. That unavailability is expected and is not the graph-arm failure.

### Graph arm, not a graph result

All six commands completed. Graph context was not delivered. C01 again published a similar None-guard finding. C02 again published nothing. C03 formed the age-18 hypothesis and left it unresolved because the reserved cost would exceed the `sol_graph` limit; the published finding from the lexical arm was not repeated. C04 and C06 made no model calls and failed `analysis_failed`, with shared-budget exhaustion among the reasons. C05 made one call and ended `partial_analysis` on budget exhaustion. Do not read any of those differences as an effect of Graphify.

## 7. Remaining analytical bottlenecks

Corrected backend mechanisms and this provider migration are separate from analytical improvement.

Deterministic analysis still does not decide the open behavioral questions. 04A call-binding facts and invocation mapping cover literal positional and keyword calls. Effectful, ambiguous, dynamic, and unpacked calls stay unresolved on purpose. C01 and C03 still record `unsupported_change_or_dynamic_call` beside a published claim. C06 failed because the contract stage had no supplied requirement authority, which is an orchestration and schema-admission failure, not a missing graph.

Retrieval is the C02 and C04 gap. The lexical profile did not put the HEAD caller body, or the other `_size` sites, into an assessment the contract gate would accept. The graph profile that should supply incoming callers was not actually loaded, because artifact identity included a snapshot config the review did not use. The four-query budget is a real constraint once graph and lexical are both charged, and it was not the reason this arm failed.

Model limits are visible where context was present and the conclusion was still qualified or dropped. C01 and C03 published the known defects and still left runtime and binding obligations. Historical Qwen published none of those defects under the old route. That difference is not a paired causal estimate. Reasoning-token counts in the saved usage objects are 0 at effort `low` on these short reviews; that does not mean a harder repository would stay at 0.

Orchestration and cost admission stopped the graph arm early. C03–C06 hit the lane ceiling or the shared review budget. The experiment script spent the graph lane on reviews whose graph artifacts could not be loaded. That spend is a harness identity bug, disclosed here, and it is not a product graph result.

## 8. Recommended continuation of the original roadmap

04A structural leads and the narrow verification corrections remain implemented and deterministically qualified, owner acceptance still pending. Original 04B–04D are not complete.

- 04B: make the semantic route consume or explicitly defer each structural lead, with protocol selection that tests can see. C01 and C03 show a lead can be used and still leave an obligation. C02 and C04 show leads that never became a hypothesis.
- 04C: bounded tools, schema repair, and hypothesis identity. C06's `INVALID_SCHEMA` / missing requirement authority belongs here. Repair that repeats the same error is not a fix.
- 04D: risk-ranked admission and independent budgets. The graph arm's shared-budget stop, and the single [private account amount omitted] ledger, are the cost form of this task. Do not raise caps to hide exhaustion.

Phase 05 is evidence and counterevidence: hypothesis-specific obligations, directional support and opposition, and a stronger source verifier that separates schema validity from semantics. Phase 06 is executable evidence for narrow pure cases. C01's unresolved "no runtime confirmation" and C03's "no runtime test" are 06 work. Do not start 06 by weakening 05.

Do not open another architecture, agent framework, or retrieval stack. Before any new Sol run:

1. Bind graph artifacts to the same snapshot identity `review_local` resolves, and prove `graph_status` is not `artifact_or_source_unavailable` with an offline test.
2. Only then measure whether the four-query and 16,000-character caps drop useful leads. Change them only with that measurement.
3. Keep the 22,000-character pack for the next model comparison. Change the context budget in a separate run.
4. Authorize a new spend limit. This authorization is exhausted for practical purposes.
5. Build generalized cases and a realistic PR benchmark outside these six development fixtures. The six remain a development set with `eligible_for_headline_metrics` false. A useful next set needs independent construction, hidden labels, BASE and HEAD source, at least one caller that is not in the changed file, one preserved-behavior control, and one intentional behavior change that must not be filed as a defect.

`gpt-6.3-astra` stays unauthorized. `gpt-6.1-terra` was not called.
