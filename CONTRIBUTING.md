# Contributing

Use Python 3.11 or later, Git and uv. Install the locked development environment.

```sh
git clone https://github.com/venkatpachala/CodeTurtle.git
cd CodeTurtle
uv sync --frozen
uv run --frozen codeturtle --help
uv run --frozen codeturtle demo --output /tmp/codeturtle-demo.md
uv run --frozen python -m pytest -q -ra -p no:cacheprovider
```

Restricted Graphify extraction tests use the qualified Linux setup in the [validation workflow](.github/workflows/production-validation.yml). Describe the behavior change, reproduction and tests in a pull request. Preserve source identity, verification policy, and explicit incomplete outcomes. Use synthetic or authorized examples with no credentials or sensitive source. See the [engineering instructions](AGENTS.md) and [security reporting](SECURITY.md).
