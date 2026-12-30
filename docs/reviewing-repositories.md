# Reviewing repositories

`review` defaults to static analysis, Markdown output, BASE `HEAD~1`, and HEAD `HEAD`.

```sh
codeturtle review --repo /path/to/repository --base main --head HEAD
codeturtle review --repo . --base BASE_SHA --head HEAD_SHA --format json --output review.json
codeturtle report --input review.json --output review.md
```

Use existing branches, tags or commit IDs. Make both revisions available in shallow checkouts.

## Uncommitted changes

```sh
codeturtle review --working-tree --output working-review.md
codeturtle review --staged --format json --output staged-review.json
```

Both commands compare against `HEAD`. The working-tree option takes content from paths tracked at HEAD, including deletions. This option excludes untracked files and newly staged additions. The staged option reads the current index, including staged additions. Pause concurrent edits during capture.

Local-change review creates an immutable snapshot via a temporary index and writes Git objects that have no branch reference. Source files, the real index, and branch references stay intact. Unreferenced objects are eligible for normal Git cleanup.

## Pinned pull requests

```sh
codeturtle preview pr owner/repo#123 --base FULL_BASE_SHA --head FULL_HEAD_SHA --output review.json
```

The pinned workflow rejects revisions that have moved. Use private GitHub authentication for repositories you are authorized to access. The [report-only CI example](../examples/github-action.yml) uses read-only permissions and uploads artifacts. Set an audited reviewer pin before enabling it.
