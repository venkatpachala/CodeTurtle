# Main integration and publication

Status: local integration qualified. Publication is owner-authorized and GitHub checks are evaluated against the pushed commit.

Starting branch `vnext/01d-input-identity`, HEAD `a477be3dfa86dcc33b25e2dc10931801da168de5`. Starting remote main and merge base `a8f68531b974ca59ed675435261dae0374da2f4a`. The remote is the intended `venkatpachala/CodeTurtle` repository. All 31 development commits are descendants of main. All 21 specifically requested checkpoints were verified as ancestors. No remote-only commits existed during intake.

## Work preservation and scope

A safety branch references the starting HEAD. A private archive and per-file hash manifest preserve the original modified and untracked files. Work proceeds in a separate integration worktree. No reset, cleaning, history rewriting or force push is used. Original identities and authorship remain unchanged.

Accepted work includes the analytical engine, source authentication, independent verification, high/critical policy, runtime reliability, usage accounting, report-only local and pinned PR preview, workspace-confined MCP, coding-agent skill, packaging, reusable comparison adapters, tests, CI and engineering records.

The closed bounded-investigator implementation and CLI/agent hooks remain local. Local evaluator datasets, private agent configuration, validation artifacts, native requests/responses, account ledgers, mirrors and generated graphs are excluded. Historical records are preserved locally. Public copies use portable links and withhold private account amounts. Unrelated older local walkthroughs and scratch scripts remain untouched.

## Logical commits

The existing 31 commits are preserved. Outstanding accepted work is organized around the following boundaries.

- `e5b0639` adds bounded report-only previews and workspace MCP tools.
- `80de1cc` adds canonical offline discovery comparison adapters.
- `d8d5dc7` excludes private configuration and generated evaluation artifacts.
- `54549a4` pins Graphify and ships the report-only coding-agent skill.
- `fa97bd5` validates installed previews and the complete analytical suite in CI.
- Documentation commits reconcile the public product overview and accepted engineering records.

Each boundary was selectively staged, reviewed and checked with `git diff --cached --check`. No empty or indiscriminate staging commits were created.

## Integration corrections

The older preview forced lexical retrieval over the accepted graph-assisted default. It now defaults to the canonical profile and retains explicit lexical control. Offline doctor uses current retrieval limits and accepts the combined alias. The comparison adapter now recognizes current canonical navigation and specialist instructions, keeping those instructions identical across prompt ablations. Its regression tests retain source-exclusion assertions. The closed investigator stays absent from production wiring.

CI now adds the full Linux suite with actual Graphify extraction, alongside existing Python 3.11/3.12 Linux/Windows contract selections. The report-only PR workflow installs an explicitly audited reviewer revision through `CODETURTLE_REV`, with read-only permissions and no model or target execution step. All third-party Actions are pinned to verified commit SHAs. No configured lint or type checker was present. YAML structure and embedded shell syntax were validated.

## Qualification

The initial suite passed 1,548 tests. After artifact-reader portability corrections, the final suite passed **1,559 tests, zero failures and 21 unchanged skips**, with actual restricted Graphify extraction enabled, in 111.26 seconds. The prior committed checkpoint had 1,517 passes. The additional 42 passing cases belong to preview/comparator qualification and eleven artifact-reader regressions. The artifact/checkpoint/runtime/preview focused selection passed 81 tests. The focused preview/policy/CLI selection passed 79 tests. The final overlapping preview/action/comparator selection passed 42 tests. These counts are not additive.

Skip reasons remain five gated Docker cases, three dedicated historical evaluation modules, six replay sandbox cases, one preserved pre-implementation source case and six frozen diagnostic-input cases. No assertions or publication safeguards were relaxed to pass.

`uv lock --offline --check` passed. The own wheel was built and inspected, with 338 members and 242 application Python members byte-checked against source. It contains the preview skill and guide and excludes private runtime and investigator files. A fresh disposable environment installed this wheel offline without dependencies and reused the existing dependency environment. Installed imports, CLI help, doctor, static Git review and report rendering passed under isolation. This local smoke test does not establish a dependency-cold external installation. Build-tool caches had expired, so the final isolated build downloaded build dependencies. Intermediate failures and corrections remain in private validation receipts.

Outgoing-history hygiene scanned all blob versions in the original 31 commit trees. No new credential patterns were found. Two broad fixture matches are unchanged from remote main. Final integration history and tree are scanned again before publication. Public metrics summarize observations without publishing private provider transcripts or evaluator registries.

## Publication follow-up

The first published workflow run was rejected before jobs started because runner-specific paths were used in job-level environment expressions. The follow-up initializes these paths after runner startup. Local `actionlint` 1.7.12 validation then passed. Ubuntu 22.04's packaged Bubblewrap 0.6.1 then failed the required namespace flags. CI builds the qualified 0.11.1 from pinned upstream commit `124c4cdf4321f63ef17a1cb0ce8f9dd45bd7adbe` without setuid and preflights the namespace controls. The locked extraction job uses uv-managed Python 3.12, matching local qualification, rather than depending on the hosted interpreter's external loader environment.

Windows contract runs exposed the absence of `O_NOFOLLOW`. The artifact reader now uses [CreateFileW with OPEN_REPARSE_POINT](https://learn.microsoft.com/en-us/windows/win32/api/fileapi/nf-fileapi-createfilew) and checks the file type and [FileAttributeTagInfo](https://learn.microsoft.com/en-us/windows/win32/api/winbase/ns-winbase-file_attribute_tag_info) on the same handle. It rejects reparse points, directories and non-disk handles before CRT ownership transfer. POSIX protection, size bounds and all verification checks remain intact. Eleven tests cover exact bounds, invalid limits, failure cleanup and handle validation. Independent read-only source review found no blocking issue. Parent-directory symlink policy remains unchanged.

Initial runs and subsequent CI results remain visible in GitHub Actions. A documentation portability pass also restored relative source pointers and marked the older intake audit as historical.

## Analytical limitations and acceptance boundary

The development pilot reviewed four PRs. Two known annotated roots were discovered and one native proof supported a regression. There were zero independently verified findings and zero false defect allegations on the scoped controls. All four remained partial. Broad precision/recall and production readiness remain unqualified. The Windows artifact reader is covered by the CI contract matrix. Broader Windows isolation and synchronous interruption/cross-process finance retain documented limits.

No R8–R13 implementation, paid inference, external PR execution, review-comment publication or external release is authorized by this integration. GitHub main and its actual CI status are verified in the final owner handoff.

## Learning checkpoint

- Preserving commit identity requires integrating ancestry rather than recreating accepted changes.
- Qualifying a source tree, installing its wheel and observing remote CI are distinct evidence.
- A model-supported proof can remain unresolved when independent verification or authority is incomplete.
