# RI-8 retrieval reconciliation and RI-9 preparation

**Status — PARTIAL overall.** The primary delivery regression is fixed in the measured offline workflow. Final implementation `cee16bbf08c9257555f3b082752c3929d97369df`, tree `df95ffd45dbfbcd51dfa103512a306fe9cfa8239`, on `feat/retrieval-reconciliation`. Started at `c143856917a865a76f40b1968e2f4bc2418ad65b`, preserved at `safety/ri8-accepted-c143856`. The previous measured source is `865952573d18748100376c3729d8d371ef8379dc`. Frozen R13D is `06bd199aea18729a6cd2a6bdeedeecc697e3a4ae`. The published-main tracking ref was `503e418d14592c6e0d35f846576a63cd97455ab6`.

## Root cause and source trace

The frozen rerun reproduced 68/146 for both Click A arms, 22/25 for Click B lexical, and 11/25 for Click B combined. The earlier [RI extended record](20261229-ri-program-extended.md) has the exact revisions, scorer and evidence denominators. The reviewer projection, captured result, scorer and receipts remain separated.

Both Click B arms authenticated HEAD lines 201–211 of `tests/test_arguments.py` as `OBS-acf9b1ba0de0da110ced2c57`. The 414-byte UTF-8 excerpt matches the pinned Git slice and its SHA-256 `e89c619fb96e6cd98b4b2c97fa2a754218c6f29e42fb170c5aabebfd73fba2bf`. The containing file exists on both snapshots, but the named test operation was added on HEAD. Both profiles selected the changed test as CU-004, third in the unit priority list with score 7.

| Stage | Evidence and first observable loss |
|---|---|
| Inventory and symbol indexing | The file is present on both sides. Changed-operation AST capture identified the new HEAD function in both arms. There is no BASE operation with the same identity. The receipt lacks a separately measured native reference query for this test operation. |
| Graph and lexical lookup | Lexical role lookup for callers of the test found zero qualifying callers. Combined Graphify returned zero qualifying caller leads for that role and fell back. That role search is distinct from acquisition of the changed test. The latter already succeeded. |
| Candidate and priority | The exact test operation was captured while preparing the CU-002/CU-004 batch. It was not a provider-ranked relationship candidate. Both arms ranked and admitted CU-004. |
| First provider divergence | For CU-003, both arms selected the same directional caller source; combined included more relationship metadata. For CU-002, Graphify selected the class caller in `src/click/core.py:1012–1031`. Lexical selected the test caller span in `tests/test_shell_completion.py:5–32`. A qualifying graph source suppressed another lexical lookup under the existing automatic role route. |
| Packing and scheduling | The combined CU-002 packet retained the sibling `Option.resolve_envvar_value` metadata. Its scripted responder repeated the same HEAD `find_callers` request already served for CU-003. The cached lookup had zero incremental query, span and character charges. Its reassessment used discovery turn four, the fifth overall wire request. CU-004 was left with `step_or_request_limit`. |
| Independent losses | Both arms had authenticated test source and a changed-test diff excerpt earlier. Neither forwarded the exact eleven-line operation in proof. Combined omitted more supplementary proof source under the per-packet cap. These are separate from discovery turn starvation. |
| Serialization and outcome | The exact 414-byte source reached only the lexical fifth request in the frozen baseline. Combined used that request for repeated CU-002 feedback. The baseline combined used 100,873 of 120,000 aggregate prompt characters. Graph query count and source admission were not exhausted when the test was captured. The scripted test assessment does not resolve an intent or behavioral obligation. |

In Click A, available parser, conversion and validation operations were outside the queried caller set. A clipped `Option.add_to_parser` window reached recovery. The relevant parser operations were absent from the capture catalog. The first established loss is claim-specific seeding and acquisition. In Click B, `CHANGES.rst:54–56` is a changed HEAD note. It was absent from both prior source catalogs and explicit requirements. The new document tool makes that kind of note discoverable by literal phrase. The fixed replay does not request it and the released note remains outside the delivered packet. The missing Falcon fixture/attribute caller and Metaflow public entry or URL construction continue to be distinguishable from missing source. Falcon requires an ambiguous receiver clue to be selected. Metaflow crosses nested callback and command dispatch boundaries. The offline replays determine which source reached each request and do not measure native analytical effectiveness.

## Implementation and design choices

