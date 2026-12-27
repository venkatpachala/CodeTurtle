# R10.5 completion and R11–R12 deterministic qualification

## Baseline and scope

Feature branch `feat/investigation-agent-reliability` starts this cycle at `c7b6215`, preserved by `safety/r105-r12-start-c7b6215`. The exact baseline Git checkout passed 1,648 tests with 21 documented skips, including the tuple-key abstention regression that followed the previous full run.

This task uses restricted local tests and source-only historical replay. No model generation, credential changes, target execution, publication or push form part of qualification. Historical labels and archived model answers remain evaluator-side.

## Architecture and disposition

| Area | Implemented and qualified scope | Remaining limitations |
| --- | --- | --- |
| R10.5 claim closure | Authenticated runtime declaration identity, exact changed HEAD line selection, directional binding and path facts, claim-specific coverage IDs, conditional candidate progression and partial refutation | Unsupported relationships remain unresolved. H-002 retains its refuting model judgment. |
| R11A budgets | Review-wide monotonic cancellation and wall ceiling, shared active retrieval allowance, local graph and tool accounting, bounded stage telemetry | A local or provider operation that cannot be interrupted cooperatively can finish after a deadline. Its late completion does not create additional authority. |
| R11B receiver provenance | Explicit fresh no-argument construction, ordinary instance binding, exact literal attributes and constructor anchors. Authenticated cross-file constructor/fixture leads carry conditional status only. | Factories, injection, ambiguous aliases, inheritance with uncertain dispatch, descriptors, external types and mutation outside the restricted path remain unproved. |
| R11C navigation | Multiple lexical matches, qualified definitions, authenticated static source captures, import aliases, supported callback/partial leads, guarded imports and literal command hints | CLI and process boundaries do not become direct calls. Complete unchanged caller bodies can still be absent or omitted. |
| R11D graph delivery | Authenticated exact BASE/HEAD graph load, relationship source anchors, provenance through lexical selection, source deduplication and SDK retention accounting | Graph extraction is incomplete. Exact artifact reuse only. Arbitrary cross-revision incremental reuse and inferred runtime call edges are unsupported. |
| R11E API facts | Directional export declarations, signature change, supplied compatible BASE invocation, rebinding, conditional consequence and documented intentional change | A declaration or documented lead cannot establish external use, runtime import or backward compatibility authority. |
| R12A independent verification | Fresh-constructor rule recomputes exact binding, literal state and selected return path. An exact unchanged class compatibility contract is required for the supported rule. | The verifier abstains outside the restricted construction, dispatch and authority domain. No inferred stability policy or broad missing-dependency waiver. |
| R12B static checks | Bounded expressions, short-circuit logic, format conversions, arithmetic and comparisons, argument rebinding, guarded import source leads and known exceptions | Explicit named-builtin assumptions in offline checks do not qualify live verification. No generalized equivalence or dependency import validation. |
| R12C feedback | Structured source-supported concerns and compatibility warnings, separate report/JSON/explain and evaluator volume counts | Unresolved/refuted hypotheses stay in analytical traces. Advisory precision and usefulness have not been measured with native inputs. |

The semantic pipeline retains authenticated BASE/HEAD observations and records conditional scope before candidate construction. It positions a conditional compatibility candidate at an exact changed declaration where available. The final source verifier reconstructs the allowed receiver and invocation from directional source and checks the explicit contract independently of proof-model agreement. Canonical scripted controls produce a nonblocking verified finding with authority and an unresolved verification plus a nonblocking advisory without authority. Advisories cannot enter a publication payload or satisfy policy obligations. High/critical-only blocking still depends on verified findings.

## Original thirty-case R10.5 coverage

The fixtures are independent of the four historical PRs. References are test module names under `tests/`. Rows that exercise only abstention or a conditional relationship retain that disposition.

