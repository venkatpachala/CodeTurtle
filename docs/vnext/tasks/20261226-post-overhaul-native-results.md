# Post-overhaul native analytical evaluation

**Four reviews returned. Analytical completion remains partial.** The frozen CodeTurtle reviewer recovered both annotated defects at raw discovery. Metaflow completed a native proof that supported the regression, but the investigation withheld a typed candidate. Falcon reached evidence admission and ran out of admissible case headroom before proof. The batch produced zero typed candidates, zero independent verifications, and zero verified or published findings. Seven settled responses cost **[private account amount omitted]**.

The private credential was supplied for this run and Sol entitlement passed an HTTP 200 metadata-only check. The broker used the frozen `gpt-6.2-sol` and low reasoning effort through canonical semantic discovery and investigation. It revalidated the qualified reviewer seal, source mounts and scorer on launch. The reviewer remained isolated from the credential, annotations and network. The four committed source pairs, 777-entry reviewer projection and existing safeguards were reused. No preparation suite was rerun. No target code executed, no production implementation changed and no GitHub review was published.

Entitlement receipt (private validation artifact retained locally) · Native integrity seal (private validation artifact retained locally)

## Scope and adjudication

Reviewer `a477be3dfa86dcc33b25e2dc10931801da168de5` on `vnext/01d-input-identity`. The exposed development snapshots were Falcon #2540 `4f8596c → 27b721b`, Metaflow #2441 `a7e34cb → dab31a7`, Ragas #2331 `49f47f1 → 3e3a64e8`, and initial Dask #12144 `cd5e429 → df984241`. Three read-only evaluators independently checked the model output and frozen Git source after each case returned. The control evaluator corrected the Dask format interpretation after a standalone built-in formatting probe. No target repository code ran. The frozen labels remain intact. These are scoped source adjudications, with neither production generalization nor runtime confirmation inferred.

| Case | Frozen scope | Raw result | Investigation / proof | Verified findings | Final disposition |
| --- | --- | --- | --- | ---: | --- |
| Falcon | Introduced public API regression | One annotated root recovered twice, plus one source-supported alternate trigger | Two evidence admissions, zero proof responses. Case ceiling stopped further wire work. | 0 | COMMENT, partial, approval ineligible |
| Metaflow | Introduced cross-file listing regression | One correct root hypothesis | One evidence admission and one valid proof supporting the violation. Required closure remained unresolved. | 0 | COMMENT, partial, approval ineligible |
| Ragas | Intentional runtime import repair | Saw the new runtime import, missed the old `TYPE_CHECKING` failure mechanism | No hypothesis or admission. Case ceiling stopped follow-up. | 0 | COMMENT, partial, approval ineligible |
| Dask initial | Equivalent public RGB-byte refactor | Incorrect rationale described a formatting fix. No defect allegation. | No hypothesis or admission. | 0 | COMMENT, partial, approval ineligible |

**One-to-one raw annotated-root scoring:** 2 true matches, 0 incorrect scored root predictions, 0 missed annotated roots. Precision and recall are each **2/2**, with **F1 1.00**, on this restricted annotation set. Deduplication removed one repeated Falcon prediction, and the alternate present-scalar trigger is recorded separately. Open-world precision is unknown. Candidate and verified-finding recall as delivered across these two annotated roots were **0/2**. Candidate and finding precision and F1 are undefined because the runtime emitted none. These end-to-end delivery counts include operational and qualification withholding. Neither root was missed in discovery. There were **zero false defect allegations on the two controls**, alongside incorrect non-allegation rationales. The controls are limited to their annotated scope.

Machine-readable adjudication (private validation artifact retained locally) · Frozen source and scopes (private validation artifact retained locally)

## Retrieval and serialized evidence

