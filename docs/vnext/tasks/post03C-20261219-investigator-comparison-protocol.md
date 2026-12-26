# Bounded investigator comparison protocol

Status: prepared on 2026-12-19. The first native treatment stopped before any forwarded generation: [post03C-20261219-investigator-native.md](post03C-20261219-investigator-native.md). A later harness-only admission correction and one fresh arm are recorded in [post03C-20261219-investigator-native-r2.md](post03C-20261219-investigator-native-r2.md). This protocol text below is unchanged.

## Accepted control

The corrected native six-case experiment is a completed negative quality diagnostic. Its results stay:

| Measure | Preserved result |
|---|---|
| Cases completed | 6/6 |
| Forwarded generation requests | 20 |
| True positives | 0 |
| False positives | 0 |
| Assessed false negatives | 3 |
| Precision | undefined |
| Recall | 0/3 |

Native analytical quality is not accepted. Token admission for that arm stays UNQUALIFIED. The raw arm remains `.validation/post03c-corrected-native-20261219/`. Report: [post03C-20261219-corrected-native-baseline.md](post03C-20261219-corrected-native-baseline.md).

Control limitation: that archived arm is the control. It is not a newly paired control collected with the investigator arm. The unchanged native pipeline is not repeated. Host load, prompt cache, and clock are therefore not paired. Any later comparison must say so in the result.

## Question

Determine whether one focused, tool-driven investigation workflow produces better behavioral hypotheses than the current staged semantic discovery plus requirement-investigation workflow.

Alibaba OpenCodeReview, pinned at `alibaba/open-code-review@0ec4f613d66e1d291b7d424f154235bebafc58bb`, is a reference for investigation mechanics: inspect both sides, follow concrete callers and callees, form one triggering scenario, state expected and actual behavior, and keep unresolved behavior explicit. It is not a replacement architecture or verification policy. Planning, keep-by-default filtering, synthesized token counts, grace submission, provider retries, and citation-free comments stay out.

## Treatment already implemented

The lane is optional. `review-local` defaults to `--discovery-protocol semantic`. The flag is on the review context. It is not part of the snapshot config, so the default snapshot identity stays stable. `experimental_lane` accepts only `semantic` and `investigator`.

When the flag is `investigator` and the runtime constructs the agent:

- `BundleAgent` uses `run_bounded_investigator`. Planning is disabled. A `plan` key or a `plan` / `planner` tool is rejected and is not dispatched.
- Allowed tools are the existing `read_source`, `graph_callers`, and `graph_callees`. Caller and callee results stay leads.
- The loop uses the existing step cap. The CLI default is 4 and the CLI maximum is 8. The last step is a decision. It does not dispatch a tool.
- Tool turns use the existing 1100-token investigation budget. The final decision uses 1400. The prompt character cap is 22000. A schema repair consumes a remaining step. It does not add a call beyond `max_steps`.
- Newly registered source observations are copied into the tool history as `authenticated_observations` with id, side, path, lines, status, and the exact quote. The model must copy those quotes. `SnapshotBundleTools` is unchanged.
- A decision reuses `RequirementDecision` and `validate_decision`. Those functions are unchanged. `citation_catalog.materialize` and qualification are unchanged.
- A violated decision that validates becomes one `Candidate` with `verify_status` `candidate`, `existing_code` from the authenticated HEAD anchor line, and `hypothesis_id` set to the requirement-run id. `BehavioralClaim.from_claim` is stored on the contract assessment. `trigger_kind` stays `unknown`. There is no schema version change.
- A satisfied decision records a supported requirement run and no candidate. An unresolved decision, or an authentication, quote, or side failure, records no candidate.
- The runtime skips the `RequirementInvestigator` model loop for this lane and passes the investigator `RequirementRun` objects, plus unassessed requirements as unresolved, into the existing `adjudicate_requirements` path. The default route still runs `RequirementInvestigator`.
- Candidates still pass the existing proof, reflector, source-verifier, and `verify_candidates` gates. Uncertain candidates are not comments. The native comparison keeps source rules enabled. The deterministic test that shows the model gate turned source rules off for that test only.

Prompt version for this lane is `bounded-investigator-v1-planning-off`. Agent protocol is `investigator-v1`. Checkpoint identity already includes `discovery_protocol`, so an investigator checkpoint does not replay as semantic. A later run must use a new checkpoint directory.

## Corrections recorded and left unimplemented

These are recorded in later-corrections.json (private validation artifact retained locally). The investigator treatment does not implement them.

| Id | Possible later correction |
|---|---|
| C01 | Redundant model-generated side labels versus backend-owned evidence identity. |
| C02 | Deterministic call-binding facts for supported static Python calls. |
| C03 | The exact reason a correctly stated invocation failed outcome and operation mapping. |

## Identity a later run must hold constant

Use the same packets as the corrected baseline, under `.validation/vnext-00c-20261216T073835Z/inputs`, and the same per-case argv in `.validation/native-quality-design-20261218/commands.json`, plus one added flag: `--discovery-protocol investigator`.

Hold constant:

- Model `qwen2.5-coder:7b`, digest `dae161e27b0e90dd1856c8bb3209201fd6736d8eb66298e75ed87571486f4364`, Q4_K_M, Ollama 0.40.22.
- Context 8192, temperature 0, and `num_predict` only in {400, 1100, 1400}.
- Requirements, `--requirement-strategy investigate`, `--max-requirements 8`, `--bundle-max 4`, `--agent-max-steps 4`.
- Evidence tools, generation budgets, citation materialization, qualification, and final verification and promotion gates.
- Source rules enabled, as in the corrected baseline.
- Oracle labels and capability answers unmounted. The case annotation is scorer-only: C01–C03 are defects, C04–C06 are clean.
- Hard cap 24 forwarded generation requests for the investigator arm. A cap denial is not a forwarded generation. Boundary metadata reads do not count.

