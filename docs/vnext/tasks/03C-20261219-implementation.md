# Original03C — bounded admission, canonical reuse and prepared requests

Status: scoped implementation and deterministic qualification; owner acceptance pending. Real-model exact token qualification is PARTIAL/BLOCKED. AuthorCodex,2026-12-19. Parent `798b933a5ac492a09c9072e70e8574d20af01ceb`. Approved [design](03C-20261219-context-admission-design.md). Artifacts `.validation/03c-implementation-20261219/`. No03Ccommit, inference, dependency/model changes or next-task transition.

## Authorized03Bcheckpoint

Owner-authorized17saved members were verified against proposal SHA256 `f46cb9acb6a9b79285a5e572313cc293cd43c1319520cf7cc86dfbeadfab5838`,707acceptedsourceentries,3007disclosedhistoricaldependencies, exactparent/branch and emptyindex. Localcommit `798b933a5ac492a09c9072e70e8574d20af01ceb` has parent `bec67afd9e949498feec1bef718a6e2e70876764` and tree `ba64a702a3a37fabd080a9498baba873abe9a465`. Committedmembership/content/tree verify and everypreexistingworkingtreefilewaspreserved. ApprovedSTATE committed fromsavedbytes; newer03Clifecycle retained separately. No push. Receipt `checkpoint-receipt.json`.

## Problem and corrected execution

Previously questions were processed owner-depth-first, HEAD thenBASE. Graph mode always paid for graph and lexical; every required capture reserved another workslot/read even when a canonical lookup window already contained the complete witness. Four shared workslots could be exhausted between relevant lead retrieval and capture.03Bpacking could deliver captured source faithfully but could not repair that admission loss.

`run_semantic` still selects its existing admitted batch (normally two units). `retrieve_context_questions` now calls `schedule_questions`: stable owner buckets offer a first supported HEAD role (or BASE for removed owners), then complementary roles, unsupported queries last. This does not inspect future batches or reset a budget. Candidate lookup uses optional graph first, existing AST role checks, and lexical fallback when graph is unavailable, ambiguous, invalid, irrelevant or has no fitting required witness. Per-hit parsing failures preserve fallback eligibility. Side/path/provider-mode-specific cache keys cannot confuse graph-only with completed lexical work. Other `query`/`search` callers retain the original default both-provider route.

`_role_candidates` retains existing bounded direct-syntax relevance checks and raw graph relationships; it is not a new resolver. `rank_candidates` prefers fitting source, then exact reusable canonical source, with original order as a stable tie. Incoming callers may cross files while the qualified seed path constrains changed-symbol identity. Outgoing callsites must still resolve the actual requested target definition; an unrelated helper or callsite cannot fulfill its role.

`_reusable_source` checks current immutable source and backend observation identity: snapshot, side, revision, normalizedpath, exactphysicalrange/text, fullfilehash/excerpthash and observationID. Reuse also obeys the original100line/4000character capture limits. A preview is not a canonical observation. A longer window is not silently sliced into a new authenticated record. `_capture` reuses only after role relevance checks, charges retained reference metadata, and preserves independent questionIDs/outcomes. Fresh capture still reserves a workslot and rereads source. Actual AST/authentication reads remain measured even where capture work is avoided. Existing03Bmandatory-first packing authenticates/deduplicates source bodies and preserves distinct role refs through the actual SDK.

Example: a graphlead points at `client.py:4`; its canonical window covers exactly `def submit(x):` and `return checked(x)` at lines3–4. After validating `checked`imports the changed qualified function, the same immutable window can fulfill the caller role without another capture. BASE andHEAD still have separate records even with identical text. A window containing `return helper(x)` cannot fulfill a question requiring the helper definition.

### Last-admission refinement

There is no blanket production rule discarding an uncached lookup simply because one workslot remains. Before lookup the returned range/capture viability is generally unknown; the lookup itself may yield complete reusable source. Explicit capture/query exhaustion still produces deferred obligations. A separate conservative logical-query last-slot control was executed: it loses betaBASE and one witness in each mode. This is a disclosed narrowing of predictive predeferral in the design, supported by the reproduced loss, not a claim that a last-slot optimization was implemented. It avoids guessing dependency or source completeness. No hidden prefetch or extra budget.

## Prepared request and token contracts

`core/gateway/request.py` introduces frozen `PreparedRequest`, `TokenIdentity` and `TokenCount(exact/estimated/unavailable)` plus `admit_tokens`. The provider prepares the installedSDK-normalized model/messages/schema/options/streaming payload once, with endpoint hash and optional qualified model/tokenizer/template/renderer identity. `AIGateway.generate` prepares once across retries, re-admits count before `provider_start`, then invokes that same request. Direct `generate`/`structured_generate` use the same route. Legacy injected/otherproviders without the contract remain unavailable-count paths; they cannot accept a supplied exact counter silently.

