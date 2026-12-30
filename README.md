# CodeTurtle

CodeTurtle is an experimental developer preview for evidence-driven Python code review. It reviews immutable BASE and HEAD revisions, gathers repository context, investigates suspected introduced defects, and produces a report with explicit evidence and unresolved obligations.

The main workflow is report-only. Static review makes no model requests and does not execute target code. Model-assisted review requires an explicit opt-in and configured provider admission. Publication and behavioral execution remain separate, guarded operations.

Model-assisted investigations can carry authenticated constructor evidence into a later consumer review and prioritize pending source answers within the remaining prompt budget. Partial source is a navigation aid. [Offline results and limits](docs/vnext/tasks/20261230-ri10.md)

## Install

Use Python 3.11 or later and Git. The qualified Graphify extraction profile uses Python 3.12 on Linux with the qualified Bubblewrap 0.11.1 controls.

```sh
git clone https://github.com/venkatpachala/CodeTurtle.git
cd CodeTurtle
python -m pip install .
codeturtle --help
codeturtle preview doctor
```

For locked development, install `uv` and run `uv sync --frozen`. Graphify 0.9.50 is pinned. No graph database, embedding service, GPU or vector database is required for the default architecture. Graph extraction can degrade explicitly when its restricted execution profile is unavailable.

## Review a local repository

Commit the revisions to review, then select the BASE and HEAD you intend to compare.

```sh
codeturtle preview local --repo /path/to/repository --base BASE_SHA --head HEAD_SHA --output review.json
codeturtle report review.json --output review.md
codeturtle explain review.json FINDING_OR_ADVISORY_ID
```

Dirty and untracked source files are outside the review snapshot. Keep output artifacts outside reviewed source. The default review is static. A static result can be incomplete and return `NEEDS_REVIEW`.

For a GitHub PR, supply its current full revision hashes. CodeTurtle verifies those pins during ingestion.

```sh
codeturtle preview pr owner/repository#123 --base FULL_BASE_SHA --head FULL_HEAD_SHA --output review.json
```

These commands do not post GitHub reviews, approve or merge PRs. The [developer guide](docs/DEVELOPER_PREVIEW.md) covers authentication and report-only CI.

## Repository intelligence and model-assisted review

The canonical retrieval profile combines authenticated Graphify artifacts with lexical search. AST analysis distinguishes overload declarations from runtime implementations, groups related changed operations, and conservatively navigates imports, callers, callees, constructor/member bindings and callback references. BASE and HEAD observations retain their revision, path, source spans and hashes.

The R13A engineering branch adds authenticated proof-source references and prioritizes requested tool feedback while preserving the full audit ledger. The default 22,000-character request ceiling remains unchanged. OpenAI proof overflow and dependency-free directional assessment are opt-in and retain shared budgets and independent verification. These offline improvements do not establish native analytical accuracy. See the [R13A engineering record](docs/vnext/tasks/20261228-r13a-context-evidence-delivery.md).

Use `--profile lexical` for an explicit lexical-only experimental control. Graph-assisted retrieval reports unavailable or incomplete artifacts and preserves lexical lookup. Graph relationships supply contextual leads. They cannot establish runtime dispatch, behavioral correctness or the absence of callers.

An opted-in semantic review can request bounded, read-only repository tools, including `search_code`, `find_file`, `read_source`, `read_diff`, `graph_neighbors`, `resolve_symbol` and targeted navigation helpers. Missing evidence can trigger a follow-up within shared review budgets. Packing prioritizes authenticated operations and records omissions. Up to two independent review groups can run concurrently while sharing cancellation and financial/provider reservations.

The development retrieval profile starts with 16 local queries and can expand to 64 after novel evidence. Span, source-character, prompt, provider-call and wall-time limits remain separate. Local retrieval capacity does not authorize paid requests. Unsupported receiver bindings, dynamic dispatch and subprocess boundaries remain explicit.

The review shares a monotonic wall deadline and an active retrieval allowance across workers. Provider waiting counts toward the overall deadline. Local graph, retrieval and tool work consume shared active time. Tool records distinguish source captured, authenticated, delivered and omitted.

### Providers

CodeTurtle supports Ollama and OpenAI. Configure provider values in the owner-controlled environment or private CodeTurtle user configuration. `codeturtle init` masks credential input and writes private configuration. Never place credentials in source or commit them.

