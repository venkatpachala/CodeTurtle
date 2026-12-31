# CodeTurtle

**Repository-aware AI code review, powered by source intelligence and evidence-driven investigation.**

[![CI](https://github.com/venkatpachala/CodeTurtle/actions/workflows/production-validation.yml/badge.svg)](https://github.com/venkatpachala/CodeTurtle/actions)
![Version](https://img.shields.io/badge/version-0.6.0a1-blue)
![Python](https://img.shields.io/badge/python-3.11%2B-blue)
![License](https://img.shields.io/badge/license-MIT-green)
![Status](https://img.shields.io/badge/status-developer%20preview-orange)

CodeTurtle is an open-source code review engine that investigates
changes across a repository, traces their potential behavioral impact,
and produces source-grounded review findings.

It combines deterministic static analysis, repository intelligence,
graph-assisted retrieval, model-driven investigation, and independent
verification in a single review pipeline.

Use it directly from your terminal to review pull requests, Git revisions,
staged changes, or your local working tree.

Run it without an LLM, connect a local model through Ollama, or bring
your own OpenAI API key.

> **Developer preview — v0.6.0a1**
>
> CodeTurtle is currently an experimental, report-only review tool.
> Its engineering infrastructure and bounded verification capabilities
> are tested. Broad real-world analytical accuracy remains under
> evaluation. Human review is still required.


## Table of contents

- [Why CodeTurtle?](#why-codeturtle)
- [Features](#features)
- [Installation](#installation)
- [Quick start](#quick-start)
- [Review a GitHub pull request](#review-a-github-pull-request)
- [Model providers](#model-providers)
- [Example review](#example-review)
- [Architecture](#architecture)
- [Repository intelligence](#repository-intelligence)
- [Evidence-driven investigation](#evidence-driven-investigation)
- [Independent verification](#independent-verification)
- [Configuration](#configuration)
- [CLI reference](#cli-reference)
- [Testing and validation](#testing-and-validation)
- [Current limitations](#current-limitations)
- [Roadmap](#roadmap)
- [Contributing](#contributing)


## Why CodeTurtle?

A code change can affect behavior far beyond the lines visible in a
Git diff.

A modified default value can change an unchanged consumer. A constructor
change can alter a downstream validation path. An updated method
signature can affect callers elsewhere in the repository.

A useful reviewer needs to investigate these relationships and
understand the evidence behind its conclusions.

CodeTurtle is built around five principles:

1. **Repository awareness** — understand surrounding definitions,
   callers, consumers, and dependencies.

2. **Evidence grounding** — associate analytical claims with source
   from exact Git revisions.

3. **Iterative investigation** — retrieve additional context when
   the initial evidence is insufficient.

4. **Independent verification** — check supported behavioral claims
   through a separate verification stage.

5. **Explicit uncertainty** — keep incomplete investigations visible
   instead of presenting uncertain conclusions as established facts.

The long-term goal is to build a code review engine that combines
the flexibility of language models with the reliability of bounded,
deterministic program analysis.


## Features

### Git-aware code review

- Review changes between two Git revisions.
- Review GitHub pull requests using pinned BASE and HEAD commits.
- Review staged changes before committing.
- Review tracked local working-tree changes.
- Produce Markdown and structured JSON reports.
- Render previously saved review artifacts.
- Preserve source locations and revision identities.

### Repository intelligence

- Snapshot-scoped Python repository indexing.
- AST-based definition and symbol analysis.
- Caller and callee discovery.
- Import and cross-file reference resolution.
- Constructor and receiver provenance.
- Bounded forward and reverse value tracing.
- Callback registration and dispatch navigation.
- Changed producer and unchanged consumer discovery.
- Graph-assisted retrieval with lexical fallback.
- Authentication of retrieved source against Git snapshots.

### AI-assisted investigation

- Structured change assessment.
- Typed defect hypotheses.
- Hypothesis-directed source retrieval.
- Multi-step investigation with dependent source reads.
- BASE and HEAD behavioral comparison.
- Authenticated investigation memory.
- Evidence-aware context selection.
- Bounded automatic evidence recovery.
- Explicit unresolved evidence obligations.

### Independent verification

Within supported Python analysis domains, CodeTurtle can independently
check claims involving:

- Constructor defaults and argument binding.
- Conditional assignments and guarded return paths.
- Changes affecting unchanged consumers.
- Bounded cross-file value propagation.
- Selected same-class and cross-object registration paths.
- Literal-key storage and downstream consumption.
- Explicit compatibility contracts.
- Same-input BASE and HEAD comparisons.

Unsupported or incomplete paths remain unresolved.

### Runtime and operational controls

- Explicit provider selection.
- Static analysis without model inference.
- Local inference through Ollama.
- Bring-your-own-key OpenAI inference.
- Request and time limits.
- Estimated hosted inference spending limits.
- Duplicate request prevention and usage reconciliation.
- Structured operational failure reporting.
- Graph preparation deadlines and authenticated cache reuse.

### Developer-facing reports

- File and line references.
- Concrete behavioral triggers.
- Expected and observed consequences.
- BASE and HEAD evidence.
- Reported call paths.
- Verification methods.
- Compatibility advisories.
- Suggested remediation where supported.
- Review duration and available cost information.
- Explicit analysis completeness and unresolved work.


## Installation

### Requirements

- Python 3.11 or later.
- Git.
- `uv` or `pipx` recommended.
- An optional model provider for AI-assisted review.

An API key is not required for static analysis or the offline demo.

### Install with uv

```bash
uv tool install git+https://github.com/venkatpachala/CodeTurtle.git
```

### Install with pipx

```bash
pipx install git+https://github.com/venkatpachala/CodeTurtle.git
```

### Verify your installation

```bash
codeturtle --version
codeturtle doctor
```

### Install the qualified preview commit

For reproducible installations, install the exact published preview
commit:

```bash
uv tool install "git+https://github.com/venkatpachala/CodeTurtle.git@0a18170f3821a14faff5be11441499bf24d0421f"
```

The developer preview is distributed through GitHub.

See the [installation guide](docs/installation.md) for additional
setup information.


## Quick start

### 1. Run the offline demo

Try CodeTurtle without an API key or local model:

```bash
codeturtle demo --output demo-review.md
```

Run the matched intentional-change control:

```bash
codeturtle demo --control
```

The demo uses a controlled fixture and does not measure autonomous
model accuracy.

### 2. Review your repository

From inside a Git repository:

```bash
codeturtle review \
  --repo . \
  --base main \
  --head HEAD \
  --output review.md
```

Static analysis is the default review mode.

### 3. Review your uncommitted changes

```bash
codeturtle review \
  --working-tree \
  --output review.md
```

Working-tree review covers supported tracked-file changes.
Untracked files are outside the current working-tree review scope.

### 4. Review staged changes

```bash
git add .
```

```bash
codeturtle review \
  --staged \
  --output review.md
```

### 5. Generate structured JSON

```bash
codeturtle review \
  --repo . \
  --base main \
  --head HEAD \
  --format json \
  --output review.json
```

### 6. Render a saved review

```bash
codeturtle report \
  --input review.json \
  --output review.md
```

Reports can be inspected, archived, or consumed by downstream
developer tooling.


## Review a GitHub pull request

CodeTurtle supports report-only GitHub pull request review.

The review is bound to exact BASE and HEAD commit identifiers so that
its source evidence remains associated with the intended revisions.

### Using the GitHub CLI

Authenticate with GitHub if required:

```bash
gh auth login
```

Select the repository and pull request:

```bash
REPO="owner/repository"
PR=123
```

Resolve the exact PR revisions:

```bash
BASE=$(gh pr view "$PR" \
  --repo "$REPO" \
  --json baseRefOid \
  --jq '.baseRefOid')

HEAD=$(gh pr view "$PR" \
  --repo "$REPO" \
  --json headRefOid \
  --jq '.headRefOid')
```

Run CodeTurtle:

```bash
codeturtle preview pr "$REPO#$PR" \
  --base "$BASE" \
  --head "$HEAD" \
  --github-auth gh \
  --output review.json
```

Render the report:

```bash
codeturtle report \
  --input review.json \
  --output review.md
```

The PR preview command uses static analysis by default.

The supported developer-preview workflow does not automatically merge
pull requests, approve changes, or publish review comments to GitHub.


### AI-assisted review of a local PR checkout

For explicit provider and model selection, review the PR revisions
from a local repository containing both commits:

```bash
codeturtle review \
  --repo . \
  --base "$BASE" \
  --head "$HEAD" \
  --provider ollama \
  --model qwen2.5-coder:7b \
  --local-only \
  --output review.md
```

Alternatively, use a supported hosted provider with explicit spending
limits.

See [reviewing repositories](docs/reviewing-repositories.md) for
additional review workflows.


## Model providers

CodeTurtle supports three review modes.

| Mode | Provider | API key | Model inference |
|---|---|---:|---|
| Static analysis | `static` | No | None |
| Local AI review | `ollama` | No | Local Ollama server |
| Hosted AI review | `openai` | Yes | OpenAI API |

Each mode shares the repository analysis and reporting infrastructure.

AI-assisted review quality depends on model capability, context
availability, structured response reliability, and the supported
verification domain.


### Option 1 — Static analysis

Run CodeTurtle without a language model:

```bash
codeturtle review \
  --provider static \
  --base main \
  --head HEAD \
  --output review.md
```

This is useful for:

- Inspecting repository analysis.
- Checking supported source-level behavior.
- Testing installation and report generation.
- Reviewing changes without model inference costs.
- Using CodeTurtle in restricted development environments.


### Option 2 — Local models with Ollama

Install [Ollama](https://ollama.com/) and start a local server.

For local-only server operation, Ollama can be started with:

```bash
OLLAMA_NO_CLOUD=1 ollama serve
```

In another terminal, install a coding model:

```bash
ollama pull qwen2.5-coder:7b
```

Initialize CodeTurtle:

```bash
codeturtle init \
  --provider ollama \
  --model qwen2.5-coder:7b \
  --non-interactive
```

Check available models:

```bash
codeturtle models list
```

Run a review:

```bash
codeturtle review \
  --provider ollama \
  --model qwen2.5-coder:7b \
  --local-only \
  --base main \
  --head HEAD \
  --max-requests 4 \
  --timeout 120 \
  --output review.md
```

You can select another installed Ollama model using `--model`.

The model above is an example, rather than a qualified recommendation
for analytical accuracy. Smaller models may struggle with long source
contexts, multi-step reasoning, and structured responses.

**Preview qualification:** Ollama configuration and disconnected
integration paths have been tested. Live Ollama generation with the
published preview has not yet been independently qualified.


### Option 3 — Bring your own OpenAI API key

CodeTurtle supports explicitly configured OpenAI inference.

Supply your API key privately through your environment or the supported
configuration mechanism.

For Bash:

```bash
read -rsp "OpenAI API key: " OPENAI_API_KEY
export OPENAI_API_KEY
echo
```

Run a model-assisted review:

```bash
codeturtle review \
  --provider openai \
  --model gpt-6.2-sol \
  --base main \
  --head HEAD \
  --max-cost 0.25 \
  --max-requests 4 \
  --timeout 120 \
  --output review.md
```

Use a model supported by the installed CodeTurtle version and your
OpenAI account.

Important considerations:

- Hosted review transmits selected repository source to the provider.
- API usage may incur charges.
- The model must be available to your account.
- Spending limits use estimated admission and usage reconciliation.
- Estimated limits cannot guarantee the provider's final invoice.
- Never commit API keys to your repository.

See the [provider documentation](docs/providers.md) for configuration
and supported model details.


## Example review

The following controlled example demonstrates CodeTurtle's bounded
source verification.

A changed constructor assignment affects an unchanged downstream
consumer.

```text
Decision: NEEDS_REVIEW
Compatibility recommendation: COMMENT
Analysis: partial

F-001 — Envelope.__init__: return contract violated
Severity: medium
Location: app.py:4

Trigger:
Construct Envelope(); call envelope.render()

BASE return: 'plain'
HEAD return: 'encoded'

Reported call path:
Envelope.__init__
    -> Envelope.render
    -> Registry.add
    -> Registry.consume

Verification method:
source_rule (bounded_source_rule)

Disposition: STATIC_CONFIRMED
Attribution: INTRODUCED
Blocking: False
```

The verifier reconstructs the supported behavioral consequence using
authenticated source and an unchanged compatibility contract.

The matched intentional-change control produces no finding for the
same scoped behavior.

This example establishes the implemented verification capability on a
controlled fixture. It is not a claim of general bug detection accuracy.

Full examples:

- [Regression review report](docs/examples/demo-review.md)
- [Matched intentional-change control](docs/examples/demo-control.md)
- [Structured JSON example](docs/examples/review-excerpt.json)


## Architecture

CodeTurtle separates repository retrieval, model reasoning, behavioral
verification, and report decisions.

```mermaid
flowchart TD
    A[Git repository or pull request] --> B[BASE and HEAD snapshots]
    B --> C[Diff and change analysis]
    B --> D[Repository intelligence]

    D --> E[Python AST and symbol index]
    D --> F[Lexical retrieval]
    D --> G[Graph-assisted navigation]

    C --> H[Evidence collection]
    E --> H
    F --> H
    G --> H

    H --> I[Context selection and budget manager]

    I --> J{Review mode}

    J -->|Static| K[Deterministic analysis]
    J -->|AI-assisted| L[Semantic investigation]

    L --> M[Typed hypotheses]
    M --> N[Directed source retrieval]
    N --> O[Proof assessment]

    O --> P{Evidence sufficient?}

    P -->|Recoverable gap| Q[Bounded evidence recovery]
    Q --> N

    P -->|Supported candidate| R[Independent verification]
    P -->|Unresolved| S[Uncertainty and obligations]

    K --> T[Review policy]
    R --> T
    S --> T

    T --> U[Markdown and JSON reports]
```

Every stage has a distinct responsibility.

| Layer | Responsibility |
|---|---|
| Git snapshots | Establish immutable revision identity |
| Change analysis | Identify modified source and review units |
| Repository intelligence | Locate definitions, dependencies, and consumers |
| Retrieval | Capture relevant source and navigation evidence |
| Context engine | Select evidence within available request capacity |
| Semantic investigation | Develop and assess typed hypotheses |
| Evidence recovery | Recover missing source through bounded additional work |
| Independent verifier | Recompute supported behavioral claims |
| Review policy | Determine report disposition and completeness |
| Publication | Render structured, developer-facing findings |


## Repository intelligence

CodeTurtle maintains its own bounded Python repository intelligence
rather than depending exclusively on an external graph provider.

The native repository index supports source-level relationships
including:

- Definitions and references.
- Imports and explicit cross-file relationships.
- Callers and callees.
- Method and constructor declarations.
- Explicit receiver construction.
- Selected callback registration patterns.
- Guarded assignments.
- Argument and value propagation.
- Producer-to-consumer relationships.

### Graph-assisted retrieval

Graphify complements native intelligence with additional repository
navigation leads.

```mermaid
flowchart LR
    A[Git snapshot] --> B[Native Python index]
    A --> C[Lexical index]
    A --> D[Graphify]

    B --> E[Claim-directed retrieval]
    C --> E
    D --> E

    E --> F[Exact source authentication]
    F --> G[Evidence selection]
    G --> H[Investigation]
```

Available retrieval profiles:

| Profile | Description |
|---|---|
| `lexical` | Native source intelligence and lexical retrieval |
| `graph_assisted` | Native intelligence, lexical retrieval, and Graphify navigation |

Example:

```bash
codeturtle review \
  --base main \
  --head HEAD \
  --profile lexical
```

Graph relationships are treated as navigation leads.

A relationship must resolve to authenticated source before it can
contribute to an evidence-backed investigation.

Missing graph relationships do not establish the absence of callers
or dependencies.

When graph context is unavailable, degraded analysis is reported
explicitly. Lexical fallback remains available where supported.

### External graph experiments

Codebase Memory MCP was also evaluated as an optional repository
relationship provider.

It recovered additional relationships in controlled fixtures, but those
relationships did not produce additional annotated witness coverage
in the measured historical review requests.

The supported developer-preview profile therefore retains native
Python intelligence, lexical retrieval, and Graphify.

Additional graph-provider integration remains experimental.


## Evidence-driven investigation

A model's initial response does not necessarily contain every piece
of evidence required to establish a behavioral regression.

CodeTurtle investigates claims through a bounded process:

1. Assess changed code and surrounding context.
2. Form a structured hypothesis.
3. Identify required source and behavioral obligations.
4. Retrieve relevant operations on BASE and HEAD.
5. Compare the proposed trigger and consequence.
6. Retrieve missing consumers or dependencies where supported.
7. Construct a typed candidate when the evidence permits.
8. Submit the candidate for independent verification.

### Investigation memory

CodeTurtle retains authenticated source references during an
investigation.

This allows relevant producer assignments, consumer bodies, and
contract evidence to be reconsidered in later proof requests.

The context engine attempts to preserve:

- Relevant BASE and HEAD source pairs.
- Changed producer assignments.
- Downstream consumers.
- Controlling conditions.
- Required compatibility evidence.
- Counterevidence.
- Directed source retrieval results.

Source capture and source delivery are treated as separate events.

Evidence that was retrieved locally but omitted from a model request
is not represented as evidence delivered to that request.

### Bounded automatic evidence recovery

If a model finishes a proof response while recoverable evidence
obligations remain open, CodeTurtle can perform one targeted
reassessment.

A recovery attempt requires:

- A supported unresolved obligation.
- Relevant authenticated source.
- Available retrieval and request capacity.
- A request containing the required recovered evidence.
- Remaining time and applicable financial authority.

Recovery stops when the evidence is unavailable, the scope is
unsupported, or the available limits prevent admission.

The system preserves unresolved investigations rather than
automatically promoting them into findings.


## Independent verification

A central research direction of CodeTurtle is reducing dependence
on unverified model conclusions.

The verification layer independently evaluates supported claims
against authenticated repository source.

For example:

```python
# BASE
class Producer:
    def __init__(self):
        self.mode = "plain"
```

```python
# HEAD
class Producer:
    def __init__(self):
        self.mode = "encoded"
```

A constructor change alone may be insufficient to establish a defect.

The reviewer must also establish the applicable consumer, the trigger,
the expected behavior, and the authority supporting that expectation.

Within its supported analysis domain, the verifier can reconstruct
the value's propagation and compare the BASE and HEAD outcomes.

### Verification principles

- Authentic source is required for source-backed claims.
- A supported behavioral consequence must be established.
- Introduced behavior must be distinguished from pre-existing behavior.
- An intentional documented change must be considered.
- Ambiguous receivers and unsupported dynamic dispatch remain unresolved.
- A model's confidence score cannot independently establish correctness.
- Conditional advisories remain separate from verified findings.

CodeTurtle currently implements bounded verification rules.

It does not provide general program correctness proofs or complete
semantic analysis of arbitrary Python programs.


## Configuration

Initialize your configuration:

```bash
codeturtle init
```

Inspect the redacted configuration:

```bash
codeturtle config show
```

Validate local configuration:

```bash
codeturtle config validate
```

Check installation and runtime readiness:

```bash
codeturtle doctor
```

Supported configuration includes provider selection, model selection,
repository retrieval profiles, and review resource limits.

API credentials should be supplied through private configuration or
environment variables.

See [configuration](docs/configuration.md).


## CLI reference

### Core commands

| Command | Purpose |
|---|---|
| `codeturtle --version` | Show the installed version |
| `codeturtle doctor` | Check environment readiness |
| `codeturtle init` | Initialize configuration |
| `codeturtle config show` | Display redacted configuration |
| `codeturtle config validate` | Validate configuration |
| `codeturtle models list` | List available Ollama models |
| `codeturtle demo` | Run the offline demonstration |
| `codeturtle review` | Review repository changes |
| `codeturtle preview pr` | Review a pinned GitHub pull request |
| `codeturtle report` | Render an existing review artifact |
| `codeturtle explain` | Explain a stored finding |
| `codeturtle reproduce` | Describe stored reproduction inputs |

### Review options

| Option | Purpose |
|---|---|
| `--repo` | Select a local repository |
| `--base` | Select the BASE Git revision |
| `--head` | Select the HEAD Git revision |
| `--working-tree` | Review supported tracked working-tree changes |
| `--staged` | Review staged changes |
| `--provider` | Select static, Ollama, or OpenAI review |
| `--model` | Select a provider model |
| `--profile` | Select the retrieval profile |
| `--local-only` | Restrict review to supported local operation |
| `--max-cost` | Set estimated hosted spending authority |
| `--max-requests` | Limit model requests |
| `--timeout` | Set the review timeout |
| `--format` | Select Markdown or JSON |
| `--output` | Select the output file |

Use command-specific help for the complete interface:

```bash
codeturtle review --help
codeturtle preview pr --help
codeturtle report --help
```

### Inspect a finding

```bash
codeturtle explain review.json F-001
```

Inspect stored reproduction information:

```bash
codeturtle reproduce review.json F-001
```

The reproduction command describes recorded inputs and evidence.
The supported preview does not execute target repository code.


### MCP integration

CodeTurtle includes a static report-only MCP preview interface:

```bash
codeturtle preview mcp --workspace .
```

See the [CLI reference](docs/cli-reference.md) for current interface
details.


## Understanding review results

CodeTurtle distinguishes review recommendations from analytical
completeness.

A report may contain:

- Independently supported findings.
- Conditional compatibility advisories.
- Unresolved investigations.
- Missing evidence obligations.
- Degraded repository preparation.
- Incomplete inspection.
- Operational or provider failures.

A review that finds no blockers is not proof that the change is correct.

A partial review can contain a valid independently verified finding
while still leaving unrelated analysis unresolved.

### CLI exit codes

| Exit code | Meaning |
|---:|---|
| `0` | No blockers identified in the inspected scope |
| `1` | Blocking recommendation in the report |
| `2` | Human attention required or CLI usage error |
| `3` | Inconclusive or unavailable review |

Review commands can produce useful reports with nonzero exit codes.

Always inspect the structured result and its completeness status
before using it in a downstream workflow.

The developer preview should not be treated as an automatic merge gate.


## Testing and validation

### Published developer preview

The v0.6.0a1 preview was qualified at the following published commit:

[`0a18170`](https://github.com/venkatpachala/CodeTurtle/commit/0a18170f3821a14faff5be11441499bf24d0421f)

| Validation | Result |
|---|---:|
| Regression tests passed | 2,136 |
| Regression test failures | 0 |
| Documented skips | 21 |
| GitHub Actions jobs | 5/5 passed |
| Fresh uv installation checks | 9/9 passed |
| Fresh pipx installation checks | 9/9 passed |
| Linux contract checks | Passed |
| Windows contract checks | Passed |
| Python 3.11 and 3.12 contract checks | Passed |
| Markdown and JSON generation | Passed |
| Stored report rendering | Passed |

[View the completed GitHub Actions run](https://github.com/venkatpachala/CodeTurtle/actions/runs/52848047083)

The test suite covers the implementation and its supported behavior.

The number of passing tests does not represent the number of detected
bugs or the accuracy of the reviewer.


### Engine qualification

Development evaluations cover repository indexing, retrieval,
evidence delivery, financial admission, investigation continuity,
independent verification, reporting, and failure handling.

Selected demonstrated results include:

| Capability | Demonstrated result |
|---|---|
| Producer-consumer proof continuity | Joint evidence improved from 0/2 to 3/3 proof requests in a controlled replay |
| Directed source delivery | Improved from 2/2 to 4/4 captured answers in a controlled replay |
| Proof admission | Improved from 3/5 to 5/5 planned proof turns |
| Cross-object behavioral verification | Independently verified synthetic regression |
| Matched intentional-change control | No unsupported finding for the scoped behavior |
| Missing-evidence controls | Unsupported promotion withheld |
| Graph preparation failure | Explicit pre-generation failure reporting |
| Evidence recovery | One bounded reassessment after premature proof termination |

These measurements come from controlled engineering fixtures and
disconnected replay experiments.

They establish specific implementation capabilities, rather than
general autonomous code review effectiveness.


### Real-world analytical evaluation

Development diagnostics have used exposed historical changes from
repositories including:

- Click
- Falcon
- Metaflow
- Ragas
- Dask

Native model evaluations identified some relevant intermediate
behavioral mechanisms. However, complete investigation and independent
verification were not consistently established.

Current research focuses on closing the gap between:

```text
Relevant source retrieved
        ↓
Correct behavioral hypothesis
        ↓
Complete evidence
        ↓
Independent verification
        ↓
Actionable developer finding
```

Broad precision, recall, false-positive rates, and comparative
performance against other code reviewers remain unqualified.


## Cost and resource management

Model-assisted review can require several requests across discovery,
investigation, reassessment, and verification.

CodeTurtle implements resource controls for:

- Per-request prompt capacity.
- Aggregate prompt capacity.
- Model request limits.
- Review deadlines.
- Repository retrieval allowances.
- Estimated hosted inference reservations.
- Usage-based reconciliation.

Example:

```bash
codeturtle review \
  --provider openai \
  --model gpt-6.2-sol \
  --base main \
  --head HEAD \
  --max-cost 0.25 \
  --max-requests 4 \
  --timeout 120
```

The reviewer may stop before completing its analysis when the configured
limits are reached.

Hosted inference estimates depend on model pricing and available usage
information. They should not be interpreted as guaranteed billing caps.

Static analysis and the offline demo require no hosted inference.


## Privacy and repository safety

CodeTurtle's supported preview uses repository source as analysis data.

The report-only workflow does not automatically execute target code,
modify reviewed source, merge pull requests, or publish GitHub comments.

### Static mode

Static mode does not require a model API key or model generation.

### Local mode

Ollama can be used through a local server.

Use `--local-only` and configure Ollama itself for local-only operation
when source must remain within your local environment.

### Hosted mode

Hosted inference sends selected source and review context to the
configured provider.

Review your organization's source-sharing policy before enabling it.

### Credentials

- Keep provider credentials outside version control.
- Use private configuration or environment variables.
- Avoid sharing raw review artifacts containing proprietary source.
- Inspect reports before publishing or distributing them.

See [privacy and data handling](docs/privacy.md).


## Current limitations

CodeTurtle is an early developer preview.

The following limitations are intentionally documented.

| Area | Current status |
|---|---|
| Repository intelligence | Primarily Python-focused |
| Static behavioral analysis | Bounded supported operations |
| Dynamic receiver resolution | Partial |
| General cross-file data flow | Partial |
| Callback execution analysis | Partial |
| Subprocess and cross-process behavior | Limited |
| Framework-specific runtime behavior | Limited |
| Compatibility authority discovery | Partial |
| Arbitrary program execution and verification | Outside the supported preview |
| Graph preparation on larger repositories | Cold preparation may time out |
| Independent verification | Restricted supported domains |
| Native analytical accuracy | Not broadly qualified |
| Live Ollama generation | Published-preview qualification pending |
| Hosted provider integration | Productization tested with disconnected transports |
| Custom OpenAI-compatible endpoints | Not qualified |
| macOS compatibility | Not independently qualified |
| Automatic GitHub merge blocking | Outside the supported preview |

Historical investigations have also exposed challenges involving:

- Relevant source omitted from an individual model request.
- Incomplete producer-to-consumer behavioral paths.
- Dynamic and ambiguous call relationships.
- Missing compatibility contracts.
- Models ending investigations before collecting sufficient evidence.
- Repeated evidence consuming investigation capacity.
- Graph relationships failing to become useful delivered source.

These are active engineering and research areas.

Do not rely on CodeTurtle as your sole reviewer, correctness
guarantee, or automatic merge authority.


## GitHub Actions

CodeTurtle can be used in report-generation workflows for CI.

See the [example GitHub Actions workflow](examples/github-action.yml).

For the developer preview, use CI integration to collect and inspect
review artifacts alongside existing tests, linters, and human review.

Automatic merge decisions are outside the recommended preview scope.


## Documentation

| Document | Description |
|---|---|
| [Installation](docs/installation.md) | Installation and setup |
| [Reviewing repositories](docs/reviewing-repositories.md) | Revision, PR, staged, and local review |
| [Model providers](docs/providers.md) | Static, Ollama, and OpenAI configuration |
| [Configuration](docs/configuration.md) | Runtime configuration and limits |
| [CLI reference](docs/cli-reference.md) | Commands and options |
| [Review reports](docs/review-reports.md) | Understanding generated findings |
| [Privacy](docs/privacy.md) | Source and credential handling |
| [Troubleshooting](docs/troubleshooting.md) | Common operational issues |
| [Developer preview](docs/DEVELOPER_PREVIEW.md) | Qualification and support boundaries |
| [Roadmap](docs/roadmap.md) | Future development |
| [Architecture and engineering records](docs/vnext/) | Design decisions and implementation history |
| [Changelog](CHANGELOG.md) | Development history |


## Roadmap

### Implemented

- [x] Git revision-aware review
- [x] Tracked working-tree review
- [x] Staged change review
- [x] Pinned GitHub PR review
- [x] Native Python repository intelligence
- [x] Lexical and graph-assisted retrieval
- [x] Structured model-driven investigation
- [x] Authenticated source evidence
- [x] Investigation context management
- [x] Bounded automatic evidence recovery
- [x] Independent bounded behavioral verification
- [x] Explicit uncertainty and abstention
- [x] Conditional compatibility advisories
- [x] Request, time, and estimated cost controls
- [x] Markdown and JSON reports
- [x] Static review and offline demo
- [x] Ollama and OpenAI provider interfaces
- [x] Git-based uv and pipx installation
- [x] Experimental report-only developer preview

### Upcoming

- [ ] Live local-model qualification
- [ ] Broader native-model analytical evaluation
- [ ] Independent held-out review benchmarks
- [ ] Precision and recall measurement
- [ ] Developer usefulness evaluation
- [ ] Stronger cross-file and cross-object analysis
- [ ] Deeper receiver and dispatch resolution
- [ ] Callback and subprocess relationship analysis
- [ ] Improved proof context efficiency
- [ ] Incremental repository indexing improvements
- [ ] Large-repository cold-start optimization
- [ ] Expanded provider compatibility
- [ ] Additional programming-language support
- [ ] macOS qualification
- [ ] Versioned package distribution
- [ ] Stable public release

The immediate priority is improving measured real-world review
usefulness while maintaining the existing evidence and verification
requirements.


## Development

Clone the repository:

```bash
git clone https://github.com/venkatpachala/CodeTurtle.git
cd CodeTurtle
```

Install the locked development environment:

```bash
uv sync --frozen
```

Run tests:

```bash
uv run pytest -q
```

Inspect the CLI:

```bash
uv run codeturtle --help
```

Run the offline demo:

```bash
uv run codeturtle demo
```

Some historical evaluation and isolated execution tests require
dedicated environments or mounted fixtures.

See the engineering documentation for their qualification requirements.


## Contributing

Contributions and feedback are welcome.

Useful areas for contribution include:

- Real-world review examples.
- Incorrect or misleading finding reports.
- Repository intelligence.
- Python static analysis.
- Evidence retrieval and context management.
- Independent verification rules.
- Local model compatibility.
- Performance and memory optimization.
- Documentation and developer experience.

When reporting a review-quality issue, include:

1. CodeTurtle version.
2. Provider and model, if applicable.
3. Repository and revision identifiers.
4. Retrieval profile.
5. Relevant review configuration.
6. Expected behavior.
7. Observed review result.

Remove credentials and confidential repository information before
sharing artifacts.

See [CONTRIBUTING.md](CONTRIBUTING.md).


## Research direction

CodeTurtle explores the intersection of:

- Agentic AI systems.
- Repository-level retrieval.
- Static program analysis.
- Graph-assisted code intelligence.
- Evidence-grounded reasoning.
- Independent behavioral verification.
- Context engineering.
- Resource-aware inference.
- Reliable developer tooling.

Its long-term direction is an evidence-driven code review engine
capable of investigating introduced behavioral regressions across
repository boundaries while communicating uncertainty honestly.


## License

CodeTurtle is released under the [MIT License](LICENSE).

Third-party dependencies retain their respective licenses and notices.


## Author

Built by **Venkat Pachala**.

- GitHub: [@venkatpachala](https://github.com/venkatpachala)
- Repository: [CodeTurtle](https://github.com/venkatpachala/CodeTurtle)

If CodeTurtle is useful to you, consider opening an issue, sharing
feedback, contributing, or giving the repository a star.

---

**CodeTurtle — investigate the change, understand the consequence,
and verify the evidence.**
