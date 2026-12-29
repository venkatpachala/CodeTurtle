# RI-9B operational reliability repair

2026-12-29 · fix/graph-preparation-reliability · offline engineering qualification

## Incident and scope

Original reviewer `97238dcb822057503930d4f8708d79c438aebf98`, tree `56a0d3c27544c611d802d9d748493930b12af1e5`, is still tagged ri9b-reviewer-97238dc. The repair branched from documentation commit `59f5a7a2e829dedb53ea48c2524c18d03791e1f7` with safety tag ri9b-incident-safety-59f5a7a. Local main remained `503e418d14592c6e0d35f846576a63cd97455ab6`. All ten checks in the private incident manifest and all six harness hash checks passed. The native run, evaluation annotations, original worktree changes and financial history remain intact. The historical summary counted a missed root. This engineering assessment excludes the unattempted analysis from analytical scoring.

Click #2829 used BASE `88328fc8743d43566081d9f17acad5f5552f5a87` and HEAD `b5464b7e065bdfd952b1532880941f1be07e4e2b`. The host saw one socket frame, blocked before forwarding, journaled zero reservations and made zero external generation requests. The reviewer had captured four authenticated observations. It retained a local USD 0.029514 estimate for missing usage and attempted repair, which failed with BudgetExceeded. The resulting inconclusive report obscured the HEAD failure. No external liability arose. The failure is operational, with a secondary presentation issue.

## What the evidence establishes

ReviewRuntime built a shared RetrievalBudget of 30 active seconds. Its original pair deadline was the earlier of the review-constrained local deadline and monotonic now plus remaining divided by four. Both revision workers received the same deadline. EphemeralGraphStore.load then assigned each side now plus the smaller of eight seconds and **half** the time left. The first instrumented preparation had 7.499996 s at the provider, 3.748727 s at BASE store entry and 3.31047 s left at worker launch. Provider identity, projection, process startup, output collection, reauthentication and artifact validation competed for that shortened interval. The outer index used the longer deadline. The sandbox worker runs under its parent's absolute cutoff and separate resource limits. It has no independent wall-clock allotment.

The original 7.452519 graph worker-seconds plus 2.205055 retrieval seconds account for 9.657574 active seconds. Distinct concurrent threads each consume active time. Nested work in a thread counts once. Dividing that total by two cannot reconstruct either worker's exit or prove a timeout.

In the original extractor, a broad ValueError catch wrapped GraphUnavailable. Further catches in the store, index and prepare path discarded the detail. The surviving native record therefore cannot establish a unique historical substage. A controlled 2.6 s delay before **HEAD only** reproduced BASE loaded and HEAD degraded in both original runs, each with extraction_absolute_deadline. Removing only the nested division recovered both pairs. Separately, pinning to one logical CPU caused extraction timeouts, projection expiry and validation expiry after workers exited successfully. No incident-time CPU trace establishes which occurred in the paid-path attempt.

| Click A offline experiment | Pairs loaded | Median wall s | p95 / maximum s |
|---|---:|---:|---:|
| Original concurrent | 10/10 | 2.519 | 2.691 |
| Original sequential | 10/10 | 3.721 | 3.973 |
| Concurrent single allocation | 10/10 | 2.463 | 2.860 |
| Diagnostic 5 s | 10/10 | 2.579 | 3.617 |
| Diagnostic 8 s | 10/10 | 2.607 | 2.840 |
| Diagnostic 12 s | 10/10 | 2.551 | 2.752 |
| Original persistent build | 10/10 | 2.545 | 2.703 |
| Original read-only reuse | 10/10 | 0.751 | 0.797 |
| Single-core original pilot | 6/10 | 3.838 | 4.017 |
| Single-core interleaved original | 8/10 | 3.947 | 4.139 |
| Single-core interleaved sequential | 10/10 | 3.819 | 4.216 |
| Single-core interleaved single allocation | 10/10 | 4.097 | 4.451 |
| Delayed HEAD original | 0/2 | 3.788 | 3.788 |
| Delayed HEAD single allocation | 2/2 | 4.721 | 4.753 |

The p95 is nearest rank and equals the maximum at these sample sizes. Timings include slow and failed attempts. Different series and other engineering activity sometimes overlapped. An empty graph cache does not imply cold OS pages. No population reliability or causal speedup claim follows.

## Corrected lifecycle