The `_PreparedClient.chat` guard compares reconstructed normalized parameters to immutable prepared JSON immediately before actual SDKtransport and sends those immutable parameters. It reuses installed Ollama message/tool copy helpers, including empty-image/tool normalization. HTTP tests compare full actual payload equality, not prompt substrings. This relies on inspected pinned private SDKinterfaces and requires requalification on SDKupdates.

An exact injected result must bind the preparedrequestID and nonempty matching modeldigest/template/tokenizer/renderer identities. Admission checks `input + unchanged output reserve <= configured context`; overflow/identity drift denies before HTTP/provider-attempt accounting. Every retry uses the same request identity and separately re-admits counting. There is no automatic token-based context expansion or generation reduction. Missing usage is null; measured0 remains0. Existing character/call/time admission and03Bpacking remain intact.

No real exact counter is installed or qualified, and no modeldigest/server-template parity was established. Defaultstatus is unavailable, not estimated/exact. Injected tests establish mechanics only. Exact-overflow fails closed; automatic real-token repacking is not claimed. Token subtask remainsPARTIAL/BLOCKED, with the smallest bounded qualification proposal in [native diagnostic proposal](03C-20261219-native-diagnostic-proposal.md). This blocker does not trigger an architecture cycle, new tokenizer or dependency installation.

## Affected files and complexity

Production: `core/review/context_selection.py` (scheduling,relevance factoring,fit/reuse/rank/fallback); `core/repository_knowledge/snapshot_graph.py` (provider-selective cache/lookup); `core/input/tools.py` (nativeproviderselection and canonicalregistration); `core/gateway/request.py` (newtypedcontracts); `core/gateway/providers/ollama_provider.py` (prepare/admit/guard/invoke/usage); `core/gateway/gateway.py` (retry-bound identity, nullableusage, telemetry). No verification/promotion/publication/model/prompt/extractor implementation changed.

Tests: new `test_03c_admission.py`, `test_03c_tokens.py`, dedicated `test_03c_evaluation.py`; updates `test_context_questions.py`, `test_gateway_http.py`, `test_00c_diagnostic_replay.py`. DocumentationSTATE/LLD/ROADMAP, approveddesign, thisrecord and diagnosticproposal. Exactinventory/hashes in `implementation-members.json`; fullvalidatedprojection is separate.

Let Qquestions, Bownerbuckets and Dmaximumrolesperbucket: currentstablebucket sort/round traversal is O(QlogQ + B×D), bounded by admitted question counts; ephemeralspaceO(Q). Candidate ranking is O(C logC), with key evaluation scanning up to Scanonical observations (Sbounded by existing20spans), hashing/comparing pinned source bytes and checking fit. Dedup uses exact full identities; no new index/database. AST parsing/scope checks and repeated authentication reads have their existing file/AST-dependent cost; do not describe the entire pipeline as linear. Request serialization/hash/SDKnormalization cost is proportional to bounded serialized input; tokenengine complexity remains unknown until qualified. Count/repack no hidden retry loop.

## Frozen evaluation and measured tradeoffs

The new end-to-end evaluator freezes original9cases/18sidetrees/48files/19labels/16witnesses;21actualquestions and strict18/19alignment remain. Independentprocesses select accepted03B707source before imports or candidate711source. Twelve arms (six algorithms×lexical/manualleads) execute9cases each:108passes, no errors/skips. Manualleads are independent controls, not new realGraphify extraction. Source/labels never change; labels remain outside targetsource/provider inputs. No targetcode or model executes; namespace-local fakeSDKanswers are unassessed. All existing4query/20span/16000character/30second retrieval caps,8192context/1100discoverygeneration remain.

| Mechanism | Lexical complete capture / role-linkedSDK | Manuallead complete capture / role-linkedSDK |
|---|---:|---:|
| accepted03B |10/16|7/16|
| breadth only |10/16|7/16|
| reuse only |12/16|11/16|
| conditional fallback only |10/16|12/16|
| combined |12/16|14/16|
| combined conservative last-slot control |11/16|13/16|

All three previously low-level-observed/capture-deferred manualBASEwitnesses now reach complete captures and actual role-linkedSDKrequests. OutgoingBASEhelper recovery is a different mechanism, not a fourth previously captured caller. Six-rolepressure is lexical2/6→4/6 andmanual1/6→4/6; latergamma stillstarves. Breadth-only swaps alphaBASE forbetaHEAD without changing2/6cardinality: a genuine BASEcomparisonloss/fairness tradeoff, not an unqualified improvement. Originalplainlexical3/6 and historicalscores remain unchanged; its missingfacadecap is incomparable to thismatchedbudgetcomparison.