| Case | Graph artifacts | Graph queries / leads | Lexical queries / matches | Local and wire observation IDs | Annotated lines local → wire | Complete wire windows |
| --- | --- | ---: | ---: | ---: | --- | --- |
| Falcon | Both loaded, 200 files and 65 omissions per side | 3 / 0 | 3 / 29 | 2 / 2 | 25/40 → 25/40 | 4/5 |
| Metaflow | Both loaded, 200 files and 278 omissions per side | 14 / 12 | 11 / 107 | 6 / 4 | 48/165 → 48/165 | 2/5 |
| Ragas | Both loaded, 200 files and 34 omissions per side | 7 / 30 | 7 / 124 | 2 / 2 | 29/103 → 38/103 | 3/7 |
| Dask initial | Both degraded, lexical/AST fallback | 0 / 0 | 10 / 134 | 2 / 2 | 31/46 → 31/46 | 2/3 |

The Ragas wire count includes nine authenticated HEAD import diff lines outside its observation objects. Across all seven requests, no scored anchor failed authentication. Every case serialized at least one complete BASE/HEAD operation pair. Graphify contributed two locally authenticated observations in Metaflow, both around `s3op.py:68–95`. Neither reached the wire, so there were zero serialized observations with direct graph attribution across the batch. Lexical matches overlapped one Ragas and two Dask wire observations without graph attribution. These are associations. Shared AST, read-only fallback and exact source capture prevent isolated causal attribution. Dask's earlier controlled probe reproduced the cold preload deadline. The live diagnostic reports both graph sides degraded without a lower-level cause.

Canonical query/span/character use was **6 / 2 / 10,693**, **25 / 6 / 19,586**, **15 / 2 / 8,870**, and **10 / 2 / 2,469**, respectively. OpenAI received **43,528**, **63,792**, **21,946**, and **14,334** prompt characters. Each case had one observed semantic bundle on the main worker and zero overlap between bundle workers. Parallel capability stayed enabled. Metaflow expanded its retrieval tier to 32 queries. Bundle diagnostics preserve packed omissions and distinguish local reservations from transmitted requests.

Native source, AST, query and wire metrics (private validation artifact retained locally)

## End-to-end evidence by case

### Falcon #2540

AST identified the modified `Request.get_param_as_list` signature, its enclosing `Request` class and the changed test class. Both requests contained complete operation bodies, including the overloads and the implementation, from BASE 2001–2097 and HEAD 2007–2118. The unchanged query-parameter test window at BASE 102–116 was indexed but never captured. The graph queries returned `symbol_not_indexed` for their seeds. The first raw response requested `find_callers`; it never executed. Four runtime investigation reads captured directional source with unresolved dependency closure.

- Discovery 001 CU-008 and discovery 002 CU-006 independently predicted the annotated absent-input outcome. The existing fifth positional fallback binds to `delimiter` on HEAD, so BASE returns the supplied list and HEAD returns `None` for an absent optional query parameter. The retained hypothesis was H-002. The duplicate CU-008 hypothesis was rejected by the investigation budget.
- H-001 proposed a different consequence of the same binding shift. A present scalar with a fifth positional list reaches string splitting with a list separator on HEAD. The query parser and operations support that source prediction in the distinct scalar trigger. It earns no additional annotated true positive.
- Both hypotheses passed bounded evidence admission. The first effective loss was **financial admission**: after [private account amount omitted] settled, the next discovery reservation would have exceeded the [private account amount omitted] case cap. Later shadow-ledger and review-budget denials occurred before transmission. No proof response, candidate, qualification, reflection or verification followed. Final inspection was 7/10 with 99 unresolved records.

Falcon result (private validation artifact retained locally) · Falcon diagnostics (private validation artifact retained locally)

### Metaflow #2441

AST identified `S3Ops.list_prefix`, its enclosing class, and the added sibling-prefix test. Across discovery and proof, the reviewer received both changed operations and the immediate `op_list_prefix` call windows. It did not see the frozen public `S3.list_recursive`, URL construction or CLI dispatch windows. All 117 lines from those three windows were absent at capture. The native model requested `find_related_tests`; the lookup was unavailable and its result did not enter a later packet. Two runtime reads supplied the function evidence used in proof.

