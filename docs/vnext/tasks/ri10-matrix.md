# RI-10 regression and capability matrix

The numbers follow the assignment. Pass means the stated bounded behavior was observed. Partial identifies a narrower result, including negative cases where abstention is correct. The six test modules in `tests/test_ri10_*.py` cover context (C), lifecycle (L), navigation (N), differential comparison (D), pipeline (P) and reports (R). Wire refers to evaluator inspection of actual disconnected requests. Rows describe capabilities, not a count of distinct tests or native successes.

| # | Result | Scenario and observable check |
|---|---|---|
|01|Pass|C guarded assignment reuses delivered discovery source in proof|
|02|Pass|C both dispatch operations remain alongside producers|
|03|Pass|C receipt hashes match both sides of the pair|
|04|Pass|P producer survives two dependent source calls in one bundle|
|05|Pass|L one-sided discovery yields no pair, C no unsupported candidate|
|06|Pass|L swapped consumer sides cannot alias|
|07|Pass|L mutated registry, modified bytes and same path in another repository rejected|
|08|Pass|C opposing source outranks supporting history|
|09|Partial|L repeated delivery stores one identity, wire still repeats producer bytes|
|10|Pass|L concurrent claims retain separate interpretations|
|11|Partial|C smaller latest answer fits 10,677. Wire A mandatory floor exceeds this tail|
|12|Pass|C latest answer fits 14,951 and wire B sends the superclass page|
|13|Pass|C exact compact Unicode boundary accepted|
|14|Pass|C one character short reports excess of one|
|15|Pass|C last aggregate reservation leaves zero, one winner under contention|
|16|Pass|C mandatory overflow reported, L indivisible pair omitted as a unit|
|17|Partial|C verification call held, soft character headroom cannot guarantee a complete future packet|
|18|Pass|L last eligible call reclaims soft capacity, final reservation rechecks state|
|19|Pass|C compact serialization and shared references, wire matched prefix shorter|
|20|Pass|C opposing bytes survive compaction, L required criteria survive background removal|
|21|Pass|P next proof consumes requested source, wire confirms answer envelopes|
|22|Partial|N declaration recovered from clipped operation, full body still requires pages|
|23|Pass|N continuation preserves operation anchor|
|24|Pass|C latest answer displaces history, L foreign pending ID cannot borrow headroom|
|25|Pass|L duplicate stops before second lookup, opposite side is distinct|
|26|Pass|L unavailable line gains no source identity|
|27|Pass|L cancellation preserves pending capture without claiming transmission|
|28|Pass|L repeated query without progress ends loop|
|29|Pass|L parallel claim isolation, C shared reservation contention, no transfer of delivery on reuse|
|30|Pass|L denied packed transport stays unsent, confirmed history idempotent|
|31|Pass|N unchanged registration reads constructor field on both revisions|
|32|Pass|N changed predicate controls an unchanged write|
|33|Pass|N registry.add receives receiver and value, dispatch remains unknown|
|34|Partial|N follows imported validation via explicit forwarding, arbitrary stored registry callbacks unresolved|
|35|Partial|N transparent single-parent inherited lead, wire B BASE delivered, general MRO unresolved|
|36|Partial|N cross-file validation consumes forwarded attribute, no general alias inference|
|37|Pass|N conditional fallback retained as source context|
|38|Partial|N explicit guard changes initialization path, no general inference about a runtime type object|
|39|Pass|N competing origins stay candidates, neighboring writes do not establish flow|
|40|Pass|N dynamic lookup and patched alias abstain|
|41|Pass|D same false outcome for authenticated explicit input, no broader equivalence|
|42|Partial|D requires all formal inputs, unsupported defaults abstain. No general omitted-versus-None evaluator|
|43|Pass|D identity vs equality separates False and zero, C type-sensitive sampling|
|44|Pass|P matched changed contract yields no finding or advisory|
|45|Pass|D equal authenticated returns refute introduction for that invocation only|
|46|Pass|P typed constructor-to-consumer regression independently accepted|
|47|Pass|C absent contract yields no candidate, P promotion requires supported authority|
|48|Pass|D same-input counterexample closes scoped introduction only when supporting obligations are met|
|49|Pass|D model assertion of equal results conflicts with real transition, unresolved|
|50|Pass|P actionable static finding and R scoped publication snapshots|

Additional adversarial cases include terminal guards, indirect definitions, tuple overwrites, mapping-rest rebinding, import-time mutation, mismatched feedback identity, deadline expiry, single-side attribution, unrelated partial spans, diagnostic Markdown and false resource-denial prose. See the [qualification record](20261230-ri10.md) for measurement boundaries.
