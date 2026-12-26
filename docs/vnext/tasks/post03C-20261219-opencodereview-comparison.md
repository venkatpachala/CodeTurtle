# OpenCodeReview comparison against the post-03C bottlenecks

Status: read-only source comparison, ready for owner review. 2026-12-19. No production edits, inference, installs, model changes, commits, or retrieval redesign.

Upstream is Alibaba `open-code-review` at commit `0ec4f613d66e1d291b7d424f154235bebafc58bb` (2026-12-19, tree `16e79f677defce6a441fb145de060b04f144ff5c`), Apache-2.0. The inspected tree is `.validation/opencodereview-comparison-20261219/upstream/` (private validation artifact retained locally). Mechanisms below are paraphrased. Upstream tests were read, not executed.

Two CodeTurtle states stay separate:

- Accepted native diagnostic and checkpoint `e2d559ca4f6ba90f083a880b364ce1bba249d2b1`: 1,129 deterministic passes. Fresh diagnostic: 16/16 source windows delivered, 0 promoted true positives, one 03C false positive on C05, C03/03B interrupted and unassessed. Token admission unqualified.
- Unaccepted working-tree corrections: 1,170 passes. `qualify_transition` and `citation_catalog` exist on disk and are not part of the accepted diagnostic arm. They are the smallest existing seams for two of the five bottlenecks. They do not establish native defect-recall improvement.

Independent notes: loop and citation (private validation artifact retained locally), behavior and grouping (private validation artifact retained locally).

## What the upstream product actually does

`internal/workflow/run.go` `Run` starts review and behavior analysis in two goroutines and waits for both. It returns comments and an analysis report side by side. It does not pass the behavior report into review promotion.

The review arm is a tool loop, and it is not a one-pass design. `Agent.Run` groups changed files and dispatches groups. Planning runs only when the template requires it and the size thresholds say so; a planning failure continues with no plan, and later rounds drop the plan so it cannot cap later search. Each review round can emit comments, then a model filter, then another round until no new comments or a token budget stops it. A grace request after budget exhaustion may only submit a comment or finish. Context compression is another model call. Comment relocation can be another model call when deterministic placement fails. Provider retries exist beneath that. A matched experiment has to count every one of those calls.

Behavior analysis is a second tool loop. It can read and search pinned old and new revisions, stores observations, and accepts a markdown report. `validateAnalysis` requires nonempty markdown under 256 KiB, a completion label of complete, partial, or unknown, and, when `[[obs-…]]` IDs appear, that those observations exist and did not fail. A report with no citations is explicitly accepted. Nothing in that function checks that the prose matches an authoritative requirement or a before/after outcome.

Grouping is changed-file affinity with caps, not a call-graph. An optional model grouping step runs only for uncertain cases and falls back to the local partition.

The Python rule document is a prompt. It tells the model to favor precision and to confirm `None` handling by reading the caller. It is not a checker.

The review filter prompt keeps doubtful comments, protects behavioral-change comments from removal even when the filter thinks they are wrong, and says a slightly wrong quote should not remove a true claim. The backend removes the IDs the model names. It does not check that a cited diff line actually refutes the comment. That policy must not become CodeTurtle’s verified-finding gate.

## Bottleneck by bottleneck

### 1. Wrong reading of the requirement

CodeTurtle path on accepted 03C: `core/agent/semantic.py` `run_semantic` can record `fix_consistent` for a bounded example. `core/intent/investigator.py` `RequirementInvestigator.run` then proposes and verifies separately. `validate_decision` checks citation shape, a HEAD anchor, and BASE attribution. It does not derive the expected value from the requirement. On C05 the first neutral reading of the UTF-8 byte-length rule was correct. The later proposal reversed it to character count, the verifier authenticated the `encode` line, and 03C published a blocker.

Upstream behavior prompts ask for before/after scenarios and an intentional-change distinction. `validateAnalysis` does not enforce that. A better prompt might have produced a better C05 explanation. It would not have stopped the false positive.

Smallest adaptation already written, still unaccepted: `core/verification/pure_contract.py` `qualify_transition`. Inside the existing pure-expression domain it separates ineligible, eligible-but-unresolved, and exactly mapped expectations, and it blocks the unbound C05 claim from generic supported promotion. The neutral interpreter stays fallible. Call-binding and other effectful scopes stay on the existing path. An earlier `fix_consistent` opinion stays a fallible opinion, not a veto.

### 2. Vague hypotheses and missed caller impact

C02 delivered `render()` and the new `greet` signature. Neither arm stated the one-argument binding failure. 03C guessed a return string of `"Invalid input"`.

Upstream behavior tools can search and read authorized unchanged files on both pinned revisions, and the prompts walk from a changed function to unchanged callers. Search is clipped, and a missing match is not proof that no caller exists. Grouping would not have changed this fixture: both files were already in the prompt. Dynamic Python dispatch is unresolved there as well.

Smallest CodeTurtle adaptation: before a behavioral claim is accepted, require an explicit chain through the existing snapshot tools — public invocation, changed callable, observed binding or result — with unchanged source eligible as evidence. Do not add a search engine. This spends model calls and still fails on aliases.

### 3. Citation and position errors

Six completed C01/C03 final-verifier responses failed exact quote checks. The observation IDs existed and the ranges were inside the files. The quotes dropped the function header while still starting at line 1, and one repair emitted literal newline escapes. The source needed for a correct quote was already bound.

