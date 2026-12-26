# Repository intelligence and bounded source exploration overhaul

Status: IMPLEMENTED / deterministic qualification complete / awaiting owner acceptance.
Task: owner-authorized repository-intelligence overhaul (original discovery/context responsibilities); no phase transition.
Base: `1c41e66acc3997113a023f85b90da89996732ff7`, branch `vnext/01d-input-identity`. Handoff: 2026-12-26 UTC.

## Outcome and boundaries

The canonical semantic route now defaults to graph-assisted lexical retrieval, with lexical-only as an explicit control. This default is the owner's requested product strategy, not a declaration that historical preferred-profile gates passed. Graphify remains an incomplete contextual lead provider. Actual artifact loads and graph-contributed observation identities are recorded; unavailable graph produces explicit degraded diagnostics and bounded lexical fallback. The closed experimental investigator is not reopened.

No inference, paid spending, external target execution, publication, commit, push or consolidated-branch update was performed. Native analytical quality, historical negative results, Phase04 precision/recall and exact real-model token admission remain unqualified. Historical Falcon and Metaflow results are unchanged. No held-out annotations were used. Synthetic expected witnesses are evaluator-only annotations, not search hints supplied to the reviewer.

## Observed failures and corrective flow

Previously overload declarations could hide the actual implementation, consumer captures omitted relevant binding imports, lookup/capture consumed capacity before relevance selection, and model-directed navigation was absent from the default semantic protocol. During this work a fitting NAV observation was also found to lose admission behind verbose metadata. Independent review found exact-limit field overhead and overwritten omission flags; both now have passing regressions.

1. `ReviewRuntime` selects explicit retrieval profile and `EphemeralGraphStore` when no persistent store was configured. `SnapshotGraphStore` constructs/loads independently authenticated BASE and HEAD artifacts. Lazy extraction uses the existing restricted Graphify runner, not target imports or host execution. Extraction has an absolute deadline: at most eight seconds and half remaining retrieval time per lazy side. Configured artifacts are authenticated, not blindly repaired.
2. `python_symbols.overloads` and `definitions_by_name` distinguish genuine imported typing overload stubs from runtime implementations. `changes` and `excerpts` use the same qualified path/scope/span selection. Stub-only changes map to the applicable implementation; conflicting real definitions stay ambiguous. Unknown or shadowed decorators are not assumed to be overloads.
3. `plan_context_questions` retains side-specific evidence roles. `retrieve_context_questions` ranks relevant operation/caller windows before capture; `_caller_span` includes necessary imports when they fit. Graph leads and lexical results share the same query/span/character/time admission and canonical source deduplication. Missing graph relationships never establish dependency absence.
4. `run_semantic` accepts one closed `SourceRequest` in a missing-context assessment or unresolved proof. `source_tools.explore` performs at most two distinct model-directed lookups per review, including failed attempts, within existing budgets. Discovery may reassess and an unresolved proof may use its remaining existing proof turn. No new provider-call allowance, planning lane or agent framework is introduced. Failed lookups provide bounded feedback rather than inventing success.
5. `pack_request_context` retains mandatory changed/role evidence first, then fitting authenticated navigation evidence, then optional metadata. Backend-registered packet identity prevents forged NAV serialization. Omission markers and field overhead count against the same serialized-character limit. Delivery is recorded only when the actual submitted prompt contains the observation IDs; a successful lookup is not SDK delivery.
6. Existing EvidenceView, evidence transport, expectation qualification, reflection, independent verification and deterministic high/critical-only policy remain in force. Navigation is context-only; it cannot create arbitrary proof spans, establish reachability or grant verified status. Source outside the admitted proof scope may still leave the claim unresolved.

## Six supported tools

These are model-selectable closed structured requests in the existing semantic contract, not a separate provider-native function-call loop.

| Tool | Supported operation | Limits / uncertainty |
|---|---|---|
| `search_code` | Literal text search in the existing bounded source/test index | No regex or shell; top ranked bounded hits; incomplete index explicit |
| `find_file` | Filename substring in eligible snapshot source/docs | Eight returned paths; locating a file does not read it |
| `read_source` | Exact side/path/line, AST-focused authenticated excerpt | Existing 100-line / 4,000-character capture ceiling; oversized operations remain incomplete |
| `read_diff` | Authenticated nearest pinned hunk | Exact diff hash; other hunks omitted explicitly |
| `graph_neighbors` | Directional callers/callees/imports/tests leads | Raw incomplete graph; authenticated source required; no inferred absence |
| `resolve_symbol` | Qualified runtime implementation with declaration ranges | Ambiguous definitions unresolved; no universal dynamic resolution |

For example, `from typing import overload` declarations followed by `def parse(value): return value.strip()` resolve to that final implementation, while retaining declaration spans separately. An unchanged consumer `from api import parse; def consume(x): return parse(x)` is captured with its import and complete body if within limits. This identifies a potential dependency; it does not prove every invocation reaches it. A search for `parse` is literal and cannot become executable code or a regex attack.

