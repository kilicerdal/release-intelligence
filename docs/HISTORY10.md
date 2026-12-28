# Finding a release regression in Git history

Three separate experiments answer different questions. The first replays actual TypeScript revisions from Erdal Kilic’s [eAI Engineering project](https://github.com/kilicerdal/eai-engineering). The next two create synthetic Git repositories to test commit attribution, merged behavior and rollout order. They work without an account, a remote or a model.

[Recorded findings](../evaluation/v10/history/report.json) · [Historical protocol](../evaluation/v10/history/protocol.json) · [Original excerpts and MIT license](../evaluation/v10/history/source/LICENSE) · [Tests](../tests/test_history_git.py)

## Repeat the checks

Use [the project environment](../README.md#native-setup) with Git 2.38 or newer. Run from the project root. Only the last command needs the installed Chromium browser.

```sh
.venv/bin/python -m assurance.history --help
.venv/bin/python -m assurance.history show
.venv/bin/python -m assurance.history verify
.venv/bin/python -m assurance.history browser
```

The verification command checks the saved historical receipts and source fingerprints, recreates the 100 commits, runs the investigation, constructs the branches and compares the results with the recorded JSON. The browser command reruns all nine focused historical checks and requires exact agreement. A browser launch or execution error fails verification.

## v8.5 · Three historical fixes

| Requirement | Before | Repair | Unrelated change | Controlled observation |
| --- | --- | --- | --- | --- |
| STORY-1 · Disclose the evidence behind all four project cards | [6bd869c](https://github.com/kilicerdal/eai-engineering/commit/6bd869c0de74a29bb5985a36ab194b32ff29a177) | [270a0f8](https://github.com/kilicerdal/eai-engineering/commit/270a0f8a6d61f4f567f5df989a07597771a40281) | [4fde409](https://github.com/kilicerdal/eai-engineering/commit/4fde40923d4d642b4e623559e370ad553d38eb78) | A fourth card lacked its problem, decision, evidence and limitation. The earlier test also expected only three cards. |
| NAV-2 · Reach the home link on a slow desktop page | [291bc34](https://github.com/kilicerdal/eai-engineering/commit/291bc3414fceaf78e1944f6e39a080f8dd53b1a8) | [fc4c4a9](https://github.com/kilicerdal/eai-engineering/commit/fc4c4a969add4d61926861b7d3b849e8a94fde92) | [430f930](https://github.com/kilicerdal/eai-engineering/commit/430f930c846be7fdd72bb4d777a0b1a39a7dae4c) | An immediate visibility test selected the hidden phone toggle on a 1,440-pixel desktop. The revised helper waits for navigation. |
| LINK-3 · Choose a result link when another link has the same destination | [ced5cfb](https://github.com/kilicerdal/eai-engineering/commit/ced5cfb66a0f52804ed8e78e431a13f9d3fe5646) | [7c684c2](https://github.com/kilicerdal/eai-engineering/commit/7c684c2197f4314018176857e2599d54db820ec4) | [5f6faa0](https://github.com/kilicerdal/eai-engineering/commit/5f6faa0927db65f995a65b433f0254e978fa2b29) | The broad selector matched two elements. The revised locator scoped both journeys to the case actions. |

**Result.** The original versions reproduced three failures. All three repairs and three unrelated controls passed. That gives zero false approvals among three failing cases, zero false rejections among six passing cases and zero unresolved results. The nine observations share one codebase. The last two bugs affect test automation itself.

The [protocol](../evaluation/v10/history/protocol.json) identifies each requirement, full commit ID, expected result, source path, inclusive line range, full file digest and excerpt digest. These inputs were fixed before the focused execution. The cases were selected with knowledge of their fixes. The archive contains the original TypeScript excerpts under their project license and [fresh execution observations](../evaluation/v10/history/observed.json). The original hosted run logs are unavailable. The recorded outcomes refer to this local replay only.

The [harness](../assurance/history/browser.cjs) compiles only the pinned excerpts. Each gets a fresh Chromium page with HTTP blocked. The four-card fixture evaluates the original story data and assertions against a controlled definition list. The navigation fixture captures the initial desktop visibility before attaching the navigation. The repaired helper uses a retrying Playwright expectation. The results fixture presents both the generic link and the correct link. The harness checks which element was clicked on both routes. All pages are bounded examples. They do not rebuild the complete historical site, its entire test suite or CI environment.

### Confirm provenance against an existing local clone

```sh
.venv/bin/python -m assurance.history source --repo /path/to/eai-engineering
```

The command requires all listed objects locally. It checks that each failing revision is the repair’s first parent, verifies full files and line ranges and confirms that the unrelated changes do not touch the selected source paths relative to their own parent. It never fetches, switches branches or stages files. A shallow clone missing those objects cannot verify the provenance. All nine revisions were checked against an existing local history during development.

## v9.1 · Which commit introduced the extra cent?

The demo builds a real, disposable first-parent history of 100 commits. A payment holds 10,000 cents. After a 6,000-cent credit, the second request asks for 4,001 cents. A tolerance of one cent wrongly permits it. The input files contain both a revision field and a business rule, so merely reporting the first changed line would implicate the wrong field.

| Finding | Observed result |
| --- | --- |
| Passing parent | Revision 72 · `aa498ab1a6b784d804d50c0a1fd0f8dd97c1ba42` |
| First failing commit | Revision 73 · `f8947cbb2fee8ecb4b769a0c90ec17e5b3bdab54` |
| File and line | `rules/refund.json` line 3 · `graceCents` changes from 0 to 1 |
| Forward intervention | Transplanting just the allowance into the passing parent reproduces the failure. |
| Reverse intervention | Restoring just the allowance in the failing version restores the expected outcome. |

The [investigation](../assurance/history/investigation.py) runs each observation twice, checks the end points, bisects and retests the adjacent boundary. A separate audit checks the earlier prefix for hidden failures. This extra work is linear in the prefix length. It avoids naming a later regression when a previously failing version was repaired in the middle. A missing input, inconsistent execution or wrong failure signature returns an unresolved range.

Line attribution uses a two-way intervention on individual replacements or contiguous changed blocks. A unique qualifying change identifies a location for this probe. If attribution is ambiguous, the report retains the confirmed commit and candidate changes without claiming one line. Comparison is bounded to 1,500 lines per input and 16 edits for intervention. Single-file tests do not establish causality across an entire system.

### Export and replay the investigation

```sh
work=$(mktemp -d)
.venv/bin/python -m assurance.history bundle --out "$work/refund.zip"
.venv/bin/python -m zipfile -e "$work/refund.zip" "$work/replay"
.venv/bin/python "$work/replay/replay.py"
```

The deterministic archive includes the two exact inputs, unified diff, revision search, probe definition, a standard-library replay and checksums. The new ZIP path must be unused. The replay checks the file digests before reproducing a pass and a block. Checksums detect changed bytes. They do not authenticate a supplied archive or make executable code trustworthy.

### Investigate another local Git repository

Create a JSON probe outside the repository being studied. For example, a configuration that must keep a stable retry identity can use this rule.

```json
{"kind":"json","path":"config/retry.json","key":"persistentIdentity","expected":true}
```

```sh
.venv/bin/python -m assurance.history investigate \
  --repo /path/to/checkout --good v1.0 --bad v1.1 \
  --probe /path/to/rule.json --out /path/to/new-private-report.zip
```

The Git reader accepts 2–1,000 first-parent revisions and one relative file up to 256,000 bytes per commit, with a total cap of 16 MB on distinct inputs. The chosen file must be present and evaluable. It reads committed blobs directly, so local unstaged changes stay out. A successful investigation exits 0. Invalid arguments exit 2. Uncertainty exits 3 without a bundle. These are diagnostic statuses, distinct from [release enforcement](COMMANDS.md).

For one-file Python, Java or TypeScript checks, a custom probe may declare `{"kind":"python","path":"src/example.ts","signature":"REGRESSION-18"}`. Supply a separately reviewed Python script using `--runner /path/to/check.py`. The script receives a relative path as its only argument in a fresh temporary directory. It should emit exactly `PASS` and exit 0, or emit exactly `REGRESSION-18` and exit 1 for the designated failure. Other exits, build errors, timeouts after five seconds and changing outcomes are unresolved. No package installation is automatic.

A supplied runner is ordinary trusted local code with the operator’s permissions. The temporary directory and reduced environment do not form a security sandbox. The bundle contains the exact selected files, the runner source and the diff. Keep it private and review before sharing. Inspect a custom runner before explicitly passing `--trust-runner` to the replay. Neither the default command nor the browser exercise executes scripts from a repository being inspected.

## v9.7 · Two passing branches, one unsafe merge

The [merge experiment](../assurance/history/merge.py) creates separate wallet and portal branches from one base. Each modifies its own channel configuration. Git merges the files cleanly using a real two-parent commit. Read the four branch receipts in the [report](../evaluation/v10/history/report.json).

| Enabled channel flags | Credits on the same $100 payment | Decision |
| --- | ---: | --- |
| Neither | $0 | Pass |
| Wallet only | $60 | Pass |
| Portal only | $50 | Pass |
| Both, original code | $110 | Block |
| Both, guard installed | $60 and a declined second request | Pass |

The two flags are evaluated in all four combinations, each with and without the write-time guard. The six deployment permutations apply wallet, portal and guard in every order. Each intermediate version gets a fresh synthetic order. Deploying the guard last leaves one exposed stage and $10 excess in each of two alternative plans. The other four plans avoid exposure. A final-state-only check passes all six plans and misses the temporary error. The plans are alternatives, so their excess amounts must not be added as a single incident.

The [Git tests](../tests/test_history_git.py) exercise alternate boundary locations, mixed signatures, malformed evidence, an unbuildable revision, bundle tampering, actual merge parents and deployment ordering. [Historical checks](../tests/test_history_original.py) separately cover missing and reordered records, invalid source pins and the three decision counts.