- `core/agent/semantic.py` compares reused result packets in canonical JSON form. When another admitted unit is awaiting assessment, it keeps the prior delivery receipt and records `identical_feedback_already_delivered` instead of spending a discovery turn on that same result. Fresh dependent source still reaches reassessment. The first scheduling prototype passed a plain source fixture but missed the historical lookup because cache serialization converted tuple locations to lists. The structural lookup control now covers this case.
- `core/repository_knowledge/snapshot_graph.py` merges overlapping graph and lexical anchors, preserves both origins, and alternates their distinct anchor candidates before the shared cap. Each candidate still needs authenticated source at capture. Provider-neutral structural selection retains its evidence roles. If merged optional edge metadata exceeds admission while lexical source still fits, the source can enter without the rejected edge metadata and truncation remains visible. Strong existing graph candidates may still avoid extra automatic lexical work. This design fixes shared-pool starvation without requiring that every reachable provider run for every role.
- `core/review/source_tools.py` gives bounded native test references a slot alongside lexical and optional Graphify discovery. A uniquely bound import or call outranks generic neighbours. The tool captures the native reference's original bounded operation and its available import context. It retains alternative locations and distinguishes changed paths from unchanged paths. `find_contracts` searches a capped, pinned documentation inventory by literal phrase and returns an authenticated window with applicability unestablished. Neither changed tests nor release notes automatically become requirement authority.
- `core/review/context_selection.py` can drop bulky provider diagnostics from new or previously admitted request rows to fit actual required source. The exact source, question, revision, observation ID and delivery comparison still apply. Complete diagnostics remain in the structured ledger. Requested dependent feedback and required directional operations keep their existing priority.
- `core/review/receiver_navigation.py` recognises a local alias to a member of a declared fixture parameter and labels the candidate receiver ambiguous. It preserves source navigation without deciding runtime injection. General closure analysis and cross-process dispatch remain open.
- `core/output/publication.py` groups operational status and unresolved work and reports concise findings with scope, trigger, expected and observed behavior, source and verification. The detailed explanation and reproduction-description commands retain identifiers and full citations. Publication policy and independent verification logic retain their existing contracts.

Evidence-role prioritization and bounded diversity address the observed limits more directly than weighted or reciprocal rank fusion. Candidate ranking weights would combine incomparable meanings such as source binding and graph rank. A graph map remains useful for optional navigation. Exact original source takes priority when the investigator needs that source. The independent final verifier continues to check the bounded claim separately.

### Research record

