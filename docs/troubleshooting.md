# Troubleshooting

- If the command is missing, check `uv tool list` or `pipx list`, and confirm the tool's executable directory is on `PATH`.
- If Git cannot resolve a revision, check `git rev-parse --verify REV` in the selected repository. For a shallow checkout, make the required revisions available.
- If Ollama reports no models, verify the server address, start the server if needed, and run `codeturtle models list`. Use an exact installed model tag.
- If hosted admission refuses a request, check the model, cap and credential presence with `codeturtle config show`. Avoid repeatedly retrying a failed hosted request.
- If graph context is degraded, inspect the report reason or choose `--profile lexical`.
- If a report says `NEEDS_REVIEW` or `INCONCLUSIVE`, inspect the scope and open evidence obligations even when a file was successfully created.

When reporting a problem, include the version, operating system, Python version and a synthetic reproduction. Remove tokens and private paths from output.