Upstream `internal/diff/resolver.go` places a comment by normalized text search in hunks and file content, then unique cross-file relocation, then an optional model rewrite of the snippet. A comment is collected even when no location is found. A first matching run is not a unique match, and a later rewrite can change the evidence the model selected. That would dodge the header-omission failure mode and would also accept a similar line on the wrong side. It is the wrong direction for CodeTurtle’s side-bound citations.

Smallest adaptation already written, still unaccepted: `core/verification/citation_catalog.py` `build_catalog` and `materialize`. The model selects an existing evidence ID. The backend rebuilds the exact side, revision, range, hashes, and bytes, then the old decision guards still run. Legacy bad quotes still fail. A correct citation does not make a `refuted` verdict valid.

### 4. Contradictory verifier decisions

All six completed C01/C03 final responses said `refuted` while the rationale described the real defect. Fixing the quotes would still leave the HEAD-counter, reachability, and BASE-attribution guards rejecting those refutations. The candidates were lost at a wrong verdict, not only at a bad quote.

Upstream’s filter prompt tries to reduce rationale/verdict drift by asking for analysis before IDs, and it prefers keeping a doubtful comment. That is a recall-leaning prompt, not a check that the verdict matches the source. Its behavior report’s `DeclaredCompletion` is a self-label, separate from whether the run finished. The first accepted report is frozen. It does not become a verified finding.

Keep CodeTurtle’s typed unresolved disposition. Do not flip a contradictory refutation into support. Do not replace `core<isolated-runtime>/verify_loop.py` `verify_candidates`, `core/verification/source_verifier.py` `verify`, or `ReviewRuntime.run` promotion with keep-by-default filtering.

### 5. Too many judgments, or the 7B model

The upstream path can add planning, repeated review rounds, a filter, relocation, compression, a grace submission, provider retries, and a parallel behavior loop. It is not evidence that fewer judgments are better. CodeTurtle’s staged path did reverse itself on C05 and did contradict itself on C01/C03. That shows inconsistent judgments. It does not show that the stage count caused them, or that model size is the only cause. Temperature was 0 and several paired prompts were identical, so some divergence is also run-to-run model variation.

A simpler ongoing loop is a hypothesis worth testing only as a configured treatment: one investigator, planning off, same evidence tools, same hard budgets, and the same authentication, expectation, and promotion gates. Its output is a typed candidate, not a published comment. Raw candidate quality and final promotion stay separate scores. Optional planning is a later ablation and must consume an existing admission rather than a hidden extra call.

Upstream behavior budgeting synthesizes token counts locally when the provider omits them, and it allows one designated submission after the cumulative budget. Do not adopt either. Unavailable usage stays null. Exact token admission stays unqualified.

## Affected CodeTurtle functions

| Seam | Role in a future experiment |
|---|---|
| `core/agent/semantic.py` `run_semantic` | Current discovery, typed hypotheses, and proof requests |
| `core/agent/bundle_agent.py` `run` | Legacy tool-history path that can host a bounded investigator lane |
| `core/intent/investigator.py` `RequirementInvestigator.run`, `validate_decision` | Where C05’s expectation reversed |
| `core/verification/pure_contract.py` `qualify_transition` | Unaccepted expectation safeguard |
| `core/verification/citation_catalog.py` `build_catalog`, `materialize` | Unaccepted backend citation selection |
| `core/verification/source_verifier.py` `verify`, `validate_finding_decision` | Exact trigger, HEAD refutation, reachability, BASE attribution |
| `core<isolated-runtime>/verify_loop.py` `verify_candidates` | Quotas and the rule that uncertain candidates are not comments |
| `core/reflector.py` `reflect_candidate` | Changed-path scope with authenticated unchanged witnesses |
| `ReviewRuntime.run` | Supported final record required before a product finding |

## Experiments, in order

1. After the unaccepted corrections are accepted or explicitly pinned, compare the current staged review with one bounded tool-using investigator. Same installed `qwen2.5-coder:7b` digest, same six cases, same source packets, planning off, and the same final gates. Planning, filters, compression, relocation, grace, and retries count against the existing 24-request arm cap and 48 total. Do not cut the baseline to four requests per case. That would stop C01, C03, and C05 before their final verifier and bias the result. Keep all 12 cells. C03/03B stays interrupted. The first successful request is the availability check. A load failure stops with no retry. This is not a benchmark of unmodified OpenCodeReview.
2. On frozen complete evidence packets, with labels hidden, split the tasks: choose the required before/after outcome, state the caller-binding hypothesis, pick a side-specific evidence ID, and give one verdict. Score those separately from full-chain promotion. Direct success with composed failure supports an orchestration hypothesis. Direct failure supports task difficulty on this model. It does not by itself prove that a larger model would succeed.
3. A second model, same packets and protocol, only after a separate identity and resource check. Changing the model and the orchestration together cannot isolate either one. No download is authorized now.

## Limitations

This inspection did not run upstream or CodeTurtle, and it measured no recall, precision, or latency. Prompt text is not an enforced mechanism. Tool schemas enforce shape, not truth. Unknown callees, dynamic dispatch, arbitrary requirements, and the fallible neutral interpreter remain. Six development cases do not generalize. Equal source delivery is not defect recall.

Stop for owner review. No implementation follows from this report.
