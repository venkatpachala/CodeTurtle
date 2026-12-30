# Configuration

`codeturtle init` selects preferences and writes private user configuration to `~/.codeturtle/config.toml`. Set `CODETURTLE_HOME` to select another private directory. With the public `review` command, choose model-assisted review explicitly through `--provider`. Without it the command uses static mode.

```sh
codeturtle init --provider ollama --model qwen2.5-coder:7b --non-interactive
codeturtle config show
codeturtle config validate
```

The inspection commands show selected settings and credential availability without echoing key values. They do not send generation requests. Prefer supplying secrets through your shell or a secret manager. Keep any private TOML with credentials outside the repository and restrict its permissions.

| Variable | Purpose |
|---|---|
| `CODETURTLE_HOME` | Private configuration directory |
| `OPENAI_API_KEY` | OpenAI credential for explicitly selected hosted inference |
| `OPENAI_MODEL` | Default OpenAI model when no `--model` is given |
| `OPENAI_REASONING_EFFORT` | Reasoning effort for supported OpenAI models |
| `OLLAMA_BASE_URL` | Ollama server URL, normally `http://127.0.0.1:11434` |
| `OLLAMA_LOCAL_ONLY` | Enforce loopback transport when selecting Ollama |
| `OLLAMA_MODEL` | Default Ollama model when no `--model` is given |
| `OLLAMA_CONTEXT_TOKENS` | Explicit context window for the local model |
| `LLM_BACKEND` | Provider preference for workflows that use configuration selection |

Use explicit command options to override a provider or model for one review. Local preview does not use a repository `.env` to select credentials. See [provider-specific instructions](providers.md).