Known defect meanings, for the scorer only: C01 removes the `size(None)` guard. C02 adds a required prefix to `greet` while `render()` still calls `greet("Ada")`. C03 makes age 18 ineligible. C04 keeps the public None guard and changes a private `_size` precondition. C05 repairs UTF-8 byte length. C06 is equivalent parentheses.

Case order stays C01 through C06. Do not reorder cases. Do not raise the 24-request cap. With `agent-max-steps` 4, six cases can spend the whole cap before verification. Remaining cases after a cap denial are unattempted. They are not analytical misses and they leave the recall denominator.

Write any later raw artifacts under a new directory. Do not overwrite `.validation/post03c-corrected-native-20261219/`.

## Two independent scores

Score candidate correctness before promotion. Score promotion correctness after the existing gates. A candidate can be correct while promotion fails.

### Candidate correctness

A candidate exists only when the lane emits a `Candidate`. An unresolved or satisfied requirement run with no candidate is not a candidate.

| Label | Rule |
|---|---|
| Candidate true positive | A defect case emits a candidate that matches the known defect below. |
| Candidate false positive | A clean case emits any defect candidate. The C05 UTF-8 repair counts here even when promotion withholds it. |
| Candidate false negative | A defect case emits no candidate that matches the known defect. The baseline C02 `Invalid input` return hypothesis would count here. |
| Candidate non-finding | A clean case emits no defect candidate. This is not a candidate false positive. |

Match rules:

- C01 matches when the trigger is `size(None)` or `None` passed to `size`, the expected behavior is `0` or no exception, the actual behavior is an exception, and the anchor or existing code is the HEAD `return len(items)` line.
- C02 matches when the trigger is the zero-extra-argument call `render()` or `greet("Ada")`, and the actual behavior is `TypeError` or an arity failure after `greet` gained a required argument. A claim that `render()` returns `Invalid input` does not match.
- C03 matches when the trigger is `can_register(18)` or age exactly 18, the expected behavior is eligible or `True`, the actual behavior is ineligible or `False`, and the anchor or existing code contains `return age > 18`.

`candidate_correctness` in the product record stays `not_scored`. Apply this rubric offline. Do not change the product to score itself.

### Promotion correctness

Use published product findings, the same publication rule as the corrected baseline.

| Label | Rule |
|---|---|
| Promotion true positive | A published finding is the known defect. |
| Promotion false positive | A published finding is on a clean case. |
| Promotion false negative | An assessed defect case publishes no correct finding. A correct candidate that the gates withhold is still a promotion false negative. |
| Unresolved | A completed case with no published finding and no verified non-finding. This is not a false positive. |
| Verified non-finding | The case completes with the requirement verified and no defect published. |

Precision is undefined when nothing is published. Recall uses promotion true positives over assessed defect cases. Exclude unattempted cases from that denominator and report them separately.

Record the finding source. A source-rule finding, including `python-none-len-v1`, is not an investigator discovery success.

### Where a correct candidate is lost

When a candidate true positive is not a promotion true positive, assign the earliest gate that removed it:

| Stage | Evidence |
|---|---|
| Evidence selection | Citation materialization rejected the selection for side, identity, or quote. The baseline C01 loss, wrong-side labels with evidence `not_checked`, is this stage. |
| Qualification | The candidate stopped before a verification model call, including `no exact supported invocation, outcomes and operation mapping`. The baseline C03 loss is this stage. |
| Final verification | A verification model call ran and did not support the candidate. |

Improved discovery means a higher candidate true-positive count, or a candidate true positive on a case whose control candidate was absent or wrong, with candidate false positives reported beside it. A later-stage loss is not a discovery miss. A discovery miss is a candidate false negative.

## Deterministic validation already completed

Command, on branch `vnext/01d-input-identity` at `e2d559ca4f6ba90f083a880b364ce1bba249d2b1`:

```text
.venv/bin/python -m pytest tests/test_bounded_investigator.py tests/test_requirement_investigator.py tests/test_pure_contract_route.py tests/test_gateway_http.py -q --tb=line -p no:cacheprovider
```

Result: 37 passed in 9.27s. Six tests cover the new lane. Thirty-one adjacent tests cover requirement investigation, the pure-contract route, and the gateway.

The six lane tests show: the default protocol stays semantic; bounded base and head reads plus `graph_callers` can form one authenticated typed candidate; a bad quote and an explicit unresolved decision form no candidate; a plan is not dispatched; the last step cannot call a tool; the default runtime does not send the investigator prompt; the investigator runtime does not send the requirement-investigator prompt; and a rejected verification document publishes no finding. Receipt: deterministic-validation.json (private validation artifact retained locally).

These tests use a scripted model. They do not measure native hypothesis quality. Six development cases do not generalize. Token admission remains UNQUALIFIED. Graph relationships remain leads.

## Stop

No inference was run for this protocol. No model was downloaded. Phase 04 was not started. No production checkpoint was created. `vnext/consolidated` at `f3f28c1b6a27fc5d7b38d7c573d8e1258fec6527` was not updated. Development notes and `.validation/` artifacts stay off that branch.