Aider ranks graph tags with relevance and frequency adjustments and fits a bounded repo map. CodeTurtle retains its role-based comparison inside the request budget. [Aider repomap at 5dc9490](https://github.com/Aider-AI/aider/blob/5dc9490bb35f9729ef2c95d00a19ccd30c26339c/aider/repomap.py#L279-L535)

Open Code Review pages existing observations using a bounded cursor. OpenHands SDK projects an event view with forgotten IDs, and SWE-agent elides redundant displayed history. These mechanisms separate durable evidence from the current model view. CodeTurtle retains original source and uses the existing bounded line-addressed reads so condensed hints cannot satisfy source delivery. [Open Code Review at 2489bc07](https://github.com/alibaba/open-code-review/blob/2489bc07f5bf5055f0497f09187f6d306f07f94b/internal/behaviortask/context.go#L8-L56), [OpenHands SDK at de083aa](https://github.com/All-Hands-AI/agent-sdk/blob/de083aaac0ffa744f25bca5ff09adcd10b892a57/openhands-sdk/openhands/sdk/event/condenser.py), [SWE-agent at 3ea751c](https://github.com/SWE-agent/SWE-agent/blob/3ea751c087f32b16e039a2233dd6eefecef325d5/sweagent/agent/history_processors.py)

Graphify 0.9.50's installed extractor hash matched the adapter pin. Its local extractor distinguishes direct call edges and indirect references. CodeTurtle keeps its directional endpoint validation and does not make graph-derived relationships proof. Greptile and CodeRabbit describe context enrichment and verification controls publicly. Their published descriptions supply product context, with private ranking and measured effectiveness outside this study. [Graphify extractor at 43d54ac](https://github.com/Graphify-Labs/graphify/blob/43d54acbfa9e731f7a592bb582c1f4b9d48ed73e/graphify/extract.py), [Greptile graph documentation](https://www.greptile.com/docs/how-greptile-works/graph-based-codebase-context), [CodeRabbit context engineering](https://www.coderabbit.ai/blog/explainable-reviews-coderabbit-review-context-engine)

## Independent engineering review

The read-only reviewers independently located the duplicate delivery and the graph-first shared cap. Their code review caught three further cases before qualification. Overlapping edge metadata could consume a lexical span's allowance, diagnostics on an earlier role could starve a later required source, and generic excerpt selection could lose the import around a native test match. Tight-budget controls now cover each case, including requested tool feedback that must still precede automatic source. Scheduling equality compares canonical packets after cache serialization. The complete earlier candidate run recorded one obsolete packing assertion. Its revised control checks both improved metadata elision and the genuine no-room case. The release checks use this corrected exact tree.

## Learning checkpoint

1. **Why did buying more retrieval queries fail to explain the missing test?** The test was already captured. A repeated observation needed no new query but still occupied the last discovery turn.
2. **What is evidence diversity here?** Different providers can nominate complementary authenticated witnesses. Equivalent spans consume one evidence slot and can retain several origins.
3. **What does a restored test window establish?** The current request carries the original bytes. Trigger relevance, compatibility intent and a verified consequence still need independent support.

## Local commit inventory

- `71274e7` Adds the duplicate discovery-turn regression and initial scheduler correction.
- `8c3df90` Canonicalizes feedback identity, merges bounded leads and adds test and contract discovery.
- `328f701` Preserves required role source and adds fixture attribute navigation.
- `10429a7` Adds the concise developer report.
- `cee16bb` Preserves complementary source under tighter budgets and keeps complete native test windows.

## Exact qualification

The isolated Python 3.12.16 environment used the frozen lock, Graphify 0.9.50, and Bubblewrap with an empty environment, no network and bounded resources. The final clean tree collected **1,910 outcomes across 145 test modules** with restricted Graphify extraction enabled. All twelve groups exited 0, with **1,889 passed, 21 skipped, zero errors and failures**. Existing skips require Docker or frozen historical mounts. The separate R13D input-identity check passed seven tests. Focused campaigns included lexical/graph overlap, provider budget competition, claim-specific tests/documentation, authenticated delivery, native value flow, iterative investigation, policy, report rendering and the independently verified cross-file default fixture and intentional control.

The installed wheel SHA-256 was `5ed9ac6aa650578f666bd19f89ee0147f8394caa66f16a1446fe299a438fed0d`. All seven checks passed. Help and doctor exited 0. Static preview and report each exited 2 and preserved the incomplete `NEEDS_REVIEW` disposition. The clean branch's output covers findings, conditional advisories, unresolved work, inspection and operational degradation. To reproduce the report-only path in an installed environment, select a local repository and its full commit identities.

```bash
codeturtle preview doctor
codeturtle preview local --repo /path/to/repo --base FULL_BASE_SHA --head FULL_HEAD_SHA --output review.json
codeturtle report review.json --output review.md
codeturtle explain review.json FINDING_OR_ADVISORY_ID
```

The [developer preview guide](../../DEVELOPER_PREVIEW.md) supplies onboarding and CLI commands.

The following commands ran from the historical RI worktree, which owns the locked runner and private receipts. `checkouts` below identifies the detached exact source projection. The launcher inputs were evaluator-free. Every final replay, score, shard and installation command returned 0.

```bash
v=.validation/ri-program
checkouts="$v/ri8-final-exact"
sha=cee16bbf08c9257555f3b082752c3929d97369df
python3 "$v/ri8-final-shards.py"
python3 "$v/qualify-wheel.py" "$checkouts" wheel-ri8-final
python3 "$v/compare-click.py" ri8-final "$checkouts" "$sha"
python3 "$v/exposed-harness/run.py" ri8-final "$checkouts"
python3 "$v/exposed-harness/score_v2.py" ri8-final
for cap in 32000 44000 64000; do
    python3 "$v/compare-click.py" "ri8-final-cap-$cap" "$checkouts" "$sha" "settings.context_character_limit = $cap"
done
python3 "$v/ri9-offline-qualified/harness/launch.py" broker-tests unit
python3 "$v/ri9-offline-qualified/harness/launch.py" case-c graph_assisted
python3 "$v/ri9-offline-qualified/harness/launch.py" case-d graph_assisted
```

The launcher commands use unique output directories for each attempt. The first 18k harness override passed a literal newline escape and failed before review. The corrected arm is kept alongside it. The first RI-9 broker test projection omitted the existing `scripted.py` test helper and failed on import. The corrected run used a fresh projection and 24 broker/socket tests passed. Neither failed attempt was counted as a replay.

### Historical provider comparison

| Case and effective provider path | Baseline → final lines | Baseline → final complete windows | Baseline → final queries | Baseline → final proof characters | Final requests |
|---|---:|---:|---:|---:|---:|
| Click A lexical with native intelligence | 68/146 → 68/146 | 3/9 → 3/9 | 4 → 4 | 21,915 → 21,933 | 4 |
| Click A Graphify with native and lexical | 68/146 → 68/146 | 3/9 → 3/9 | 4 → 4 | 21,880 → 21,898 | 3 |
| Click B lexical with native intelligence | 22/25 → 22/25 | 3/4 → 3/4 | 13 → 13 | 21,824 → 21,842 | 5 |
| Click B Graphify with native and lexical | 11/25 → 22/25 | 2/4 → 3/4 | 17 → 18 | 21,990 → 21,803 | 5 |

R13D previously measured 68/146 for Click A and 11/25 in each Click B profile. The RI baseline produced different lexical and combined results with native tools active in both. The final four Click cells each transmit their proof and recover the combined Click B test. Both Graphify sides load in both Click cases. The final arms retain two and four graph-attributed observations respectively, with **zero unique annotated witness lines**. The graph-assisted arm uses the same retrieval query count for A and five more queries than lexical for B. Those counts justify retaining Graphify as a source of additional navigation and measuring its contribution per case. The lexical control remains available.

All eight Falcon and Metaflow replay cells completed with zero invalid scored observations. Both modes retain 25/40 for Falcon, 66/165 for unassessed Metaflow, and 48/165 for Metaflow admission. Default-profile Graphify degraded in these cells, making them lexical/native fallback observations. There was no recovered annotation gain for their missing receiver, public caller, or URL-construction roles. All Click replay cells yielded zero findings. The separately controlled cross-file default regression still verifies and the intentional control yields no finding.

### Context saturation at matched aggregate limits

The production limit remains 22,000 characters per packet. All indicated arms kept the aggregate 120,000-character budget, 12-generation limit, and 300-second review deadline. Each cell below is a scripted request sequence. Columns pair proof characters and number of total requests.

| Packet cap | A lexical | A combined | B lexical | B combined |
|---:|---:|---:|---:|---:|
| 22,000 | 21,933 / 4 | 21,898 / 3 | 21,842 / 5 | 21,803 / 5 |
| 32,000 | 29,800 / 3 | 30,172 / 3 | 27,363 / 5 | 31,940 / 5 |
| 44,000 | 35,763 / 3 | 33,765 / 3 | 31,515 / 5 | 32,351 / 5 |
| 64,000 | 39,147 / 3 | 33,765 / 3 | 31,515 / 5 | 36,928 / 4 |

Every larger arm retains the same 68/146 for A and 22/25 for B. Exact emitted request sizes, stage counts, source and duplication codepoints, metadata field lengths, envelope bytes, operation-reference counts, tracked role delivery and omissions, proof admission, candidate counts and estimated costs are in `ri8-context-comparison.json` under the private validation directory. Mandatory source characters there count explicit admitted operation IDs, and metadata includes additional requirement and obligation fields. This is a lower-bound count of named mandatory original source. It does not treat repeated overlapping spans as exact duplicates. Final 22k ordinary Standard script estimates for A lexical/combined and B lexical/combined were $0.109740/$0.090340 and $0.139226/$0.140628. At 32k they were $0.110472/$0.104928 and $0.149892/$0.153120. Costs at 44k were $0.117730/$0.107568 and $0.157512/$0.155478. At 64k they were $0.120214/$0.107568 and $0.157512/$0.133430. The B combined 64k route used one fewer request.

The 18k focused diagnostic at the earlier reconciliation checkpoint retained 64/146 for A and lost both A proof transmissions. B retained 22/25 in both arms with one proof each. Enabling decomposition is not evidence it ran. The separate dependency-free fixture actually exercises its directional calls and conclusion. Existing line-addressed reads exercise pagination and new dependent source in controlled sequences. No equal-aggregate comparison against a multi-question native reviewer was run. No production limit was raised and no expanded-aggregate arm was used. Additional packet capacity does not supply evidence that retrieval never captured.

### Performance

Final Click A lexical/combined took 5.18/12.34 seconds with 67,472/97,056 KiB peak RSS. Click B took 6.85/12.30 seconds with 70,540/96,816 KiB. The fresh baseline pairs took 3.15/7.46 and 4.80/6.86 seconds and peaked at 67,348/91,008 and 70,848/97,772 KiB. Candidate and baseline ran in different concurrent local qualification sessions. These observations do not isolate a performance regression to code.

The 16-entry cache cold/warm/incremental medians at 8, 64 and 256 synthetic callers were 46.288/0.359/0.798 ms, 43.370/3.691/3.879 ms and 61.479/17.788/25.334 ms. Corresponding lookup medians were 1.226, 0.935 and 2.467 ms. Peak process RSS was 42,724, 42,856 and 43,484 KiB. Each cached sweep re-resolved all relationships after a package export change, addition and rename. Synthetic fixture sizes, uncached controls and three repetitions per treatment are retained. Concurrent cold runs include scheduler noise, and this benchmark does not estimate large-repository latency.

## RI-9 frozen preparation

Frozen reviewer `cee16bbf08c9257555f3b082752c3929d97369df` under local tag `ri9-reviewer-cee16bb`, prompt `semantic-contract-v16-retrieval-reconciliation`, semantic schema family `semantic-v1`, and verifier `finding-source-v8-owned-identity`. The mechanically prepared broker uses `gpt-6.2-sol` at low effort and canonical Responses JSON with strict response schemas, truncation disabled and storage disabled. The offline broker SHA-256 is `b73dfb18b3b0c929bd2710e49838cad9549a72e615cfca006b13ff9bd1541c03`. The socket controller SHA-256 is `6f42213ffb92333b403a6c91e14c12d74a977bd835ff34c6760834af6b00fa64`. The launch and projection checks authenticate pins and copy only selected source objects and reviewer modules. C and D offline rehearsal outputs had absent evaluator mounts, zero rejected frames and zero spend. Each request hash matched its reconciled synthetic broker row.

| Case | BASE → HEAD | Observed prepared requests | Estimated ordinary / 30m write / 12h write |
|---|---|---:|---:|
| A exposed, combined | `88328fc8743d43566081d9f17acad5f5552f5a87` → `b5464b7e065bdfd952b1532880941f1be07e4e2b` | 3 | $0.090340 / $0.103925 / $0.171850 |
| B exposed, combined | `380008389b32ca2b7de7c73f670a9eee1562004e` → `1787497713fa389435ed732c9b26274c3cdc458d` | 5 | $0.140628 / $0.161285 / $0.264570 |
| C independent | `4f8fddd2ec527d70331e35440fa14edb377dcff0` → `f78174827c725a8ab297b338d44d98f95a666347` | 6 | $0.154370 / $0.176463 / $0.286925 |
| D independent | `667066592174ac90e4372407638a81d3f6444a0a` → `16c020fd4581f287a0cad299197bb648b46c9e02` | 5 | $0.144152 / $0.166440 / $0.277880 |

The 19 observed bodies total **$0.529490 ordinary**, **$0.608113 with 30-minute cache writes**, or **$1.001225 with 12-hour cache writes**, each assuming the same estimated input size and fully used output caps. The broker estimator uses one token per three UTF-8 body bytes, including JSON schema and escaping. The estimate is neither an exact token count nor a spending cap. C and D exercised discovery shapes only. A native reviewer may request additional proof, verification or repairs, so these envelopes are not a quote for an entire native run. Revalidate Standard rates, cache billing, entitlement and the owner-approved maximum before paid execution. [OpenAI Standard text pricing](https://developers.openai.com/api/docs/pricing)

Start with one canonical combined A run and B control if the owner later authorizes the budget. Their observed ordinary shapes total $0.230968, with separate per-case reservations and explicit unused budget reconciliation. Keep C and D sealed until that operational gate is met. A raw-diff control or lexical/native ablation can use the same model only as a separately costed treatment. Require at most 12 requests per case, a 300-second review wall deadline, a 310-second controller deadline, 22k prompt characters per request and at most 1,400 output tokens. Stop on deadline, denied admission, unrecognized tariff or usage, unresolved reconciliation, unmapped source changes, or missing isolation. An external evaluator independently matches one-to-one claims by root cause, trigger, behavior, attribution and verification, and counts partial, unresolved and failed cases. No hosted run occurred.

## Acceptance and developer preview

The exact RI-8 reviewer recovers the combined argument test and keeps all four Click proof transmissions. The provider controls show fallback, common-anchor provenance, complementary roles, and precise imported test matches. The native index and bounded value tracing work without Graphify, and independent cross-file default verification remains qualified. Increasing context delivered no additional annotated lines. The highest remaining bottleneck is choosing and authenticating the relevant receiver, cross-process caller and compatibility authority for the claim.

The reviewer is prepared for an owner-authorized native end-to-end experiment. A public rollout still lacks native evidence of useful independently supported findings and verified operational readiness across clean targets. The installed CLI example is a report-only static preview and correctly returns `NEEDS_REVIEW`. Real code verification, policy and source authentication remain separate from the rendered report.