| Case | Regression contract and result |
| --- | --- |
| 1. Inserted positional parameter | `test_r105_binding` records the old and new target for the same invocation. |
| 2. Unchanged fifth positional fallback | `test_r105_binding` records the displaced fallback and HEAD default. |
| 3. Missing dictionary key | `test_r105_path` and `test_r105_closure` evaluate the selected fallback branch. |
| 4. Present dictionary key | `test_r105_path` evaluates exact literal lookup. |
| 5. Compatible keyword | `test_r105_closure` and `test_constructed_method_verification` preserve equal outcomes. |
| 6. New keyword-only argument | `test_r105_binding` preserves the relevant positional/keyword shape. |
| 7. Ordinary instance method | `test_r105_binding` models ordinary method binding under explicit assumptions. |
| 8. Overloads | `test_r105_binding` and `test_repository_exploration` select the runtime implementation. |
| 9. Receiver attribute | `test_constructed_method_verification` reads the literal constructor assignment. |
| 10. Unreachable callback | `test_r105_path` leaves the unselected callback outside the selected path. |
| 11. Reachable callback | `test_r105_path` abstains when the callback affects the outcome. |
| 12. Missing relevant dependency | `test_r105_path` and `test_investigation_evidence_admission` retain unsupported behavior and coverage gaps. |
| 13. Irrelevant exception constructor | `test_r105_closure` selects the return path without resolving the other branch. |
| 14. Dynamic dispatch | `test_r105_binding` and `test_r11_navigation` retain ambiguity or unsupported status. |
| 15. Decorator-altered signature | `test_r105_binding` abstains unless the declaration and binding mode are supported. |
| 16. Property receiver state | `test_constructed_method_verification` withholds verification. |
| 17. Custom mapping | `test_r105_path` never calls a custom mapping. |
| 18. Corrected expected BASE | `test_r105_closure` requires independent outcome facts and retains original refutation. |
| 19. Intentional break | `test_constructed_method_verification` records HEAD documentary counterevidence without inferring compatibility authority. |
| 20. Public API without repository caller | `test_constructed_method_verification` records conditional binding risk without an impact claim. |
| 21. Private helper with unresolved caller | `test_hypothesis_investigation` retains the public precondition and dynamic alternate path. |
| 22. Incomplete operation | `test_investigation_evidence_admission` rejects a cropped body as whole operation evidence. |
| 23. Wrong revision | `test_investigation_evidence_admission` rejects wrong or foreign source identity. |
| 24. Conflicting evidence | `test_hypothesis_investigation` preserves unresolved mechanical conflict. |
| 25. Unsupported invocation | `test_r105_binding` and `test_hypothesis_investigation` retain an unsupported status. |
| 26. Conditional candidate | `test_r105_closure` carries assumptions and original unresolved dependency identities. |
| 27. Independently verified positive | `test_constructed_method_verification` drives canonical review and deterministic verification. |
| 28. Missing required authority | Canonical control in `test_constructed_method_verification` has a typed candidate and no finding. |
| 29. Equivalent changed implementation | `test_r12_semantics` compares supported exact-input expressions. |
| 30. Ambiguous evidence | `test_hypothesis_investigation` withholds a verdict where caller scope remains ambiguous. |

Separate navigation, transport and runtime tests cover cross-file aliases, callbacks, dispatch and subprocess leads, positive and ambiguous lexical matches, missing graph, graph serialization, resource limits, exact SDK payloads and accounting. Fixture-provider conditions cover source leads. General dynamic fixture and injection resolution remains outside the verified family.

## Historical diagnostics

Evaluator-side archived Falcon H-001 advanced from unsupported invocation to a conditional supported candidate scope. Both directional operation obligations are satisfied. Four deferred dependency obligations retain two coverage identities, and receiver feasibility, dispatch and expectation authority are not established by this replay. H-002 keeps its archived `violation_refuted` model result and unresolved runtime disposition. The Metaflow historical proof trigger remains unsupported in the bounded evaluator.

A separate offline SDK replay used read-only pinned source, the production reviewer projection, scripted repository questions and post-hoc scoring. This replay tests the actual serialized bodies. It does not infer model attention or native quality.

| Historical input | Profile | Retained lines | Complete windows | Retrieval queries | SDK characters / scripted calls |
| --- | --- | ---: | ---: | ---: | ---: |
| Falcon | Lexical | 25/40 | 4/5 | 19 | 65,353 / 3 |
| Falcon | Combined | 25/40 | 4/5 | 33 | 87,272 / 4 |
| Metaflow | Lexical | 66/165 | 3/5 | 14 | 64,469 / 3 |
| Metaflow | Combined | 66/165 | 3/5 | 24 | 64,604 / 3 |

Falcon per-window retained lines were 8, 9, 4, 4 and 0 for both profiles. Metaflow retained 28, 20, 0, 0 and 18. Neither profile recovered Metaflow's separate unchanged public caller and URL-building bodies. The last window is CLI URL parsing and partial callback selection. A generic directed caller query reused authenticated same-file source outside the evaluator windows. Its tool feedback was omitted under the prompt cap, and the scripted route retained 48/165 lines and 2/5 windows. Both combined artifacts loaded for each case. Falcon indexed 200 files per revision with 65 omissions per revision. Metaflow used 200 per revision with 278 omissions per revision. Combined delivered four graph-origin Falcon context rows and one Metaflow witness-bearing graph-origin row.

