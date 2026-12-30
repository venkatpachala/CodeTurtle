# RI-11 incident and termination audit

## Source identity and reproduction

The accepted development checkpoint is `f4e1a9578a4732d3379026778766a1f8883dbdf4`, preserved at `safety/ri11-accepted-f4e1a95`. The native incident used `44ff7365e0b184fbe750ceed6ae133eada3d4e6c` with canonical P2 and sealed Click #2829 revisions `88328fc8743d43566081d9f17acad5f5552f5a87` and `b5464b7e065bdfd952b1532880941f1be07e4e2b`. Strict Graphify authenticated both revisions. The native journal and RI-10.5 qualification manifest passed their respective SHA-256 checks. An independent orchestration step recomputed the prior evaluator with the immutable request bytes, settled request hashes, exact Git blobs, and complete source ranges. Its full output matched the sealed `native/inventory.json`. The native request and response bodies, journals, and annotations remain private.

| Confirmed native request | Characters | BASE witnesses | HEAD witnesses | Critical producer | Critical consumer | Complete windows |
|---|---:|---:|---:|---:|---:|---:|
| Discovery | 21,990 | 47/47 | 17/99 | 22/22 | 0/76 | 3/9 |
| Proof | 21,891 | 47/47 | 21/99 | 22/22 | 5/76 | 3/9 |

The packet union contained 68/146 annotated lines. Each complete window was already complete in discovery. The proof carried 261 repeated source lines; five unique lines appeared for the first time after discovery. The constructor hypothesis was a plausible narrower field effect for an explicit Boolean type and omitted activation value. The ordinary required-flag failure also depends on registration, execution with an actual flag token, fallback resolution, and required-value validation. Proof saw a registration fragment. It lacked the complete consumer and the downstream consequence. A captured HEAD release-note fragment was absent from the proof, and its applicability to the model's trigger had not been established.

1. Initial discovery clipped a required relationship before the model proposed its lead. Its source assessment explicitly said the parser effect was unverified.
2. The model asked `find_value_consumers` about a field-qualified anchor. That lookup returned `ambiguous_or_missing_changed_anchor`. This status reached proof. A separate automatic operation-qualified lookup captured five lines of registration. The required role was unresolved at proof assembly despite that fragment.
3. The proof response was schema-valid. It asserted `violation_supported`, cited BASE and HEAD spans, declared no evidence gaps, and requested no tools. The proof-loop predicate was `while answer.source_request`. The **runtime** therefore set `model_concluded` before evaluating delivered obligations. The model supplied the signal under the runtime’s stopping rule.
4. The candidate gate saw two satisfied operations, two clipped relationship obligations and seven unresolved obligations. It withheld the candidate with `required source path unavailable or incomplete` as the first recorded blocker. The valid citation protocol did not establish semantic entailment. No independent verification ran, and no advisory or finding was produced.
5. The gateway had recorded two successful transmissions with no failure, denial or cancellation. The wall receipt was 19.34 of 300 seconds. At termination 76,119 of 120,000 aggregate prompt characters and ten of 12 generation opportunities remained. The proof itself was 109 characters short of its per-prompt ceiling, so any useful follow-up needed its own bounded packet. Both native requests settled at $0.038797 total with $0 outstanding. The pre-incident confirmed balance less recorded settlement is an accounting estimate of $0.431203.

The earliest observed evidence loss was discovery packing. The first failed recovery action was the mismatch between a field and its enclosing operation. The decisive premature stop was the no-tool branch of the proof loop. Candidate withholding was the appropriate consequence of the incomplete evidence. The existing stored-value improvement resolves the field-qualified lookup offline, while the five-line fragment alone leaves the full Click consequence unproven.

## Accepted continuation and termination decisions

This table describes the accepted baseline and identifies which components are authoritative. Source links refer to stable Git objects because the new implementation changes line numbers.

