# RI-11 evidence-driven investigation — 2026-12-30

Proof continuation is a runtime decision. An eligible unresolved claim can receive one reassessment using authenticated newly delivered evidence. The independent verifier can replay an explicit same-file fresh-object registration and return, using the existing authority and source contracts. [Engineering record](tasks/20261230-ri11.md)

# RI-10 behavioral investigation closure — 2026-12-30

Native Python, lexical retrieval and Graphify remain canonical. Optional selective routing treats external CALLS as navigation and binds raw reuse to an immutable artifact and query. Independent verification checks the order and outcomes of narrowly supported fresh-receiver registrations. [Engineering record](tasks/20261230-ri10-closure.md)

# RI-10 investigation context — 2026-12-30

Bundle-local discovery memory links authenticated changed operations to later consumer proofs. Shared budget advice guides compact packing. A partial producer window can guide a source request. Only independently supported claims can become verified findings. [Engineering record](tasks/20261230-ri10.md)

# RI-9B operational repair — 2026-12-29

Strict combined evaluation authenticates the indexed BASE and HEAD graph artifacts before any semantic work. Both are retained through the review. A failed prerequisite is an operationally unassessed review. Ordinary report-only mode retains explicit degraded fallback. Only a trusted, request-bound broker acknowledgement can confirm an unsent reservation after socket handoff. The host journal remains authoritative for external spend. [Engineering record](tasks/20261229-ri9b-operational-repair.md)

# RI-9A behavioral impact — 2026-12-29

The semantic reviewer follows bounded receiver, value, callback and command relationships over authenticated snapshots. It can use a changed documentation entry as contextual evidence. A separate source rule can verify an omitted default reaching a guarded return under an unchanged compatibility declaration. Dynamic dispatch, actual process execution and applicability of informal text remain open. [Engineering record](tasks/20261229-ri9a-behavioral-impact.md)

# Repository retrieval reconciliation

The canonical reviewer combines bounded native, lexical and graph candidates under the shared retrieval budget. Distinct source anchors receive capacity from each admitted provider before role selection. Shared anchors retain provenance, and optional graph metadata can be omitted when it would displace original source. Claim-directed test and documentation discovery contributes contextual source. Verification continues to establish applicability and behavior independently.

Discovery advances another admitted unit when cached tool feedback has already reached the reviewer and a repeated assessment would compete for a discovery turn. The default report keeps concise evidence and disposition, with detailed records in the existing structured artifact. See the [RI-8 engineering record](tasks/20261229-ri8-retrieval-reconciliation.md).

# Repository intelligence

A review shares one Python index over its pinned BASE and HEAD snapshots. The index authenticates reads and reuses file-local syntax by content hash. Each revision supplies its own module inventory and import resolution. Graphify and lexical retrieval remain available under the existing review profile. Native Python navigation can recover direct call sites, callback references, and bounded argument or return paths using source alone.

The semantic review uses the existing source-tool lifecycle for both the native index and the other retrieval providers. Source observations are admitted under shared budgets and counted as delivered only when they appear in a request. A separate deterministic rule evaluates a narrow cross-file default transition with exact paired sources and an unchanged compatibility declaration. The rule treats ambiguous resolution, missing authority, and partial capture as unresolved. See the [RI engineering record](tasks/20261229-ri-program-extended.md).

# Repository intelligence first slice

The canonical review uses pinned Python source and existing lexical and Graphify providers. A changed top-level literal default can now yield a source-backed continuation through one explicit import. The continuation enters investigation under the existing proof and verification boundaries. See the [RI architecture decision and qualification](tasks/20261229-ri-program-first-slice.md).

# Iterative source investigation — R13D

A semantic hypothesis retains a trace of completed navigation actions and their current-request delivery. Adaptive proof can use several bounded source actions through the existing budget and tool lifecycle. A source-only constructor/consumer check independently reconstructs a fresh receiver when exact origin, consumer and compatibility declaration are available. Source navigation still leaves runtime relationships unresolved. [Qualification and decisions](tasks/20261228-r13cd-iterative-investigation.md).

# Claim-directed repository intelligence — R13B

The existing snapshot coordinator ranks distinct source operations and treats graph/syntax relationships as navigation. Bounded receiver clues and changed-attribute reads can nominate a contextual consumer. Its original source must authenticate, fit a request and receive a claim/prompt-specific delivery receipt before it can contribute to analysis. Acquiring source never satisfies a behavioral obligation automatically.

Graphify remains canonical with lexical fallback. Missing initializer nodes can use an authenticated declaring-class caller seed; conflicted endpoints remain quarantined. No general data-flow engine or new service is introduced. Prompt identity is `semantic-contract-v13-claim-context`; native analytical effectiveness and broad callback/cross-file coverage are unqualified. [Evidence and limits](tasks/20261228-r13b-claim-directed-intelligence.md).

# Bounded context delivery — R13A

The semantic reviewer keeps the full authenticated audit ledger while constructing a smaller model-visible projection. Required directional operations remain atomic; repeated selectable source spans can reference those same in-request bodies. Requested repository-tool results take priority over automatic relationship metadata and retain source/provider provenance through deduplication.

