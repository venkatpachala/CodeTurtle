# CLI reference

Use `codeturtle --help` for the full installed command list and `codeturtle COMMAND --help` for arguments. Put global `--no-color` before the command.

| Command | Task |
|---|---|
| `codeturtle --version` | Show installed package version |
| `codeturtle init` | Configure private preferences |
| `codeturtle doctor` | Inspect environment and configuration offline |
| `codeturtle config show` · `codeturtle config validate` | Inspect redacted settings and validate configuration |
| `codeturtle models list` | Request model names from Ollama |
| `codeturtle demo` · `codeturtle demo --control` | Render synthetic finding and control |
| `codeturtle review` | Review local revisions or tracked changes |
| `codeturtle report --input FILE` | Render stored canonical JSON |
| `codeturtle explain FILE FINDING_ID` | Explain recorded evidence |
| `codeturtle reproduce FILE FINDING_ID` | Describe existing reproduction inputs |
| `codeturtle preview pr` | Review a pinned PR into a local artifact |
| `codeturtle preview mcp --workspace ROOT` | Serve static review over MCP stdio |

`review-local`, `preview local`, repository setup, sessions, jobs and legacy PR commands remain available. Legacy publishing and execution switches are outside the report-only preview. See the [developer preview guide](DEVELOPER_PREVIEW.md) and `--help`.

| Review option | Behavior |
|---|---|
| `--repo PATH` | Repository directory, default current directory |
| `--base REV --head REV` | Comparison input, default `HEAD~1` and `HEAD` |
| `--working-tree` or `--staged` | Compare tracked working-tree or staged changes against HEAD |
| `--provider static\|ollama\|openai` | Select review mode explicitly |
| `--model NAME` | Override the configured model |
| `--local-only` | Reject hosted inference and require a local Ollama endpoint |
| `--max-cost USD` | Positive estimated admission cap required for OpenAI |
| `--max-requests COUNT --timeout SECONDS` | Bound review to at most 12 model requests and 300 seconds |
| `--profile lexical\|graph_assisted` | Choose optional graph context or lexical retrieval |
| `--format markdown\|json --output PATH` | Choose output format and file destination |

Progress and diagnostics can appear on stderr. Keep stdout separate when piping JSON. A created artifact can have a nonzero policy exit.

| Exit | Interpretation |
|---:|---|
| 0 | Policy found no blockers in the inspected scope |
| 1 | Policy recommends blocking |
| 2 | Review needs human attention. Argument errors also use 2. |
| 3 | Inconclusive or unavailable |

The demo uses successful command exit to indicate it rendered the example.