- H-001 correctly predicted that a successful paginator returning an ordinary key with an empty path and delimiter yields that key on BASE and drops it on HEAD. HEAD rewrites the empty prefix to `/` for its sibling-filter check. Independent source tracing linked the internal trigger to the unchanged public entry. Discovery 002 assessed the new test without a defect allegation.
- The proof response `violation_supported` used valid directional spans and correctly explained the changed predicate. The active gate was **post-proof investigation closure**, recorded as `first_loss_stage=investigation`. Two required revision-path obligations and two referenced source-scope obligations remained unresolved. The missing public contract and authority were separate gaps. Absence of an authoritative requirement was optional at this gate. The semantic check remained `not_established`, and the runtime withheld candidate creation. Qualification, reflection, independent verification and promotion were never reached. Final inspection was 1/2 with 65 unresolved records.

Metaflow result and proof assessment (private validation artifact retained locally) · Native proof response (private validation artifact retained locally)

### Ragas #2331

AST identified the module import change and both `evaluate` bodies. The new runtime import reached the model as diff, alongside both function bodies. The BASE `TYPE_CHECKING` import block, both external definition windows and the documentation window never entered the provider request. The model noted the new import and cast, but said existing imports were retained. It did not connect the old type-checking-only name binding to a runtime `NameError` at the cast. Its `fix_consistent` assessment concerned separate NaN and null handling. Its speculation about import cycles or node behavior remained an open question.

One `resolve_receiver(n.get_text)` call ran and returned ambiguous/unsupported binding. The result was not delivered in a follow-up. The requested `resolve_import(EvaluationResult)` never executed. The second estimated reservation exceeded the [private account amount omitted] cap after [private account amount omitted] settled. The first substantive evidence gap preceded discovery, and the first operational loss was the follow-up admission denial. All three units were packed. One received no assessment and none was conclusively inspected. Zero hypotheses, admissions, proof calls, candidates or verifications. There were 44 unresolved records.

Ragas result (private validation artifact retained locally) · Raw response (private validation artifact retained locally)

### Dask #12144 initial

AST identified `_colorize`, lexical/AST fallback delivered both complete helper bodies, and the public byte-channel caller window remained absent. One unit was inspected and the model requested no exploration. It wrongly claimed a change from a space-padded `#  2080` to `#002080` and called it a fix. The BASE doctest already expects `#002080`. A standalone Python formatting probe, with no Dask imports, confirmed that the exact string and integer format specs both produce `002080` for the example. Positional powers of 256 and reversed shifts also agree for the three scoped byte channels converted to built-in integers. The first analytical error was an incorrect behavioral interpretation **after both function bodies were delivered**. There was no defect hypothesis, candidate, proof, reflection or verification. The result retained 31 unresolved records.

Dask result (private validation artifact retained locally) · Raw response (private validation artifact retained locally)

## Financial and operational reconciliation

| Case | Responses | Input tokens | Cached reads | 30m writes | Output tokens | Reasoning tokens | Provider sec. | Wall sec. | Settled charge |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Falcon | 2 | 14,256 | 0 | 14,250 | 1,413 | 23 | 22.654 | 32.742 | [private account amount omitted] |
| Metaflow | 3 | 21,439 | 0 | 21,430 | 644 | 0 | 10.056 | 23.152 | [private account amount omitted] |
| Ragas | 1 | 7,705 | 0 | 7,702 | 433 | 0 | 5.642 | 13.888 | [private account amount omitted] |
| Dask initial | 1 | 5,962 | 1,169 | 4,790 | 169 | 0 | 4.208 | 17.171 | [private account amount omitted] |
| **Total** | **7** | **49,362** | **1,169** | **48,172** | **2,659** | **23** | **42.560** | **86.953 case sum** | **[private account amount omitted]** |

