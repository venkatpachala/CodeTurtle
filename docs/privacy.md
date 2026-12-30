# Privacy and security

The report-only preview reads Git source and writes local artifacts. Static review and the offline demo require no inference credentials. The documented preview commands do not execute target code.

Authorize transmission before selecting OpenAI. The request can include unchanged source relevant to an investigation as well as diff lines. Ollama receives a prompt at its configured endpoint. Use the loopback-only guard with an Ollama server you trust, and set `OLLAMA_NO_CLOUD=1` on the server for local operation. CodeTurtle cannot control what a server does after receiving a request.

Keep credentials in your environment or private user configuration. Config inspection redacts credential values. Inspect reports and workflow artifacts before sharing. They can contain source, prompts, and model output. Remove private details before opening a public issue.

Graph-derived context is tied to snapshot identity. Restricted Graphify extraction requires a qualified Linux isolation profile. Missing graph context is reflected in review completeness. [Security reporting](../SECURITY.md)