On six independent fixture repositories, lexical and combined each retained 12/12 complete caller windows, using 14 and 20 queries respectively. Combined qualified eight graph-seeded windows and four lexical-fallback windows. Cold extraction plus authentication for the two-file measurement took 153–157 ms per revision. Exact validated reuse took 4.0–4.3 ms. These are single-fixture timings.

Ragas source inspection located the BASE guarded import at lines 15 and 24 and the HEAD module-scope import at line 7. No import initialization or execution was tested. Scoped Dask replay of `_colorize` agreed on five explicit tuples under bounded builtin assumptions, including `(0, 32, 128)` mapping to `#002080` in both revisions. This is not general equivalence.

Falcon's archived third provider response arrived 31.668 seconds after bundle start while only 7/16 queries, 2/80 spans and 10,693/100,000 retrieval characters had been used. The old 30-second retrieval deadline expired during mixed wall time. In fake-clock qualification, 40 seconds of provider wait followed by 2 seconds of local work leaves 28 seconds of the active retrieval allowance and 258 seconds of the 300-second wall budget. Two concurrent local workers running for 2 seconds consume 4 seconds of shared allowance.

## Integration regressions and independent review

The committed intermediate tree regressed both optional-graph health tests. Additional lexical matches exposed an exact source preview whose final blank line was omitted by text serialization. The mismatched range was rejected, and the adequately supplied context was incorrectly marked clipped. The corrected preview preserves the matched line and a valid physical range. Both controls pass without weakening context health.

Independent reviewers checked the evidence gates, active budgets, navigation and scoped advisories. The integration fixes retain completed evidence references after late deadline checks, charge parallel graph preparation per worker, defer expired local lookups, and mark shadowed constructor aliases ambiguous. They also keep explicit owner expectations ahead of inferred class contracts and withhold the constructed-method rule and advisory when HEAD documents an intentional break. Historical and new scripted evaluation records are scored independently of reviewer inputs.

## Validation and local checkpoints

The exact clean checkout of implementation commit `cf79f6e6f85a2476e9c6daa860a0fc652063824b` and tree `f10947203a100e182a7e646c6c1ab34375f1a700` passed **1,711 tests with zero failures and 21 skips** in 141.75 seconds. The baseline `c7b6215` passed **1,648 tests and 21 skips**. The 63 additional tests cover the implementation and its controls. The integrated focused runs passed 143 and 136 tests. Qualification used the existing restricted Bubblewrap supervisor with `CT_MEASURE_EXTRACTION=1` and fresh artifact directories. The full command used `validate.py <clean checkout> -q -rs --tb=short` and exited successfully.

The skips cover three dedicated frozen benchmark tests, six preserved diagnostic replay cases, seven historical disposition checks requiring preserved inputs or a source mount, and five live Docker tests. The first baseline attempt used a Git archive and failed four repository identity checks because the archive lacked commit metadata. The clean detached checkout resolved all four without changes to tests.

| Commit | Scope |
| --- | --- |
| `9da8fc1` | Reconstruct fresh receiver paths against explicit contracts |
| `baac997` | Account for active retrieval time independently |
| `2d7ebda` | Route conditional candidates through pinned source checks |
| `b78311e` | Retain authenticated graph and cross-file navigation evidence |
| `355b2b4` | Expose authenticated nonblocking review advisories |
| `b66fab5` | Compare bounded formatting and guarded import source |
| `cf79f6e` | Preserve retrieval health and conflicting verification evidence |

Both local main and the local origin/main tracking reference were still at `8a2242ae586102e6c13114bec845b318fc5aaebb` when qualification closed. No paid inference or publication occurred.

## Next development diagnostic

Freeze one independently selected previously unseen introduced compatibility regression and a matched intentional or behavior-preserving control before requesting an authorization. Start with one case. Preserve pinned revisions, graph/lexical source attribution, exact request bodies, lifecycle events and evaluator isolation. Score hypothesis, selected-path authority, verified finding and advisory independently. A future owner-approved proposal may use the existing 12-call and 300-second ceilings. Recheck prepaid credit and prepared-request estimates before admission. Keep reconciled usage and financial limits authoritative. This cycle requests no spending authorization.