1. The existing input provider resolves immutable trees, then the runtime sets up native impact navigation. The Python index remains lazy. `retrieval_profile.graph_deadline` allocates once using the existing quarter rule. With 30 seconds available both sides share 7.5 wall seconds. At most two concurrent revision tasks can consume about 15 active seconds before cleanup, preserving the other half for repository tools. Existing worker count 1 selects bounded sequential preparation under the same pair deadline. Git subprocess waits inherit the remaining projection allowance via a context-local deadline. CPU, process, memory, output and network restrictions remain intact. Synchronous Python parsing, process creation, filesystem calls and cleanup can overrun cooperative limits. Expired work is checked again before acceptance.
2. The existing SnapshotGraphStore keys include repository and paired source identity, revision side, revision, selected path and byte hashes, omissions, limits, pinned provider and dependency identity, projection and validation policies, extractor and worker file hashes. A validation-policy change invalidates earlier caches. Cache roots must be trusted, outside the target, with no symlink traversal. Artifact and lock descriptors must refer to single-link regular files owned by the runtime or root without group or world write access. The configured directory is a trusted host boundary. A self-contained checksum alone cannot establish provenance against a malicious owner.
3. Explicit builds take a nonblocking per-key lock, authenticate the projection, recheck source bytes and snapshot, quarantine unsupported records, validate the envelope and nested metadata, fsync a temporary file and replace it on the same filesystem. Ordinary exceptions clean the temporary file. Abrupt process death can leave an ignored temporary file. Atomic visibility does not guarantee directory-entry durability after power loss. A fresh read-only load projects the source again and verifies the identity, hash, schema and bounds. Normal review uses ephemeral storage unless an explicit cache is configured. Refresh is opt-in.
4. Each SnapshotGraphProvider retains its indexed artifact. Strict `ReviewRuntime.run(context, require_graph=True)` checks both retained objects, revision and paired source identities before scheduling any semantic work. The read-only receipt records accepted IDs, timing and failures. There is no second graph build. Failure returns GRAPH_TREATMENT_UNAVAILABLE, failed health, unassessed analysis, comparison revision and diff digest. A successful process exit can mean an enforced stop. Consumers must inspect operational_status and health. Ordinary product mode keeps its existing optional, explicitly degraded fallback. A graph edge is a lead and never verifies a finding.
5. The trusted Unix transport binds the exact run, case, fresh attempt challenge and body digest to an explicit pre-dispatch response. Only the isolated adapter can return the typed no-reservation confirmation. The existing ledger releases that reservation once. Unknown dispatch, missing usage, malformed frames, replay and untrusted exceptions retain conservative accounting. Gateway cancellation stops later dispatch. Discovery and proof denial terminate without schema repair. A denied proof preserves prior settlements and leaves the hypothesis unresolved. The host owns external transmission counts. No key, evaluation metadata, historical response or fixture is mounted in the reviewer.

### Safe failure taxonomy

The per-side diagnostic stores a monotonic stage timeline, configured absolute deadline and residual time, worker startup, exit or signal, captured byte counts, safe limits and available CPU and RSS, source count, projection and artifact identities, cache mode and hit/build disposition. The surrounding result binds the review and snapshot. Raw stderr, exception strings, private paths and source text are excluded from the diagnostic. Optional fields remain absent when no worker or validated output exists.

| Failure family | Representative stable codes |
|---|---|
| Inventory and projection | GRAPH_SOURCE_UNAVAILABLE, GRAPH_PROJECTION_FAILED, GRAPH_PROJECTION_TIMEOUT, GRAPH_SOURCE_DRIFT |
| Provider | GRAPH_PROVIDER_UNAVAILABLE, GRAPH_PROVIDER_IDENTITY_MISMATCH, GRAPH_ENVIRONMENT_DRIFT |
| Storage | GRAPH_CACHE_MISS, GRAPH_CACHE_CORRUPT, GRAPH_CACHE_UNTRUSTED, GRAPH_BUILD_BUSY, GRAPH_PUBLICATION_FAILED |
| Worker | GRAPH_WORKER_LAUNCH_FAILED, GRAPH_WORKER_EXIT_FAILED, GRAPH_WORKER_SIGNALLED, GRAPH_EXTRACTION_TIMEOUT, GRAPH_OUTPUT_LIMIT |
| Validation and loading | GRAPH_ARTIFACT_INVALID, GRAPH_ARTIFACT_TOO_LARGE, GRAPH_VALIDATION_TIMEOUT, GRAPH_INDEX_FAILED, GRAPH_INDEX_TIMEOUT, GRAPH_UNKNOWN_FAILURE |

