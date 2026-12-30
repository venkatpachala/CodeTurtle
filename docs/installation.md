# Installation

Use Python 3.11 or later and Git. The CLI package is `codeturtle-review` and the executable is `codeturtle`. The supported install source is the GitHub repository.

```sh
uv tool install git+https://github.com/venkatpachala/CodeTurtle.git
# Or use pipx
pipx install git+https://github.com/venkatpachala/CodeTurtle.git
codeturtle --version
codeturtle doctor
```

Use `git+https://github.com/venkatpachala/CodeTurtle.git@COMMIT_SHA` in place of the Git URL to pin an audited revision. See the [GitHub checks](https://github.com/venkatpachala/CodeTurtle/actions/workflows/production-validation.yml) for current platform and Python test results. Restricted Graphify extraction is qualified separately on Linux with Python 3.12 and Bubblewrap 0.11.1. Systems without the restricted extractor can run a lexical review. No graph database is needed.

```sh
# Upgrade an installation managed by one tool
uv tool upgrade codeturtle-review
pipx upgrade codeturtle-review

# Remove an installation managed by one tool
uv tool uninstall codeturtle-review
pipx uninstall codeturtle-review
```

Upgrade a pinned installation by selecting a new reviewed commit explicitly. Uninstalling the CLI leaves reports and user configuration intact.

See [contributor setup](../CONTRIBUTING.md) for source development or [the README](../README.md#quick-start) for a first run.