The default prompt cap remains fixed. An opt-in OpenAI proof ceiling borrows only mandatory capacity from the unchanged shared aggregate; actual provider and financial reservations remain authoritative. An opt-in two-question fallback is limited to independent dependency-free top-level operations, preserves original source and never bypasses final verification. Unsafe or unavailable splits remain explicit unresolved context.

The original R13 reviewer remains frozen; the new prompt identity is `semantic-contract-v12-context-delivery`. Mechanical admission improves without establishing native analytical accuracy. [Implementation and limitations](tasks/20261228-r13a-context-evidence-delivery.md).

# Claim-specific verification and developer feedback

The review runtime shares a monotonic wall deadline and an active retrieval allowance across workers. Provider waiting remains part of total review time. Graph and lexical results guide authenticated source capture, and the evidence ledger records delivery and omission.

A conditional candidate preserves the receiver assumptions and claim-specific evidence obligations. The verifier can replay ordinary method binding and selected paths for a restricted fresh constructor and an unchanged explicit compatibility contract. An applicable contradictory requirement or intentional-break declaration withholds verification. The local report can show a separately authenticated advisory without changing the decision or publication eligibility. [Qualification](tasks/20261227-r105-r12-qualification.md).

# Investigation reliability — 2026-12-26

The canonical semantic pipeline separates authenticated operation scope, hypothesis-specific candidate obligations and final verification. It shares authenticated source within the existing directional evidence store. Each adaptive worker can prioritize one proof-ready hypothesis before remaining discovery. The gateway prices the prepared request against current headroom and retains authoritative reservation and reconciliation at transmission.

Repository tool requests use the existing bounded read-only coordinator. Result provenance tracks structural graph leads, exact capture, packing and confirmed delivery as separate stages. The canonical policy and publication path continue to consume only independently verified results. [Scope and qualification](tasks/20261226-investigation-agent-reliability.md).

## Prior architecture records

# Analytical engine overview — 2026-12-26

The canonical semantic path groups pinned change units by operation and admits fitting batches. One review-scoped coordinator combines Graphify and lexical discovery with targeted Python syntax checks. Source snapshots and evidence identities govern every observation. Missing graph sides appear explicitly in the review and retain lexical eligibility. Navigation maps describe signatures, relationships and paths, while proof receives authenticated operation source and authority.

Up to two independent bundles share cancellation, local lookup admission, provider-call and financial budgets. They each keep a separate hypothesis and evidence view. A typed source request can acquire missing context within existing discovery and proof turns. Evidence and candidates join before independent verification, deterministic policy and publication. Uncertainty survives the join. Exact native model/token qualification and whole-repository context coverage remain open.

[Implementation and measurements](tasks/20261226-analytical-engine-overhaul.md).

## Prior architecture records

# High-level design
Modular monolith with isolated verification workers. Retain current core/ and cli/ layout; logical boundaries are not a mandate to migrate files. CLI, eventual REST/MCP/CI all use one application service. No mandatory network databases or microservices.

```mermaid
flowchart TD
  A[CLI / CI / MCP] --> B[Review service and orchestrator]
  B --> C[Sealed BASE and HEAD / scope manifest]
  C --> D[Change classifier and impact planner]
  D --> E[Context service]
  G[Snapshot-bound Graphify adapter] --> E
  L[Exact / lexical source lookup] --> E
  V[Optional semantic retrieval] --> E
  E --> F[Rules and bounded defect discovery]
  F --> I[Hypothesis investigation]
  I --> E
  I --> J[Verification planner]
  J --> K[Static and bounded pure checks]
  J --> M[Isolated BASE / HEAD runner]
  K --> N[Evidence classification]
  M --> N
  N --> O[Pure policy and coverage]
  O --> P[Canonical report and publication]
```
Shared infrastructure: model gateway, review/task scheduler, content-addressed artifacts, existing checkpoints/worker, eventually local SQLite where needed, structured events. Source of truth is snapshot; Graphify and other indexes are derived. Model output untrusted; only runtime can record validated observations and checks. Review execution status independent of decision. No external telemetry or inference in local-only mode.

ADRs (retained from Notion): 001 modular monolith; 002 immutable snapshots; 003 typed contracts; 004 bounded custom agent runtime; 005 evidence-gated findings; 006 deterministic policy; 007 isolated workers; 008 pluggable providers (Graphify primary candidate); 009 local persistence; 010 evaluation-driven development. ADR-011 proposed: use Graphify rather than custom full graph extraction, conditional on qualification. ADR-012 proposed: first release committed Python changes and selective executable verification. Record alternative, consequences and measured justification before changes.

Resource pools: bounded CPU/index work, model calls (initial local concurrency 1), sandbox jobs (initial 1). Enforce overall monotonic deadline plus per-call timeout and budget reservation; cancellation propagates to child processes. Do not hold database transaction while awaiting model. Persist partial records atomically. REST optional later; local CLI must not require server. Detailed interfaces in LLD.

## Conditional investigation scope

Authenticated operation bodies may produce conditional candidates through bounded argument binding and path analysis. Receiver feasibility, ordinary dispatch and expectation authority remain explicit verification obligations. Conditional candidates remain withheld pending independent evidence. See [R10.5](tasks/20261227-r105-claim-closure.md).
