# CodeTurtle

**Repository-aware code review for your terminal.** Compare Git revisions, investigate changed Python behavior, and produce evidence-backed reports using static analysis, a local Ollama model, or your own supported OpenAI API key.

[![Production contract validation](https://github.com/venkatpachala/CodeTurtle/actions/workflows/production-validation.yml/badge.svg)](https://github.com/venkatpachala/CodeTurtle/actions/workflows/production-validation.yml)
[![Python 3.11+](https://img.shields.io/badge/Python-3.11%2B-3776ab)](https://github.com/venkatpachala/CodeTurtle/blob/main/pyproject.toml)
[![MIT license](https://img.shields.io/badge/License-MIT-2ea44f)](LICENSE)

Experimental developer preview · Report-only workflow · Python-focused semantic analysis

### See a review

The offline demo uses two versions of a small Python repository and scripted inference. This excerpt is from the generated report.

```text
Decision    NEEDS_REVIEW
Analysis    partial
Finding     F-001 — Envelope.__init__: return contract violated (medium)
Location    app.py:4
BASE return 'plain'
HEAD return 'encoded'
Disposition STATIC_CONFIRMED · Blocking False
```

[Full Markdown report](docs/examples/demo-review.md) · [Matching control](docs/examples/demo-control.md) · [JSON excerpt](docs/examples/review-excerpt.json)

## Quick start

Install from GitHub with Python 3.11 or later and Git available.

```sh
uv tool install git+https://github.com/venkatpachala/CodeTurtle.git
```

For pipx, use `pipx install git+https://github.com/venkatpachala/CodeTurtle.git`. Both install the `codeturtle` executable. See the [installation guide](docs/installation.md) for platform details, version pinning, updates, and removal.

```sh
codeturtle doctor
codeturtle demo --output demo-review.md
codeturtle review --repo . --base main --head HEAD --output review.md
```

The demo needs no local model or API key. The review command uses static analysis by default. Run it from your repository, or set `--repo` to another checkout. Replace `main` with the base branch or commit for your change.

Review tracked working-tree changes with `codeturtle review --working-tree` or review the index with `codeturtle review --staged`. Both compare against `HEAD`. To save machine-readable output, add `--format json --output review.json`, then run `codeturtle report --input review.json --output review.md`. [Repository review guide](docs/reviewing-repositories.md)

## Choose a model

**Ollama.** Start your local Ollama server and make a compatible model available. Choose a model and memory budget suited to your machine. The model name below illustrates configuration.

```sh
OLLAMA_NO_CLOUD=1 ollama serve
# In another terminal
ollama pull qwen2.5-coder:7b
codeturtle init --provider ollama --model qwen2.5-coder:7b --non-interactive
codeturtle models list
codeturtle review --provider ollama --model qwen2.5-coder:7b \
  --local-only --base main --head HEAD --max-requests 4 --timeout 120
```

**OpenAI.** Supply `OPENAI_API_KEY` through your environment or private configuration. Hosted review can transmit source and incur API charges. Use a [supported priced model](docs/providers.md) and set an explicit estimated spend cap in USD.

```sh
codeturtle review --provider openai --model gpt-6.2-sol \
  --base main --head HEAD --max-cost 0.25 --max-requests 4 --timeout 120
```

Admission estimates and reconciled usage are separate. An estimate does not guarantee the invoice amount. The preview has no configurable OpenAI-compatible endpoint. [Provider setup and cost controls](docs/providers.md) · [Configuration](docs/configuration.md) · [Privacy](docs/privacy.md)

## How it works

A change inside one function can affect a caller or consumer in another file. CodeTurtle uses repository context to trace those connections and preserves the revision and location of source used to support a claim.

```mermaid
flowchart LR
  G["Git revisions"] --> S["Snapshot and change analysis"]
  S --> R["Repository intelligence<br/>Python index, lexical search, optional Graphify"]
  R --> E["Evidence selection"]
  E --> I["Investigation"]
  M["Explicit model selection<br/>Ollama or OpenAI"] --> I
  I --> V["Independent verification and review policy"]
  V --> O["Markdown or JSON report"]
```

Graphify is optional context. Its inferred links guide exploration, and source authentication and verification remain separate. Model-assisted investigations can request source and reassess once after recovering specific missing evidence under the existing limits.

## Read the result

A confirmed finding states a trigger, its BASE and HEAD consequences, and supporting source. Advisories and unresolved investigations are separate. A completed report can still describe a partial review. Configuration limitations, missing source, unsupported behavior, and budget stops can leave a report inconclusive.

The preview is a Python-focused aid to human review. Native analytical accuracy, broad repository coverage, and production reliability remain unqualified. The documented preview produces local reports or CI artifacts. It does not approve, merge, publish comments, or execute target code. [Report guide](docs/review-reports.md) · [Current limitations and roadmap](docs/roadmap.md)

## Commands and project links

| Task | Command |
|---|---|
| Help or installed version | `codeturtle --help` · `codeturtle --version` |
| Private setup | `codeturtle init` · `codeturtle config show` · `codeturtle config validate` |
| Check local dependencies | `codeturtle doctor` · `codeturtle models list` |
| Try the synthetic fixture | `codeturtle demo` · `codeturtle demo --control` |
| Review or render a report | `codeturtle review --help` · `codeturtle report --help` |

[CLI reference](docs/cli-reference.md) · [Troubleshooting](docs/troubleshooting.md) · [Developer setup and contributing](CONTRIBUTING.md) · [Changelog](CHANGELOG.md) · [Roadmap](docs/roadmap.md)

CodeTurtle is available under the [MIT license](LICENSE).