The 12-hour write count was zero. Reads and writes are included in input counts, and reasoning tokens are included in output counts. All seven responses used the expected model and settled before the next transmission. No duplicate transmissions, automatic provider retries, unresolved charges or reservation shortfalls occurred. The case-cap refusals for Falcon and Ragas were pre-wire, and the broker advanced after reconciling each case. The aggregate authorization left **[private account amount omitted]** unused. Subtracting measured usage-derived cost from the owner-reported [private account amount omitted] gives **[private account amount omitted]** arithmetically. The provider wallet was not remeasured. Historical [private account amount omitted] remains separate.

Per-request financial ledger (private validation artifact retained locally) · Batch completion receipt (private validation artifact retained locally)

## Historical comparison and highest-impact corrections

| Metric | Falcon historical → current | Metaflow historical → current |
| --- | --- | --- |
| Frozen wire witness lines | 11/40 → 25/40 | 66/165 → 48/165 |
| Complete witness windows | 0/5 → 4/5 | 3/5 → 2/5 |
| Correct frozen behavioral trigger | Partial binding lead → exact absent optional case | Correct → correct |
| Native proof calls | 0 → 0 | 0 → 1, valid and supportive |
| Typed candidates / verified findings | 0 / 0 → 0 / 0 | 0 / 0 → 0 / 0 |
| Provider requests / settled cost | 4 / [private account amount omitted] → 2 / [private account amount omitted] | 2 / [private account amount omitted] → 3 / [private account amount omitted] |

Observed improvements are specific to these reruns. Falcon delivered the exact contrasting bodies and recovered the correct behavioral trigger. Metaflow advanced through proof even though fewer frozen witness lines arrived. The comparison changes reviewer version, retrieval, prompt/stage behavior and financial admission. It does not identify Graphify as the cause, and demonstrated verification effectiveness remains zero in both historical and current runs.

1. **Close investigation obligations with directional source.** Metaflow recovered the root and a correct proof but lost the candidate at the investigation boundary. Add targeted retrieval and admissible evidence for the exact unresolved BASE/HEAD obligations and the public/default-argument call chain. Keep the independence checks. Measure obligation resolution, typed candidate conversion and verified findings.
2. **Allocate admission across stages.** Two case caps limited analysis. Falcon spent on discovery after already recovering the root, and Ragas could not follow its import question. Test stage-aware planning that forecasts the next proof or exploration reserve and trims redundant context under the existing ceilings. Measure proof reservations admitted, units inspected and wire spend at the same limits. Keep authoritative pre-wire holds and no automatic retries.
3. **Rank specific contract and caller evidence.** Metaflow missed three windows totaling 117 lines, Falcon missed 15 unchanged test lines, Ragas missed its BASE import contract and Dask missed its public caller. Test bounded alternate lexical matches per file, fixture-receiver and callback provenance, and exact CLI dispatch leads. Include ambiguous counterparts and measure actual serialized evidence, not only graph extraction.
4. **Ground language semantics in both revisions.** Dask's wrong padding claim survived complete helper delivery. Use directional examples from existing source such as the BASE doctest, plus deterministic local language facts where supported, before marking a behavior-changing fix. Measure control rationale correctness separately from final allegations. Benchmark authenticated graph reuse for Dask independently because the cold graph degraded and this batch showed no directly graph-attributed wire witness.

[Historical Falcon result](20261222-falcon-native-results.md) · [Historical Metaflow result](20261222-metaflow-source-recovery-native-results.md)

Native launcher and frozen scorer each exited 0. The native launcher used the private file delivery as a transient broker environment value, then invoked the existing `run.py native` path. Scoring command was `.venv/bin/python -B .validation/post-overhaul-batch/score.py native`. The final ledger separates a broker denial from the child gateway's shadow accounting. Reviewers should distinguish wire-delivery success, provider agreement, evidence entailment and independent verification when interpreting this trace.