Combined costs over9cases: lexicalworkslots22→16, reads123→125, bytes15077→14104, promptchars52172→56308, SDKJSONchars105705→110263. Manualworkslots26→18, reads107→73, bytes12737→9515, promptchars49434→65869, SDKJSONchars102748→120914, manualproviderqueries12→14. Report increasedreads/messages/providercalls individually. Distinct captured/deliveredownerinstances lexical6→7, manual7→8. Canonical low-levelwitnesscoverage lexical10→12, manual10→10; targetdefinitioncapture can legitimately exceed initialleadwindowcoverage.

Zero wrong-side/wrong-role observations and zero duplicate side-bound SDKspans in frozenmatchedroles. Identicaltext duplicates acrossrequests/sides rise763→813characterslexical and0→865manual: canonicaldedup cannot merge distinctBASE/HEADidentities or erase requiredrole refs. Not-covering-gold is not proven globalirrelevance. Repeatedfacadecalls are not duplicateactualproviderwork; cache/workslots/manualcalls are separate. Allomission reasons/prepackingcapture rows/actualrequests retained in `evaluation-summary.json` andrawcasefiles.

Lookupmedian/p95seconds (nearest-rank): lexicalbaseline .024887/.053782 (n16), combined .022473/.066257 (n16); manualbaseline .012049/.076234 (n16), combined .005355/.010050 (n18). RSSarmhighwaterKiB88452→87600lexical and87488→87452manual, cumulativeprocess not independent percasepeak. Onefixedexecutionperarm is descriptive, not a repository-scale or statisticalspeedup. Actualtokenconsumptionunknown; fakeSDKcounts ignored. No defectrecall inference. Graph-disabledarms makezero manualproviderqueries; existing disabled-provider rawlexical/SDKnoninterference tests pass. Intended03Cselectionchanges are not claimed byte-identical to oldrequests.

## Validation, failures and independent review

Exactcommands and childstatuses are in each newrun `command.json`; commands use existingrestrictedbwrap/prlimit, readonlysource/dependencies, clearedcredentials, noexternalnetwork, lockedofflineuv, boundedoutput and absolute deadlines. Trustedhostsupervisors use stdlib only. Maincommands:

- `python3 .validation/03c-implementation-20261219/checkpoint.py` — authorized03BcheckpointPASS.
- `python3 .validation/03c-implementation-20261219/validate.py <label> <pytest selections>` — red/focused/full/replayattempts preserved.
- `python3 .validation/03c-implementation-20261219/evaluate.py freeze` then `execute` —108childcasepasses; executedsupervisor retains its mistaken originaloutputroot. Newlycreated03Conlydirectory relocated tocorrectrun withreceipt; no sealed historicalentrychanged. Do not replay it without a freshoutput-directoryadaptation.
- `python3 .validation/03c-implementation-20261219/aggregate.py` — independentstagecounts/rawSDKwitnessaggregation.

Redretrievalrun5failures/5passes; tokencontract initiallyabsentcollectionerror. Intermediateimport/SDKnormalization/testassumption fixes retained; no silentretry. Fullinitialsuite6historicalmetadata-shape failures plus1118passes/8skips. Historicalprojection now independently asserts validpreparedidentity/unavailablecount before removing onlyadditivefields; exactarchivedrequest/schema/semantics checks remain. Targetedfinalreplay31passes. Finalfullsuite1129passes/zero failures/errors/5Docker+3dedicatedevaluationmodule skips,child0; finaltargeted31passes. All711currentprojectionentries match sealedfullsuite; no passingclaimfor failedattempts.

Independentimplementationreview found/recheckedthreeissues: capturelimits bypass, unusablegraphfallback and pre-denialproviderattempt accounting. Allfixedwithregressions; exactsixreviewedproductionhashes retained. Independentevaluationaudit rehashed53protectedinputs/711candidate/707baselineentries, all108cases, snapshots/caps/options and13,571prior03Asealedentries; independentlyrescoredrawSDKbodies andconfirmedgains/tradeoffs. Existing03Bseal/historicalmanifests andunrelatedfiles revalidated atfinalseal. No all-quality-gates/token-safety/productionclaim.

## Learning checkpoint

1. Why does a cache hit not prove an obligation is fulfilled? The cached record may be a preview, wrongside or unrelatedrole. Reuse requires exactcanonicalidentity and relevancesource; SDKdelivery is checked separately.
2. Why doesn't breadth scheduling solve sixroles/fourworkslots? Ordering reallocates opportunity; it creates no budget. Canonicalreuse saves actualcapturework, but laterbatches can stillstarve.
3. Why isn't counting JSONbytes enough for token safety? Serverchattemplates, schemahandling, modeltokenizer and outputreserve determine context. Preparedrequest identity prevents counted/sent drift; it does not qualify an absenttokenizer.

Ownerimplementationacceptancepending. TokenqualificationPARTIAL/BLOCKED andnativeinferenceproposalunapproved. Graphifyoptional/defaultoff, incomplete/dynamicrelationships, localhistoricalreplaydependencies, Docker/lock/platformgaps, unknownreal tokens and historicalnegativequality remain. No03Ccommit or laterphase.