```sh
# Use an already available local Ollama model.
export LLM_BACKEND=ollama
export OLLAMA_MODEL=YOUR_INSTALLED_MODEL
export OLLAMA_BASE_URL=http://localhost:11434

# Alternatively select the supported OpenAI configuration.
export LLM_BACKEND=openai
export OPENAI_MODEL=gpt-6.2-sol
# Supply OPENAI_API_KEY through your private credential mechanism.
```

`--model` opts a preview into semantic inference. OpenAI requests still require valid credentials, available credit and explicit financial admission. Cost estimates are admission estimates and do not guarantee an exact bill. Provider failures and budget exhaustion remain incomplete review outcomes. `doctor` checks local configuration without contacting either provider.

## Investigation, verification and decisions

Discovery produces hypotheses. Investigation gathers supporting and opposing source evidence and preserves unresolved dependencies and requirement authority. Independent verification and deterministic policy govern promoted findings. A citation or model agreement cannot establish a verified defect.

Claim-specific investigation tracks which dependencies are needed for a particular trigger and can schedule proof-ready work before further discovery. The bounded verifier independently replays selected method paths for supported fresh constructors, literal receiver state and an unchanged authenticated compatibility contract. Cross-file receiver relationships can guide retrieval while their runtime feasibility remains unresolved.

Local reports and explanations can include source-supported concerns and compatibility warnings with directional source anchors and explicit assumptions. These advisories are nonblocking and local to the report. Verified findings require independent evidence and applicable authority.

Canonical dispositions include `NO_BLOCKERS_FOUND`, `BLOCK`, `NEEDS_REVIEW` and `INCONCLUSIVE`. Their CLI exits are 0, 1, 2 and 3. High/critical blocking requires the established evidence policy. Incomplete work prevents an eligible clean conclusion. `NO_BLOCKERS_FOUND` describes the inspected scope and does not prove correctness.

Behavioral execution is disabled by default. The preview and MCP tools provide no target execution switch. Eligible behavioral checks use the separately authorized restricted verifier with pinned source, qualified expectations and explicit execution provenance. Legacy publishing commands have their own safeguards and are outside the report-only examples.

## MCP and coding agents

```sh
codeturtle preview mcp --workspace /path/to/owner-selected/workspace
```

The stdio server exposes `review_local`, `report`, `status` and `explain`. Reviews are static and confined to the selected workspace. The packaged [CodeTurtle preview skill](skills/codeturtle-preview/SKILL.md) describes the same report-only workflow. Preview artifact handling is qualified on Linux. Windows support remains limited.

## Evaluation and current limitations

The latest exposed development pilot reviewed four PRs. Discovery recovered two known annotated defect roots. One native proof response supported a regression. The pipeline produced **zero independently verified findings** and **zero false defect allegations on the two scoped controls**. All four reviews remained analytically partial. Broader analytical precision and recall remain unqualified.

Offline fixtures test extraction, relationship validity, authenticated capture, serialized context retention, recovery, verification policy and financial accounting separately. Scripted model responses demonstrate protocol mechanics. They do not measure native reasoning or analytical precision and recall. Frozen evaluator labels and future fixes stay outside reviewer inputs.

Known limits include bounded indexing coverage, unresolved dynamic and decorated dispatch, incomplete external contracts, development-only model qualification and platform-dependent isolation. The R8–R12 checkpoint establishes deterministic mechanics and one scripted method verification positive. Historical cases still contain unresolved evidence, and advisory quality needs native evaluation. See [evaluation methodology](docs/EVALUATION.md), [architecture](docs/vnext/HLD.md), [security](docs/vnext/SECURITY.md), [current state](docs/vnext/STATE.md), [R10.5–R12 qualification](docs/vnext/tasks/20261227-r105-r12-qualification.md) and the [native development evaluation](docs/vnext/tasks/20261226-post-overhaul-native-results.md).

## Development

```sh
uv sync --frozen
uv run python -m pytest -q -ra
uv build --wheel
```

The main CI workflow validates contracts across supported Python versions and runs the complete Linux suite with actual restricted Graphify extraction. Docker-dependent and preserved historical-mount diagnostics have explicit qualification gates. No paid inference is part of CI.

[Contributing](CONTRIBUTING.md) · [License](LICENSE) · [Developer guide](docs/DEVELOPER_PREVIEW.md)
