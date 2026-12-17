# Implementation roadmap

Phase gates are sequential for dependent changes; benchmark and documentation work continuous. Dates are not deadlines guaranteed by Codex. Start from actual existing code. Narrow preview before broad scope.

Owner update,2026-12-17: Phase00 exploratory work is closed. Task01.1 (evidence, behavioral and verification disposition contracts) precedes the earlier01A–01D sequence. Its implementation and deterministic validation are recorded in [01.1](tasks/01.1-20261217T121837Z.md), pending owner acceptance. Accepted00D is checkpointed at332037f;01.1 remains uncommitted. No automatic01.2 transition or new model experiment is authorized.

| Phase | Work | Objective |
|---|---|---|
| 00 | [Baseline qualification](phases/00-baseline.md) | Preserve exact audited implementation; no production changes. |
| 01 | [Repair core contracts and unsafe gates](phases/01-foundation.md) | Start with verified current-state risks, not a new workspace module. |
| 02 | [Change intelligence and Graphify](phases/02-graphify.md) | Qualify Graphify before integration; avoid custom full graph system. |
| 03 | [Defect-oriented context](phases/03-context.md) | Build on existing bundler; not generic RAG. |
| 04 | [Native defect discovery](phases/04-discovery.md) | Optimize useful hypothesis recall within bounds. |
| 05 | [Evidence and counterevidence](phases/05-investigation.md) | Improve precision without dropping true leads. |
| 06 | [Executable evidence](phases/06-verification.md) | Reuse isolated runner; support narrow cases before general synthesis. |
| 07 | [Policy and reports](phases/07-policy.md) | Make findings trustworthy and decisions deterministic. |
| 08 | [Runtime hardening](phases/08-runtime.md) | Consolidate existing worker and checkpoints; do not build new scheduler blindly. |
| 09 | [Developer integration](phases/09-integration.md) | Make core workflow installable and usable. |
| 10 | [Evaluation and release](phases/10-release.md) | Ship a measured technical preview if gates permit. |
