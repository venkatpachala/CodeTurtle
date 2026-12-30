# RI-10 decision • scoped investigation memory

The accepted implementation at 51c022c authenticated discovery operations, then serialized each proof from scratch. The native A trace lost the assignment despite three discovery deliveries. The last constructor lookup was clipped. In B the superclass answer was captured but denied before transmission. Both histories spent five calls. The immutable ten receipts and their integrity inventory are the control.

```mermaid
flowchart LR
  Git --> Index --> Questions --> Observations --> Discovery
  Discovery --> Claim --> OperationPair --> FullHistory --> Admission
  Observations --> Supplementary --> FullHistory
  Admission -->|aggregate exceeded| Stop
```

```mermaid
flowchart LR
  Git --> Index --> Questions --> Observations
  Observations --> Discovery --> Claim
  Discovery -->|source IDs| Workspace
  Workspace -->|reauthenticate| Pair
  Claim --> Pair --> Planner
  Budget --> Planner
  Tool --> Planner --> Reservation --> Transport
  Transport -->|confirmed| Workspace
  Transport --> Reconciliation --> Candidate --> Verification --> Policy --> Report
```

Keep the existing evidence view, obligations, tool ledger and independent verifier. Add a bundle-local reference index with no global writes. Use a deterministic backward slice for same-class reads, keep guards as whole statements and pair sides atomically. A partial lead cannot satisfy a complete operation. Charge actual serialization at the existing shared reservation. Prefer a soft reserve that yields to mandatory source and the latest response. Avoid a global knapsack since dependencies are small, recency alone forgets definitions and exact coverage is unavailable before discovery. Avoid another model call for summarization or an unauthenticated global vector cache.

## Supporting research

[Anthropic](https://www.anthropic.com/engineering/effective-context-engineering-for-ai-agents) motivates compact working sets and durable references. [MemGPT](https://arxiv.org/abs/2310.08560) separates active memory from backing storage. Here the immutable snapshot supplies the backing bytes. [RepoCoder](https://arxiv.org/abs/2303.12570) motivates iterative retrieval, while [CodeQL local and global flow](https://codeql.github.com/docs/codeql-language-guides/analyzing-data-flow-in-python/) informs the separation of a syntactic use from resolved interprocedural dispatch. [SWE-bench](https://arxiv.org/abs/2310.06770) motivates downstream evaluation on real changes, though patch execution and reviewer precision have distinct endpoints. [Greptile](https://www.greptile.com/docs) describes graph context and [CodeRabbit](https://docs.coderabbit.ai/overview/architecture) describes review and verification stages. Private ranking, failure rates and implementations are unknown.

[Graphify](https://github.com/Graphify-Labs/graphify) is pinned by graphifyy 0.9.50 in uv.lock. Installed graphify/extract.py extract_python calls the generic tree-sitter extractor then rationale extraction. Distribution metadata declares Apache-2.0 and includes NOTICE and a separate MIT license. The [research comparison](ri10-research.md) records the release source pin. Keep extraction isolated and edges as navigation only. No third-party implementation copied.
