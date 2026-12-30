# Inference providers

| Provider | Interface | What to configure |
|---|---|---|
| `static` | Built-in source analysis | Git repository only |
| `ollama` | Ollama chat API and structured output | Running Ollama server, installed model and adequate context |
| `openai` | OpenAI Responses API and structured output | Private API key, supported priced model and explicit per-review cost cap |

Custom OpenAI-compatible servers need separate protocol and credential support. CodeTurtle does not expose this as a supported preview provider.

## Ollama

Start `OLLAMA_NO_CLOUD=1 ollama serve` if a server is not already running. Apply the setting on the server. See the [Ollama FAQ](https://docs.ollama.com/faq). Install a model following the [Ollama setup instructions](https://docs.ollama.com/). Use a model already present for a first run if it supports the required context and structured JSON output.

```sh
export OLLAMA_BASE_URL=http://127.0.0.1:11434
export OLLAMA_MODEL=qwen2.5-coder:7b
codeturtle models list
codeturtle review --repo . --base main --head HEAD --provider ollama \
  --model qwen2.5-coder:7b --local-only --max-requests 4 --timeout 120
```

The CLI does not pull models. Context length and model weights both use memory. If context does not fit, check the configured window and available memory before increasing it. Structured output violations and failed requests can leave results partial. The example model is a configuration example, and model quality varies. Ollama does not silently fall back to OpenAI. Use a loopback server for source that must remain on your machine.

## OpenAI

Set `OPENAI_API_KEY` privately. For example, on Bash, read it from input without echoing it.

```bash
read -rsp 'OpenAI API key: ' OPENAI_API_KEY
printf '\n'
export OPENAI_API_KEY
codeturtle review --repo . --base main --head HEAD --provider openai \
  --model gpt-6.2-sol --max-cost 0.25 --max-requests 4 --timeout 120 \
  --format json --output review.json
unset OPENAI_API_KEY
```

Choose a model supported by the Responses request schema and pricing table in the installed version. Model entitlement depends on your OpenAI account. `gpt-6.2-sol` is a recognized model in the packaged pricing table. Check [current pricing](https://developers.openai.com/api/docs/models/gpt-6.2-sol) before selecting a cap.

`--max-cost` sets a positive USD admission cap for the review. `--max-requests` and `--timeout` can lower the default bounds of 12 calls and 300 seconds. The gateway uses conservative estimated reservations and reconciles known usage. Unknown, unpriced or unreconciled usage can halt further requests. Costs are not coordinated across separate CLI processes. A synchronous provider can delay interruption while a request is in flight. Read the reported cost and policy outcome before rerunning a hosted review.
