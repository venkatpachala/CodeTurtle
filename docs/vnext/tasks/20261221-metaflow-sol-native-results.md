# Metaflow2441: authorized native Sol evaluation

Status: **one operationally completed review; analytically PARTIAL/NEEDS_REVIEW**. Stop at owner review. Ragas was not run and remains unauthorized.

## Identity and execution

Existing authorization: additional[private account amount omitted], total[private account amount omitted], lexical[private account amount omitted], non-exact estimate uncertainty explicitly accepted. Pre-run available credit[private account amount omitted] was owner-reported from Billing overview, not an API invoice/balance. Historical recorded spending[private account amount omitted] remains unchanged. Credential privately transferred after owner supplied it, written through existing supported configuration with directory0700/file0600. Presence only verified; no credential value in native artifacts. Because it was pasted in chat, rotation is advised. No credential is in source or evaluation receipts.

Metaflow BASE `a7e34cbc95bb6055e9f10d97c1d646bca37ac5fa`, HEAD `dab31a7ccf2cb64b46970713ec4c70fbce49c462`, same frozen pilot source-qualified root. Four earlier source snapshots/2596 blobs retained; this run mounted only Metaflow's two authenticated Git trees/1568 blobs, never Ragas. Exact195-member runtime derives from the qualified774-entry source projection; closed investigator and oracle directories absent. Qualification seal verified, no offline preparation/test rerun. Metadata-only model access check succeeded before generation. Requested and actual response model `gpt-6.2-sol`, default service tier, reasoninglow, temperature/top_p omitted,1100-token discovery reserve, lexical, no Graphify build/load,12-call/300s existing review limits. No model/source/prompt changes during scoring.

The full canonical semantic runtime (`core.review.preview.local_review` -> `ReviewRuntime` -> semantic `BundleAgent`) ran once. Investigation and verification remain actual default stages, but receive no candidate here. No first-batch comparator replaced the runtime. Authenticated target Git source was mounted read-only, evaluator/source annotations and future history unavailable, network only through fixed endpoint broker, credential outside reviewer. Actual isolation assertions passed. No target imports/execution, AWS access, sandbox execution or real publication. No generation smoke request or retry. Parent synchronous HTTP cannot guarantee absolute cancellation/billing interruption; this limitation remains.

## Results

| Measure | Observed |
|---|---:|
| Selected PRs / operational runs | 1 / 1 |
| Generation requests / retries | 1 / 0 |
| Metadata-only model access requests | 1 |
| Raw hypotheses / typed candidates / final findings | 0 / 0 / 0 |
| Matching true positives / published false positives | 0 / 0 |
| Known annotated positive roots not detected | 1 |
| Selected-case detection yield | 0/1 |
| Exhaustively assessed false negatives | Not established: analytical assessment partial |
| Precision | Undefined: no findings |
| Provider input / output / total tokens | 7697 / 285 / 7982 |
| Cached reads /30m cache writes /reasoning tokens | 0 /7694 /0 |
| Provider latency /supervisor elapsed | 5.379s /8.596s |
| Reconciled usage-derived token cost | [private account amount omitted] |
| Disposition | COMMENT / NEEDS_REVIEW; approval ineligible |

The source-qualified expected defect is loss of normal bucket-root contents: `S3(s3root="s3://bucket").list_recursive()` reaches the changed filter with empty prefix, which HEAD turns into `/`, excluding ordinary `file.txt`; BASE did not. This is independently source-annotated, not runtime-confirmed against AWS. No claim of complete PR truth or native analytical improvement follows from one exposed development case. The known positive was undetected, but partial assessment must not be presented as an exhaustive false-negative decision.

## Complete observed loss trace

