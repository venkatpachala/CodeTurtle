# Developer preview guide

CodeTurtle reviews pinned Python source and exposes evidence, hypotheses, verification outcomes and unresolved scope. The supported preview journey produces reports. It has no publishing, approval, merge or target execution step.

## Installation and configuration

Use Python 3.11 or later and Git. Install from GitHub with `uv tool install git+https://github.com/venkatpachala/CodeTurtle.git` or `pipx install git+https://github.com/venkatpachala/CodeTurtle.git`. The restricted Graphify extractor is qualified on Linux with Python 3.12 and Bubblewrap 0.11.1. For source development use `uv sync --frozen`.

Run `codeturtle doctor`. It checks configuration and dependency availability offline, redacts credential values, and reports the current retrieval profile and limits. It does not contact a model or verify account credit.

Provider selection uses `LLM_BACKEND=ollama` with `OLLAMA_MODEL` and `OLLAMA_BASE_URL`, or `LLM_BACKEND=openai` with `OPENAI_MODEL=gpt-6.2-sol` and a privately supplied `OPENAI_API_KEY`. Private user configuration is maintained by `codeturtle init`. Environment variables take precedence. Preview CLI commands ignore automatic repository `.env` and repository review configuration so source content cannot silently choose credentials or providers. Keep MCP servers in a trusted working directory with an explicitly selected workspace.

## Local review and reporting

```sh
codeturtle demo --output demo-review.md
codeturtle review --repo /path/to/repo --base BASE --head HEAD --format json --output review.json
codeturtle report --input review.json --output review.md
codeturtle explain review.json FINDING_ID
```

The review reads immutable Git objects. For uncommitted changes use `--working-tree` for files tracked at HEAD or `--staged` for the index. Static mode performs no inference. Use `--provider ollama --model NAME --local-only` to select a configured loopback Ollama server. Set `OLLAMA_NO_CLOUD=1` when starting the server. For OpenAI, set `OPENAI_API_KEY` privately and pass `--provider openai --model gpt-6.2-sol --max-cost USD` only after authorizing source transmission and spending. OpenAI remains subject to financial admission, usage reconciliation and fail-closed error handling.

Exits follow canonical policy. 0 means no blockers in inspected scope, 1 recommends blocking, 2 requires review, and 3 is inconclusive. Successful artifact creation does not imply analytical completion. Reproduction information describes eligible verification and does not execute a check.

The default `graph_assisted` profile combines pinned Graphify and lexical retrieval. `--profile lexical` selects the experimental lexical control. Missing graph data appears explicitly and lexical retrieval remains available. Legacy `auto` configuration retains its previous enable-switch behavior. No graph/vector database is required. Graphify indexing imports no target code and uses its qualified local extraction process. The configured cache is authenticated against the snapshot. Cold indexing and incomplete artifacts can leave context unresolved.

The canonical development limits start at 16 local queries and can expand to 64 on novel evidence. Prompt and source caps remain independently enforced. Model requests retain a maximum of 12 and a 300-second review budget by default. `--max-requests 4 --timeout 60` lowers provider and wall admission for `review`. No command increases spending authority automatically.

## Pinned PR review

```sh
codeturtle preview pr owner/repo#123 --base FULL_BASE_SHA --head FULL_HEAD_SHA --output review.json
```

The CLI rejects changed revision pins. Configure GitHub authentication privately or use the explicit public-read mode where supported. It reads the selected Git snapshots and does not install PR packages or execute PR code. Private-repository source requires the owner's access and source-handling approval.

The [example workflow](../examples/github-action.yml) installs a separately audited reviewer commit from the `CODETURTLE_REV` repository variable. It has read-only permissions, allows same-repository PRs, and publishes report artifacts without review comments or native inference. Set the variable to a reviewed full commit SHA before enabling that workflow. The production validation workflow separately runs software tests on pushes to main.

## MCP and coding-agent skill

```sh
codeturtle preview mcp --workspace /owner/selected/workspace
```

The stdio server provides `review_local`, `report`, `status` and `explain`. It confines repository and output paths to the selected workspace, rejects pre-existing review outputs, and admits one preview at a time. It offers static review only. It does not expose arbitrary shell execution or model spending. The [packaged skill](../skills/codeturtle-preview/SKILL.md) uses the same application APIs.

The canonical engine can process two independent review groups concurrently. This differs from MCP request admission, which remains single-user. Artifact loading uses no-follow descriptors on POSIX and validates reparse attributes on the opened Windows handle. Windows preview/MCP support remains limited.

## Reproducible static evaluation

Create a reviewer manifest using only case IDs, local repository paths, full BASE/HEAD hashes, and optional scoped requirements/profile. Store annotations and future fixes separately.

```json
{"cases":[{"id":"case01","repo":"/owner/local/mirror","base":"FULL_BASE_SHA","head":"FULL_HEAD_SHA","profile":"graph_assisted"}]}
```

```sh
codeturtle preview plan-evaluation cases.json --output evaluation-plan.json
codeturtle preview evaluate-static evaluation-plan.json --output-dir evaluation-results
codeturtle preview score evaluation-results/index.json adjudication.json --output scores.json
```

Planning freezes inputs and rejects annotation fields. Static execution never invokes models or target code. Scoring consumes independent adjudication and retains unknown/partial cases. The reusable comparator prepares canonical prompt ablations and provider requests offline. It provides no native execution entry point.

See [evaluation methodology](EVALUATION.md) for the latest development results and limits. Broader precision, recall, production reliability and external-user usefulness remain unqualified.
