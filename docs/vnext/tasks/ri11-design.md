# RI-11 decision record

The failure is a control-flow ordering error. The model's absence of a source request ended the proof loop. Only afterward did CodeTurtle assess required role receipts and confirm that promotion lacked adequate evidence. A wider prompt or more global calls would have left that terminal branch intact.

## Before and after

```mermaid
flowchart LR
    D[Discovery] --> H[Scoped hypothesis]
    H --> P[Proof request]
    P --> Q{Model requested source?}
    Q -->|Yes and admitted| N[Authenticated lookup]
    N --> P
    Q -->|No| R[Reconcile current proof evidence]
    R -->|Sufficient candidate scope| V[Independent verification]
    R -->|Gap| U[Unresolved]
```

```mermaid
flowchart LR
    H[Scoped hypothesis] --> P[Proof and bounded model reads]
    P --> R[Reconcile current wire bytes and obligations]
    R -->|Supported| C[Candidate]
    C --> V[Independent verification and report]
    R -->|Mechanically refuted| F[Scoped refutation]
    R -->|Unresolved, with actionable source| B{One cycle and budget available?}
    B -->|Yes| S[Read or reuse exact role evidence]
    S -->|Source reaches packed request| T[One reassessment]
    T --> Z[Reconcile current wire bytes again]
    Z --> C
    Z --> F
    Z --> U[Explicit unresolved disposition]
    B -->|No| U
    S -->|No new transportable evidence| U
```

The second reconciliation can produce a candidate, a scoped refutation, or an unresolved result. It cannot enter another automatic cycle. Discovery, model-directed proof reads, atomic gateway admission, and independent verification keep their existing owners. The investigation ledger retains the first proposed conclusion and the automatic decision, request identity and actual delivery independently of the final disposition.

## Termination audit

| Boundary | Owner | Stop or transition |
|---|---|---|
| Discovery eligibility and valid schema | Admission and semantic parser | Record excluded unit, missing basis, invalid response, or scoped hypothesis. |
| Claim and source scope | Investigation admission | Unavailable paired anchor defers before proof. Scope gaps remain explicit. |
| Source request | Source tools | Duplicate, unsupported, unavailable, canceled or deadline-limited lookups are terminal for that action. |
| Proof and requested read loop | Semantic runtime | Schema repair remains bounded. The ordinary dependent-read limit still applies. |
| Terminal assessment | Investigation ledger | Supported scope, authenticated refutation and mechanical contradiction take precedence over recovery. |
| Recovery | Deterministic recovery policy | Require a specific outstanding obligation, novel source and available call capacity. One automatic reassessment at most. |
| Reassessment packet | Source and context admission | Verify exact required tool envelopes or role observation transport in the packet. Missing transport blocks the extra call. |
| Dispatch | ReviewBudget and gateway broker | Atomic time, cancellation, model and financial checks remain authoritative. Denial is terminal. |
| Candidate | Semantic transition validation | Paired citation requirements and required role obligations must still hold in the current packet. |
| Verification | Independent source verifier | Check supported trigger, current paired source, receiver and authority. Unsupported scope stays unresolved. |
| Publication | Deterministic policy | Apply existing thresholds and preserve uncertainty. |

## Verification obligation audit

| Claim | Logically required scope | Placement and decision |
|---|---|---|
| Direct supplied pure invocation | Same invocation, matched binders, exact corresponding operation, observed result under the supported evaluator | Existing narrow operation-coverage exception already removes some whole-file requirements for this scope. Retain independent verification for publication. |
| Public compatibility behavior | Trigger, changed operation, same public path, relevant caller/context if used in the claim, and exact applicable authority | Context questions remain provenance-bound. Inference from a plausible expected value supplies no public expectation. |
| Conditional receiver hypothesis | Receiver assumptions and selected operation on both sides | Remains conditional unless supported independently with construction and invocation provenance. |
| Same-class registration | Constructor, registered write, unchanged consumer and the exact paired scope the rule can recompute | Recovery acquires source only, and required consumer evidence still has to reach the active proof. |
| Fresh local cross-object return | Producer initialization, public invoking method, unique locally constructed receiver, exact ordered registration then consumption, paired complete source and unchanged authority | Candidate needs the new exact role transport. Verifier recomputes the storage and return. Dynamic constructor, method shadowing or changed authority abstains. |
| Introduced exception through external or dynamic parser | Complete causal chain plus observable consequence and equivalent BASE trigger under a supported domain | Current narrow cross-object rule is return-only. Claim remains unresolved. |
| Pre-existing behavior | Identical validated consequence for the same bounded trigger | Existing bounded refutation may close that trigger. Inferred equivalence or matching exception classes cannot close it. |

Required source coverage and transport serve different purposes. The incident had pieces of the constructor and consumer in the catalog, and far fewer in the current proof. The missing dependency rows were not proven redundant for a public CLI claim. RI-11 therefore corrects the timing of recovery and adds a narrow supported verifier domain while keeping the public CLI requirements. A backend operation can safely reoffer captured source. Neither a graph edge nor a previous model assessment can substitute for a current proof packet or independent semantic evidence.