All source operations use immutable revision inventory, normalized eligible paths and authenticated file/excerpt hashes. Repository text is untrusted data. Secrets, private configuration, operational AI files and vendor paths remain excluded. Pre-cancelled work defers without lookup; failed admitted work stays charged. Historical model-directed checkpoints require recapture rather than silently replaying unauthenticated history.

## Reference implementation inspection

Inspected the cached official [Alibaba OpenCodeReview revision 0ec4f613](https://github.com/alibaba/open-code-review/tree/0ec4f613d66e1d291b7d424f154235bebafc58bb), Apache-2.0. All 206 cached source files match saved SHA256 and Git blob identities. This is a pinned source inspection, not verification of today's upstream HEAD; a live pinned-page fetch was unavailable. No Go code or dependency installation was executed and no upstream implementation was copied.

Actual mechanisms inspected: `internal/tool/code_access.go` pins old/new revisions; `code_search.go` bounds git-grep time/hits/query/output; `file_read.go` bounds output and marks omissions; `internal/agent/grouping.go` validates related-file partitions; `internal/llmloop/loop.go` records tool failures and bounded completion conditions. Prior source inspection includes behavior/review task and workflow completion paths. CodeTurtle adapts revision-aware access, explicit tool feedback and bounded follow-up through existing BundleBuilder/snapshot/semantic interfaces. It does not adopt permissive comment filtering as verified-finding policy or replace its verification architecture.

Graphify remains installed 0.9.50, pinned upstream `43d54acbfa9e731f7a592bb582c1f4b9d48ed73e`; existing dependency/license checks and restricted serial extraction remain. Projection remains bounded to 200 files / 2 MB with explicit coverage and quarantine. No Neo4j/Qdrant/embedding infrastructure was added.

## Frozen offline comparison

Six independently annotated synthetic repositories: overload/constructor receiver, public cross-file signature, private helper, callback, intentional repair and refactoring. Same immutable snapshots and physical budgets across profiles within each case. Before/after repositories contain the same fixture source; synthetic Git object timestamps/locations may differ. These exposed development fixtures are not held-out or native-quality evidence.

Each profile has twelve changed-operation and twelve consumer/import windows (BASE plus HEAD for six cases). Retention is measured in actual OpenAI provider `build_body` serialization using a non-forwarding scripted completion path. These are serialized SDK inputs, not native model reasoning. No token usage is fabricated.

| Measure | Before lexical | Before graph+lexical | After lexical | After graph+lexical |
|---|---:|---:|---:|---:|
| Complete changed operations | 10/12 | 10/12 | 12/12 | 12/12 |
| Complete consumer/import windows | 8/12 | 8/12 | 12/12 | 12/12 |
| Authenticated delivered observations | 20 | 19 | 24 | 24 |
| Graph-contributed observations | 0 | 8 | 0 | 8 |
| Valid direct relationships delivered | 0 | 8 | 0 | 8 |
| Summed prompt characters | 53,514 | 57,158 | 67,182 | 71,864 |
| Physical retrieval queries | unknown | unknown | 13 | 15 |
| Admitted source spans | unknown | unknown | 24 | 24 |
| Charged source/metadata characters | unknown | unknown | 14,372 | 18,318 |
| Canonical runtime artifact loads | unknown | unknown | 0 | 10 |

Eight independently supported direct relationships are preserved, not newly discovered by this repair. Overloaded receiver and callback reference coverage comes from complementary source/lexical navigation, not fabricated graph edges. Twelve artifacts were constructed and store-load validated; ten are actually loaded by canonical runtime in this paired probe (other sides use lexical routing). A separate default-no-cache runtime regression loads both sides using actual lazy restricted extraction. Missing configured artifacts produce degraded diagnostics and retained lexical evidence.

Across both profiles operation retention is 20/24 to 24/24, consumer/import retention 16/24 to 24/24; final observation authentication is 48/48. Increased serialized context is a real cost. Graph adds provenance and structural leads here, not additional final witness coverage over corrected lexical. Small fitting probes do not demonstrate arbitrary large-file capture or complete relationship coverage. Baseline lacked new telemetry: unknown counts remain null, not zero.

## Budget audit and proposal

Production limits are unchanged: four retrieval queries, twenty source spans, 16,000 charged characters, thirty retrieval seconds; existing 22,000-character prompt / 120,000-character aggregate / twelve provider-call / 300-second review limits. Two directed lookup attempts share those physical limits. Failed work is not refunded. Lazy graph extraction is bounded within retrieval time; unsupported platforms degrade explicitly. Cross-review graph persistence requires a configured authenticated artifact directory.

A same-snapshot offline allocation probe found: four queries retained three of four role windows and located a contract filename, but could not read it (9,437 prompt characters). Six queries retained all four role windows and the contract (11,309 characters). Proposal only: separately qualify a configurable six-query source-exploration profile, retaining all other bounds. It is NOT enabled. No promise of six roles within four admissions.

Graph profile conservatively avoids bundle checkpoint reuse: the replay regression makes four scripted calls versus lexical's three (two fresh contrasts versus one reused contrast). This existing cache distinction is disclosed, not a hidden retry. Actual native latency, tokens and cost were not measured. Large functions, dynamic dispatch, uncertain aliases, decorators, subprocess/CLI reachability and incomplete graph relationships remain bounded/unresolved.

## Tests, failures and independent review

Exact clean projection: **773 entries**, accepted base plus 21 proposed code/test members, excluding old dirty preview and investigator interfaces. Final focused suite: **254 passed / zero failed**, 47.52 seconds. Final full suite: **1,498 passed / zero failed / 21 skipped**, 160.41 seconds. Both ran `CT_MEASURE_EXTRACTION=1` using pinned Graphify inside the no-network, credential-free, read-only-source Bubblewrap test profile. Actual controlled Graphify extraction is distinct from scripted LLM protocol tests; no native inference occurred.

Commands: `CT_MEASURE_EXTRACTION=1 .venv/bin/python -B .validation/ri-overhaul/test_projection.py final4 [focused test paths and pytest arguments]` and `CT_MEASURE_EXTRACTION=1 .venv/bin/python -B .validation/ri-overhaul/test_projection.py final4 -q -rs --junitxml=<artifact-directory>/full-final4.xml` for the full suite. Exact subprocess argv is saved in `test-command-final4-158865260550453.json` (focused) and `test-command-final4-158946101573630.json` (full). The inner full command is `/venv/bin/python -m pytest -p no:cacheprovider -q -rs --junitxml=<artifact-directory>/full-final4.xml`; exit 0. Do not run against the richer dirty tree and call it this qualification.

Preserved fail-before probe: two failed / four passed, exposing overload runtime selection and callback import/body loss. Initial broad qualification found four regressions (three legacy report test doubles lacked provenance; one graph-default checkpoint expectation assumed lexical reuse). Compatibility uses safe provenance access; replay tests now explicitly cover both profiles and retain verification invariants. Intermediate wrong test path and stale exported assertion failures are retained in logs, not omitted. Final counts above are the passing sealed source.

Skips unchanged: five explicitly gated live-Docker tests; three dedicated frozen evaluation modules; six missing 00C replay mounts; one missing preimplementation source mount; six missing frozen diagnostic inputs. They are not passed tests or new runtime isolation qualification.

Independent source review found and confirmed fixes to navigation priority, exact-limit field overhead and omission flag merging; final recheck reports no additional verified blocker. Authentication, proof scope and downstream verification gates remain intact. Independent evaluator inspected annotations and wire artifacts, confirmed direct-edge denominator eight, both-side witness counts and the need to avoid double-counting full-suite duplicate fixtures. Review is source/artifact inspection, not independent native quality assessment.

## Clean implementation boundaries

No staging or commits performed. `.validation/ri-overhaul/commit-proposals/proposal.json` contains exact bytes, modes, previous hashes and patch hashes. Three dependent proposals:

1. Overload-aware symbol identity: four code/test files.
2. Default complementary graph retrieval and evidence retention: thirteen code/test files.
3. Bounded semantic source tools and delivery diagnostics: four code/test files.

Sequential patch application onto the accepted HEAD reproduces all 773 tested source hashes. Individual partial-boundary test suites were not run; qualification applies to the complete dependent series. Parent, real index and consolidated branch unchanged. Old preview work, closed investigator, README/workflows/package changes, internal planning Markdown, validation artifacts and credentials are excluded. Local engineering records remain outside the implementation patches.

## Concepts and acceptance boundary

An AST identifies syntactic ownership, not universal runtime dispatch. A graph edge is a contextual lead, not authenticated source or semantic proof. An authenticated source window establishes exact bytes and revision; a fulfilled role additionally needs relevance; a model request must actually contain that window; independently verified behavioral authority remains a separate gate.

Runtime-definition indexing is O(N) AST traversal. Initial bounded lexical indexing is O(S) eligible source bytes with cached AST/source; literal query scanning is O(S) within that bounded index. Candidate sorting is O(K log K), packing serializes bounded candidate packets and may be quadratic in the number of bounded candidates; it is not token-exact admission. Model-directed attempts are capped at two and use the existing shared budget. Artifact authentication remains linear in its bounded inventory/content. No universal static analyzer is claimed.

Interview checks: Why skip an overload stub? It specifies type cases without owning runtime behavior, and only validated imported stub decorators qualify. Why preserve failed lookup cost? Work was consumed and refunding permits unlimited exploration. Why not publish after a graph match? Provenance and role relevance do not establish the authoritative expectation or an introduced violation.

Await owner review of implementation, measurements and proposed commit boundaries. The six-query proposal and any future native evaluation require separate authorization. Do not rerun Falcon/Metaflow/Ragas/Dask or begin another phase automatically.