1. **Availability:** all5 frozen annotated source witness windows exist in authenticated BASE/HEAD. Source authenticity is established, not universal behavior.
2. **Retrieval/capture:**24 source observations recorded, all truncated. None overlaps the unchanged public bucket-root contract/caller windows in `metaflow/plugins/datatools/s3/s3.py`, or the `lst` dispatch window in `s3op.py`. Shared retrieval work was exhausted. No required evidence role fulfilled;21 full question records:7ambiguous/5unresolved/5deferred/4clipped. This is the first confirmed witness loss.
3. **Delivery:** actual SDK input21995characters against22000limit. Both changed source/test hunks delivered, with BASE/HEAD markers. The relevant changed filter is present. No complete frozen witness window is delivered (0/5), while2/5 have partial directional diff coverage; the3 unchanged caller/authority/dispatch windows are absent. Final request retains17impact questions and0question observation objects; omissions are explicit. Four clipped question records/associated observations were omitted at packing. These are distinct losses from initial retrieval; a full prompt is not sufficient context.
4. **Discovery:** native model says recursive filtering is `fix_consistent` but records `Bucket-root listing behavior and directory-marker semantics are not shown.` Hypothesis isnull. Test unit returns `no_regression_identified`, also with missing evidence. The model recognized an important gap but did not propose the known triggering defect. This does not isolate a model-capability limit because complete relevant context was not supplied.
5. **Hypothesis/candidate/investigation:**0hypotheses,0typed candidates,0investigations. Existing hypothesis-driven investigation is not entered when discovery returns no hypothesis; missing context alone does not create another investigation. No claim refutation or evidence-ID rejection occurs.
6. **Qualification/reflection/verification:**no candidate reaches these gates, no citations materialized,0finding verifications. Those analytical capabilities are unexercised by this native run, not failed or bypassed. Source/test roles do not independently authenticate expected behavior.
7. **Policy:**nonempty missing-evidence lists prevent the `fix_consistent` label from counting as conclusive inspection. Both units remainunknown, inspected0/2 despite packed2/2;44unresolved records (42required-context,2contract-assessment). Final COMMENT/NEEDS_REVIEW, no approval and no finding/blocker. No incorrect BASE/HEAD finding attribution was published; attribution accuracy is undefined without findings.

Independent read-only adjudication by `/root/metaflow_native_adjudication` corroborated the source/wire gap, absent hypothesis, safe partial disposition and cost correction. This is an independent AI source/artifact review, not a human panel or target-runtime reproduction. Raw native response/request, all source observations, context records, diagnoses, policy and candidate records are preserved. Annotation materials were accessed only after the isolated reviewer exited.

## Financial reconciliation and newly observed limitation

Original reservation[private account amount omitted]. Raw response reports7697inputtokens, of which7694are30mcachewrites and0cachedreads; ordinaryinput=3. Official rate-based reconciliation:

`3×[private account amount omitted]/1M + 7694×[private account amount omitted]/1M + 285×[private account amount omitted]/1M = [private account amount omitted]`.

Sources: [OpenAI prompt caching usage accounting](https://developers.openai.com/api/docs/guides/prompt-caching), [Standard pricing](https://developers.openai.com/api/docs/pricing), checked2026-12-21. Cost is derived from reported usage and published Standard rates, not an invoice or updated wallet measurement.

The existing provider parses cache TTL counters directly under inputdetails; actual API nests them under `cache_write_tokens_details`. It consequently records[private account amount omitted] and understates this run by[private account amount omitted]. Also, the existing quote function adds write charges without removing those tokens from ordinary input; simply flattening the nested fields would double-charge input. Both issues require a separately scoped deterministic correction before any next spending; no production fix or rerun was made during scoring. Raw ledger/result are unchanged. The separate `financial-reconciliation.json` supersedes that raw cost figure for this evaluation.

Corrected recorded cumulative[private account amount omitted], lexical[private account amount omitted]. Remaining from this incremental authority[private account amount omitted], and the corrected cost is below its initial reservation: no cost shortfall occurred. Historical reported spending is carried forward, not retrospectively reaudited. Balance after run is unknown. Remaining authority is not permission for another Metaflow run or Ragas; no further inference occurs.

## Integrity and boundary

Artifacts: `.validation/metaflow-sol-20261221/native/{request-001/request.json,request-001/response.json,result.json,diagnostics.json,broker-ledger.json,reviewer-ledger.json,model-metadata.json,isolation.json,receipt.json,reviewer.log}`. Evaluator additions: `adjudication.json`, `financial-reconciliation.json`, `postrun-integrity.json`, `adjudicate.py`. Pre-native18protocol/94focusedpasses remain historical mechanical qualification; no new regression count claimed for this data-only evaluation. Source/harness qualification seals reverified; native artifact credential scan passed. No source, retrieval, gateway/promotion policy or model changes; no staging/commit/push. Native quality remains UNQUALIFIED.

The smallest source-supported follow-up is to reproduce why required bucket-root caller/authority context was not retrieved and why packed context loses all observation objects. Address cost parsing/partitioning before spending again. These are recommendations only, not implementation or inference authorization. Do not reopen an alternative agent architecture or infer model quality from this incomplete single PR.