| Trigger | Owner and decision | Evidence and budget disposition |
|---|---|---|
| Discovery unit never assessed, has no lead, or hits discovery admission | Semantic scheduling and generation selects units and materializes allowable hypotheses | Timed out or omitted units remain partial. A source request may be deferred before proof. |
| No paired operation span or admission denies required source | `run_investigation` admits evidence using the snapshot-bound operation contract, then prepares the ledger | No proof or candidate proceeds until the relevant side has selectable source or authenticated absence. |
| Mandatory packet overflow | `pack_request_context` measures actual serialized prompt and separates required source; optional configured directional decomposition falls back through the same proof admission | Captures can remain omitted. A packet that never dispatches contributes no delivery. |
| Invalid proof response | `run_investigation` evaluates provider/schema state; one review-scoped schema repair where available | Only schema-valid work reaches proof reconciliation. Repair uses normal admission. |
| Directed request refused, unavailable, repeated, out of scope or beyond time | `source_tools.explore`, opaque source reader, and proof loop | Unavailable feedback can be useful once when admitted. Duplicate, late or exhausted actions terminate iteration. Capture and wire delivery are distinct. |
| Tool result omitted from the follow-up | `navigation_feedback_in_prompt` checks the registered envelope | No reassessment is sent as if evidence had been supplied. |
| Model returns with no next source request | `run_investigation` marks `model_concluded` | This baseline branch stops before checking outstanding obligations, even with local and transport resources remaining. |
| Received result has empty, conflicting or insufficient evidence | `validate_transition`, `delivered_roles`, `inspect_consumer_delivery`, and `investigation.conclude` | The backend rejects inconsistent direction, incorrect span bindings and unresolved required context. Exact mechanical counterevidence may bound refutation. |
| Corrected expectation is supported by existing authenticated source | `corrected_expected_outcome` can queue one derivative claim through normal admission | The original claim and disposition remain available. Correction does not grant contract authority. |
| Provider failure, financial denial, cancellation or unknown delivery | Gateway, atomic budget and broker authority | Terminal failures do not acquire more model work. Only confirmed unsent reservations can be released as unsent. |
| Typed candidate available | Independent verifier and publication policy | Candidate existence does not establish verification. Supported source rules, admissible behavioral scope and applicable authority are needed for a verified developer outcome. |

Relevant accepted source is `core/agent/semantic.py` at `f4e1a95`, lines 658–1026. Key boundaries are operation acquisition at 673–710, packet admission at 812–848, model-directed continuation at 869–899, source validation and evidence reconciliation at 900–922, typed candidate creation at 976–981, and terminal provider/budget/error handling at 994–1026. `core/review/investigation.py` owns requirement classification and evidence states. `core/review/source_tools.py` owns request validation and exact feedback binding. `core/review/supervisor.py` aggregates concurrent specialists. Its aggregation does not make the hypothesis-level continuation decision. `core/runtime/review_runtime.py` schedules independent verification and policy after candidates are produced.

```mermaid
stateDiagram-v2
    [*] --> Discovery
    Discovery --> Admission: material lead
    Discovery --> Unresolved: omission or no supported lead
    Admission --> Proof: paired bounded operation evidence
    Admission --> Unresolved: source or packet unavailable
    Proof --> DirectedRead: source request returned
    DirectedRead --> Proof: exact feedback delivered
    DirectedRead --> Reconcile: no useful read or packing refused
    Proof --> Reconcile: no model source request
    Reconcile --> Refuted: narrowly applicable authenticated counterevidence
    Reconcile --> Unresolved: mandatory evidence incomplete
    Reconcile --> Candidate: supported transition and applicable evidence
    Candidate --> Verification
    Verification --> Verified: independent supported verdict
    Verification --> Unresolved: unsupported domain or incomplete authority
    Proof --> OperationalStop: terminal budget or transport condition
```

## Disconnected comparison design

The admitted baseline is frozen at the exact accepted SHA. The six short historical exposure cells use the preserved mechanical admission driver, canonical Graphify P2, authenticated warm read-only cache, isolated target Git objects, and no native model. A distinct paired A/B family checks continuity against the previous directed mechanical source sequence. A third Click A family generates a source-neutral terminal response policy by deriving the scope and optional field request from the outgoing constructor and diff. It returns `unresolved` with no further tool request. It matches the historical stop decision's control shape and deliberately supplies no behavioral verdict. Its input differs from the paid prompt, and its responses are not the paid answers.

The baseline completed nine disconnected cells. The early-terminal baseline sent one discovery and one proof, carrying 71/146 annotated lines and four complete windows, with zero findings. The paired baseline retained 97/146 for A and 25/25 for B. The generic admission family used sealed source knowledge and captured 71/146 for Click A, 25/25 for Click B, 25/40 for Falcon, 48/165 for Metaflow, 29/103 for Ragas and 31/46 for Dask as authenticated source. Dask uses the existing warm artifacts, leaving the historical cold failure outside this treatment. A candidate may change request counts and source delivery. Matching profile, exact bytes, independently scored windows and the absence of false findings are assessed separately from finding quality.

The synthetic response policy never uses evaluator annotations, known triggers or historical provider answers. The reviewer namespace exposes the exact projected reviewer, the bounded case-only Git objects, the approved package runtime, the mechanical script, verified artifacts and writable output. The evaluator independently checks scope and attestation against target bytes after a run is sealed. Per-request metrics include complete windows, proof grouping, new source, repeated source, exact tool envelopes, and estimates based on actual hypothetical serialized payloads. No native usage occurred in this comparison.
