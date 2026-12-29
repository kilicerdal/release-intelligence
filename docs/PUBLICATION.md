# Publication review · v16.0.0

The [release checklist](V160.md) covers local work. The links and audit below describe v15.0.0.

[Official release](https://github.com/kilicerdal/release-intelligence/releases/tag/v15.0.0) · [Final verification](https://github.com/kilicerdal/release-intelligence/actions/runs/52363411306) · [Live deployment](https://github.com/kilicerdal/release-intelligence/actions/runs/52366404248) · [Publication case study](RELEASE_REVIEW.md)

The published tag and main commit on release day were `6c38f97a14da7ba77254427e521d0b742e02783b`. The original review and its earlier snapshots follow.

[The initial public commit](https://github.com/kilicerdal/release-intelligence/commit/d3739cec2ce9e933fb928155929a952d1212399c) matches the reviewed source archive. The [publication checklist](V160.md#before-publication) describes the exact-archive rehearsal. The [launch guide](LAUNCH.md) keeps a GitHub push, hosted verification and Pages deployment separate.

## What enters the repository

The [packager](../scripts/package_release.py) compares the proposed Git paths, modes and file bytes with a disposable index. It rejects links, unmerged entries, private names and selected credentials. The [additional checks](../scripts/publication.py) cover local account paths, email addresses outside reserved fixtures, browser session state, traces, archives and other generated material. The tests use synthetic markers. Raw runs, local databases, caches, actual diagnostic archives and the release ZIP stay outside the candidate.

The candidate intentionally identifies Erdal Kilic as the author. The [PR snapshot](PUBLIC_REVIEW.md) includes the public repository, branch, run identifiers and commit references. The benchmark packets use synthetic records. The [upstream license](../evaluation/independent/UPSTREAM-LICENSE) accompanies the extracted JSON Schema examples. The historical TypeScript excerpts include the [source license](../evaluation/v10/history/source/LICENSE). The project uses [MIT](../LICENSE). The offline HTML embeds 11 notice files for its bundled libraries and font. The package checks the notice list. The offline build reproduces the HTML from the installed dependencies, including the notice text.

## Current review

The [documentation check](../scripts/documentation.py) verifies relative inline links, local Markdown section links and the three installation recipes in the README. It ignores fenced examples when indexing headings. A separate check compares current rebuild links, ZIP paths and recount commands with the release identifier, even inside shell examples. Historical release notes retain their own instructions. It checks the documented commands against a fixed list. It never executes free-form Markdown. The native installation rehearsal uses an isolated home and cache. The [anonymous recount](VERIFICATION11.md) needs no services or raw test logs.

Use the [review commands](VERIFICATION11.md) for the current candidate. [Historical v8.0 inputs](../evaluation/history/v8.0/README.md) retain their original fingerprints. The [media archive](MEDIA.md) is checked separately. Compare the approved archive against the actual Git index before pushing. An [archived copy](../evaluation/history/v7.0/demo/interactive/index.html) preserves the exact offline artifact measured for v7.

The initial v8 scan reported eight generic credential matches. All eight occur in file fingerprint fields for Python sources. Seven match available source bytes, including both new API modules. The earlier baseline entry for the bank API lacks its historical source, as detailed below. Repeat the scan on the exact release archive. A pattern scan cannot certify that a project contains no sensitive data.

### Dependency inputs for v15.0.0

The eight recorded v13.4 input digests still match. The [parcel POM](../evaluation/v14/java/pom.xml) changes only the Maven group and artifact identifiers from the [rebate POM](../evaluation/v12.11/rebate/pom.xml). Dependency declarations and plugins are identical. The following results describe the earlier lookup.

### Current dependency maintenance

The active Java harness uses Maven Compiler 3.16.0 and Surefire 3.7.0. Its [reviewed build fingerprint](../evaluation/v16.0/suites-pom.json) is checked separately from the [original v10 POM](../evaluation/history/v10/examples/java/pom.xml.txt). The active MCP transport pins `mcp` and `mcp-types` together at 2.4.1; the [original transport lock](../evaluation/history/v4.0/requirements-mcp.txt.txt) remains the input for the historical v4 study. Dependency maintenance does not rerun or rewrite the original model observations. The real transport check exercises the current scoped reads and denials independently.

The [dependency policy](DEPENDENCIES.md) explains the supported runtime lines and the test gates for updates.

### v13.4 dependency review

The [input list and counts](../evaluation/v13.4/dependencies.json) record a point-in-time check of the lockfile with `npm audit --package-lock-only --ignore-scripts --json`. OSV batch queries used only package identifiers and versions. The 72 Python pins came from the two requirements files. Maven resolved 31 distinct test dependencies across the settlement, interoperability, loan and rebate POMs. The output records the classpath of each. Both lookups returned zero advisory matches at check time. Build plugins, system libraries and container layers were outside this review. A lookup does not establish runtime safety.

The [archive check](../scripts/archive_privacy.py) inspects nested ZIPs before source or launch kit publication. It rejects ambiguous paths, unrecognized binary data, diagnostic output and common private markers within bounded expansion limits. It cannot classify every sensitive value. Inspect the final staged files and the exact archive before publishing. The [workflow guide](VERIFICATION11.md#hosted-workflow) explains which results are shared automatically.

## Historical audit results for v7.0

The new model files contain synthetic tasks and unedited local completions. The upstream JUnit example includes normalized test identities without developer names or workstation paths. Participant records, consent responses, real XML uploads and review journals stay private. The sample aliases represent fictional reviewers.


| Check | Local observation | Limit |
| --- | --- | --- |
| Git input rehearsal | Proposed bytes and executable modes matched. All 29 v4.0 inputs, 22 v5.0 fingerprints and 20 v5.1 fingerprints matched, including [archived originals](../evaluation/history/v5.1/README.md). | Repeat on the actual staged snapshot before publication. |
| Gitleaks 8.30.1 | Six generic API-key alerts, each a source fingerprint in an evaluation JSON file. Reviewed below. | Pattern scanning can miss sensitive information. No rule was suppressed. |
| Personal information | The three contact addresses in the original code belong to synthetic tests. No personal contact record was found in the candidate. | The author's public byline and project identity are intentional. |
| Media | Visually inspected the four v7 screenshots and the [new PDF brief](../showcase/Northstar-v7.pdf). Its text extracted in order. The document is marked as tagged. | The older films, original three PDFs and transcripts retain their historical scope. [Accessibility notes](ACCESSIBILITY.md). |
| Dependencies | The [scan record](../evaluation/v5.1/dependencies.json) describes the lock files, Java test classpath and versions. See below. | A point-in-time lookup cannot guarantee future results. |

### Six scanner alerts

The scanner matched keys ending in `api.py` or `access.py` beside 64-character digests. Five values matched bytes available for this review. The [new verification record](../evaluation/v7.0/verification.json) includes the digest of the [trace API](../assurance/showcase_api.py). The two references to [bank/api.py](../bank/api.py) in the [arena](../evaluation/arena/protocol.json) and [benchmark](../evaluation/benchmarks/report.json) match the current source. The [v4.0 record](../evaluation/v4/checks.json) matches its [preserved API source](../evaluation/history/v4.0/assurance/lab/api.py.txt). The [original baseline](../evaluation/baseline.json) contains the digest of [access.py](../access.py) and an older bank API fingerprint. The older bank API entry was classified by its location in the source manifest and format. Its original bytes were unavailable for a fresh comparison.

### Earlier dependency review · v5.1

The v5.1 local npm audit returned zero advisory matches for the package lock. The initial [OSV](https://osv.dev/) queries matched advisories on Jackson Core and Databind 2.20.1 on the **Java test classpath**. One example is [GHSA-3pjw-73gf-8qr5](https://osv.dev/vulnerability/GHSA-3pjw-73gf-8qr5). We updated the [test dependency](../examples/java/pom.xml) to 2.23.1. A second query covering 26 resolved Java test dependencies and 72 distinct Python pins returned no matches. The queries used public package names and versions. They exclude build plugins, the operating system and container base layers. The count of advisory identifiers is distinct from the number of exploitable issues in this project.

## Reproduce the file review

From a checkout with the [prerequisites](VERIFY.md), run the following commands. Gitleaks is a separate local tool. Its nonzero result requires inspection. Keep the redacted report in the temporary directory.

```sh
.venv/bin/python scripts/package_release.py --preview-index
archive=.local/releases/Release-Intelligence-v16.0.0.zip
.venv/bin/python scripts/package_release.py --preview-index --verify "$archive"
review=$(mktemp -d)
unzip -q "$archive" -d "$review"
gitleaks dir --redact=100 --report-format json --report-path "$review/findings.json" "$review/Release-Intelligence-v16.0.0"
```

For a dependency refresh, run `npm audit --json` and submit the current public package coordinates from the [v13.4 inventory](../evaluation/v13.4/dependencies.json) to the [OSV batch endpoint](https://api.osv.dev/v1/querybatch). Regenerate the input list when a lock file or Java classpath changes. The verification suite itself runs offline after dependency installation.

Once a reviewer approves a candidate, compare the [staged files to that same ZIP](VERIFY.md#match-the-review-package-to-git). Changes require a new review. No automatic deployment follows a local check.