### Implementation references

Python 3.12 documents [monotonic clocks](https://docs.python.org/3.12/library/time.html#time.monotonic), [subprocess timeouts and signal return codes](https://docs.python.org/3.12/library/subprocess.html#subprocess.Popen.returncode), [exception chaining](https://docs.python.org/3.12/tutorial/errors.html#exception-chaining), [resource limits](https://docs.python.org/3.12/library/resource.html) and [executor shutdown](https://docs.python.org/3.12/library/concurrent.futures.html#concurrent.futures.Executor.shutdown). These explain residual waits, explicit group cleanup and why independent thread time differs from elapsed time. Python's [flock](https://docs.python.org/3.12/library/fcntl.html#fcntl.flock) and [replace](https://docs.python.org/3.12/library/os.html#os.replace) support a local single-writer, atomic publication path. [Bazel caching](https://bazel.build/remote/caching) illustrates separating action inputs from output digests. [gRPC status codes](https://grpc.io/docs/guides/status-codes/) distinguish failed prerequisites from resource exhaustion. Neither service was added. [Bubblewrap](https://github.com/containers/bubblewrap) provides namespace and mount isolation. The existing profile additionally denies process creation and networking. Installed graphifyy 0.9.50 matched the pinned [extract implementation](https://github.com/Graphify-Labs/graphify/blob/43d54acbfa9e731f7a592bb582c1f4b9d48ed73e/graphify/extract.py#L5665), SHA-256 f631577b92acc83f15eb91f06ca6c09e1f2f6409cd9214e162655bd0e7eb57b6. Graphify runs with parallel=False and max_workers=1. Revision parallelism belongs to CodeTurtle.

## Qualification and independent review

Frozen reviewer `ri9b-repair-reviewer-51c022c` resolves to `51c022cadf7e6309fc90b7eccc453e0a184c7445`, tree `c53e2c349f54f14f92d9378c386dd8b62014783e`. The detached checkout, private projection and socket manifest matched all 218 projected files. The final offline freeze receipt SHA-256 is `67015103cca51b29b388c9b9c44e03dccc15d280310e8bde9c1eaa27cdce4caf`.

| Final Click A preparation | Loaded | Median / p95 / max wall s | Median active s | Peak reviewer KiB |
|---|---:|---:|---:|---:|
| Selected ephemeral concurrent | 30/30 | 2.395 / 3.905 / 3.906 | 4.647 | 84,984 |
| Persistent cold | 10/10 | 2.327 / 2.439 / 2.439 | 4.526 | 86,816 |
| Read-only warm | 10/10 | 0.699 / 0.799 / 0.799 | 1.366 | 82,980 |

The 80 final extractor workers exited 0. Warm loads started none. Each read-only pair retained both original artifact IDs and identical on-disk hashes. As a separate check, 69b8dcd loaded 30/30 ephemeral, 30/30 persistent cold and 30/30 warm pairs. Its runtime projection differs only in strict failure provenance. Earlier intermediate cold/warm and ephemeral series remain separately identified in the measurement report. All 354 planned attempts have isolated argv, stage and exit receipts, including deliberately failed controls. The aggregate check independently verifies the cache bytes, paired IDs, zero warm extractions and read-only mounts. An in-progress summary refused qualification while the last series was incomplete. Its receipt was preserved. There were no unexplained failures in completed measurement series.

| Final median by revision | Projection s including recheck | Extraction s | Decode s | Index after artifact s | Total s | Worker output / envelope bytes |
|---|---:|---:|---:|---:|---:|---:|
| Ephemeral BASE | 0.318 | 1.494 | 0.052 | 0.242 | 2.370 | 1,277,781 / 1,274,562 |
| Ephemeral HEAD | 0.311 | 1.460 | 0.059 | 0.241 | 2.368 | 1,277,781 / 1,274,562 |
| Persistent BASE | 0.352 | 1.433 | 0.061 | 0.205 | 2.310 | 1,277,786 / 1,274,562 |
| Persistent HEAD | 0.331 | 1.433 | 0.062 | 0.208 | 2.273 | 1,277,781 / 1,274,562 |
| Warm BASE | 0.244 | — | 0.059 | 0.369 | 0.684 | — / 1,274,562 |
| Warm HEAD | 0.236 | — | 0.068 | 0.371 | 0.682 | — / 1,274,562 |

Median residual time at ephemeral worker launch was 7.089 s BASE and 7.096 s HEAD. Stage medians are separate distributions. Totals include setup and publication. Full monotonic timelines, p95, maxima and exit status live in the private measurement package.

### Disconnected canonical controls

The separate host and reviewer used networkless Bubblewrap namespaces, a private Unix socket, synthetic Responses-format settlements and no API credentials. Host and driver are frozen **offline** adapters. The historical native launcher remains preserved and must not be used unchanged. The host checks graph status, revision and ID before dispatch. The controller compares runtime-retained IDs against the graph receipt. ReviewRuntime runs with the explicit strict flag. Each Git-only input passed exact reachable-object equality and fsck. No target modules or tests ran. Scoring happened outside the reviewer. Click #2788 used BASE `380008389b32ca2b7de7c73f670a9eee1562004e` and HEAD `1787497713fa389435ed732c9b26274c3cdc458d`.

| Strict case | Discovery / proof | Proof chars | RI-9A → corrected lines | Complete windows | Preparation / review / controller s |
|---|---:|---:|---:|---:|---:|
| A | 2 / 1 | 21,865 | 71 → 71 / 146 | 4/9 | 3.397 / 9.233 / 10.309 |
| B | 4 / 1 | 21,874 | 25 → 25 / 25 | 4/4 | 3.827 / 10.719 / 12.043 |

A issued two discovery calls then proof. B issued two discovery calls, proof and two more discovery calls. Preparation is included in review time. The separate lexical and ordinary graph-assisted runs preserved all four proof transmissions and the same line counts. Four of eight strict socket bodies were byte-identical to RI-9A. Replacing only each run's own BASE and HEAD artifact IDs with common side markers yielded eight matching digests. Changes to the cache identity explain the remaining four byte differences. No additional unique Graphify witness lines appeared. Synthetic proof delivery measures plumbing only.

| Injection | Local envelopes | Synthetic forwards | Observed result |
|---|---:|---:|---|
| HEAD extraction deadline | 0 | 0 | GRAPH_TREATMENT_UNAVAILABLE, GRAPH_EXTRACTION_TIMEOUT, no verdict, no reservation or repair |
| Trusted host graph denial after successful preparation | 1 | 0 | Released unsent once, zero outstanding, no budget masking |
| Proof admission under a deliberately small simulated case cap | 3 | 2 | Two discovery settlements retained, denied proof released once, unresolved lead, no schema repair |

All five socket cases had zero external transmissions and USD 0 expenditure. Synthetic charges are test data. The final proof-denial fixture exercised an actual Authority case-cap refusal after two simulated settlements. Deterministic suites also cover the reverse and dual timeouts, expired projection, stale or malformed cache, lock contention, interrupted publication, worker startup, signal, output bound, invalid profile and source drift, timeout cleanup, forged and replayed replies, unknown delivery, missing usage, cancellation, duplicate prevention and conservative settlement. Existing independent source verification, advisory and publication tests ran unchanged.

Two initial review attempts ended before findings. Subsequent independent reviews and recheck identified cache file trust, nested cache metadata, unbounded Git waits relative to the graph deadline, missing explicit strict invocation, proof-denial misclassification, incomplete measurement checks and wrong merge-base provenance. The corrections are reflected above. The first full run failed nine tests whose disposable targets contained their graph cache. The fixtures now use separate directories and a negative test forbids in-target caches. A first fixture adjustment collided on an exported directory name, corrected by retaining each unique test name. The first proof-denial rendering attempt used an uninitialized budget variable and failed two socket controls. It was fixed and all controls rerun. Original failed outputs were retained. No policy or assertion was relaxed.

### Reproduction and receipts

V denotes the private RI worktree's ignored .validation/ri-program directory. Listed commands describe completed runs. Use fresh receipt names for further offline experiments. The full exact argv, file groups, manifests and isolated commands are retained there.

```sh
cd "$V"
python3 -IB repair-final-shards.py
python3 -IB qualify-wheel.py "$V/repair-final-exact" wheel-repair-final
python3 -IB compare-click.py repair-click-final "$V/repair-final-exact" 51c022cadf7e6309fc90b7eccc453e0a184c7445
python3 -IB repair-socket/launch.py qualified-final a b head host proof
python3 -IB repair-final-score.py qualified-final
cd "$V/repair-measure"
python3 -IB exact.py final 51c022c
python3 -IB ephemeral.py final 1 31
python3 -IB cache_run.py final 1 11
python3 -IB summarize.py
python3 -IB render.py
sha256sum --quiet -c receipts.sha256
cd "$V"
python3 -IB repair-freeze.py
```

Final commands exited 0. All twelve candidate groups and the separate baseline gate exited 0. The candidate had **2,005 passed, zero failed, 21 skipped**. The skips require seven historical disposition fixtures, three dedicated phase 03 mounts, six preserved 00C replay mounts and five opt-in Docker tests. The seven installed wheel checks returned 0, 0, 0, 0, 0, 2 and 2 as expected for help, preview help, doctor, review help, report help, local example and stored report. Wheel SHA-256 `d115ff3f34f94a685c7c531d4a7c993852a1be330be0bca2c30852868b49eab0`. Python 3.12.16 and Graphify 0.9.50 ran from installed dependencies without a checkout mount in the smoke test.

| Offline component | SHA-256 |
|---|---|
| Authority | b73dfb18b3b0c929bd2710e49838cad9549a72e615cfca006b13ff9bd1541c03 |
| Host | e9c3c7469f626376f0cff6adcaec209750cb6e71a7c0f1fb2c514f989429d578 |
| Driver | 6e5bb3f459b3eac882a98c354263d969cd74984b793e68fb988491845ee7dfe9 |
| Launcher | cc31b1f4d72d722c39da591f368acf2ebdf3f3a2bb450e87b39c40c0ae29750a |

### Local commit inventory

- 02e4c44 reproduces nested deadlines and missing strict admission.
- 39fe916 preserves worker causes and graph receipts and removes the second division.
- bb1d952 binds trusted denials and releases only confirmed unsent attempts.
- bb38ff3 adds runtime readiness and primary failure reporting.
- 58489f5 tightens cache trust, metadata validation and Git wait limits.
- 69b8dcd stops proof repair after a terminal denial.
- 3bb8b28 separates fixture targets and trusted caches.
- 51c022c preserves the actual comparison revision and diff digest on denial.
- The documentation-only commit containing this record updates HLD, LLD, STATE and the operational roadmap after the freeze.

### Decision and owner questions

**Why did BASE load while HEAD failed?** One side completed while the other returned a generic failure. An asymmetric startup delay reproduces this exact pattern. The historical cause cannot be uniquely identified.

**Was the effective deadline approximately 3.75 seconds?** Yes for the frozen concurrent cold path. The independent probes measured the nested reduction directly.

**Did the nested deadline contribute?** It caused demonstrated failures in controlled reproductions. Attribution to the original run remains plausible and unproven.

**Was worker contention involved?** Restricting CPU reproduced deadline failures. The incident did not retain sufficient CPU measurements to establish contention at that time.

**Can validated graphs be reused?** Yes. Read-only loads reauthenticated source, artifact hashes and IDs without workers. The selected strict treatment retains the original ephemeral mode with the corrected deadline.

**Can strict evaluation stop before semantic generation?** Yes. The forced missing revision produced zero envelopes and no analytical score.

**Does reporting retain the cause?** Yes. New receipts distinguish the failing side and safe code. A trusted first-request refusal also establishes zero dispatch. The old receipt cannot be retroactively refined.

**Is the combined profile ready?** Offline readiness, refusal and transport simulation are qualified. A new hosted run still needs a separately bound native host adapter using the new protocol, fresh pricing, entitlement, credit and spending authority, a shared serial ledger and a disconnected rehearsal of that exact adapter. Hosted inference and analytical effectiveness remain unqualified.

**What budget is proposed?** For a separately authorized A-then-B run, propose up to USD 0.40 aggregate, A up to 0.30 and B up to the smaller of 0.25 and the shared remainder, only if a new balance check supports the desired reserve. Observed request shapes estimate USD 0.090336 and 0.140854 under ordinary pricing, 0.103920 and 0.1615675 for 30-minute writes, and 0.171840 and 0.265135 under the all-12-hour-write scenario. The last total of 0.436975 exceeds 0.40. Each request must be admitted and settled serially, so completion cannot be guaranteed. No former authority has been carried forward.
