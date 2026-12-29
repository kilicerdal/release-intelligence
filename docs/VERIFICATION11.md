# Recheck the release evidence

You can recount the test executions with Python 3.11 or newer, even on a machine without the project dependencies. The [standalone checker](../scripts/check_executions.py) uses only the standard library. It reads the two local records, optionally compares a source archive or recovery receipt, and makes no network requests.

## Recount the published executions

For the v15.0.0 GitHub runs, use the [archived receipts](RELEASE_REVIEW.md#recount-the-hosted-results). The following commands cover the locally verified v16.0.0 package.

From the repository root, run this command against the v16.0.0 verification record.

```sh
python3 -I -S scripts/check_executions.py evaluation/v16.0/executions.json evaluation/v16.0/verification.json
```

From the extracted launch folder, use the copy of the script next to the film. This command also reads the original source ZIP and compares its SHA-256 digest with the archive report.

```sh
python3 -I -S check_executions.py Cases.json Archive-results.json --archive Release-Intelligence-v16.0.0.zip
```

Exit code 0 means the anonymous execution records, recounted totals and inventory fingerprints agree. The checker reports full and quick separately. Every quick test must also appear in full. Add `--json` for machine-readable counts. A missing, changed or malformed record exits with code 1. An invalid command line exits with code 2.

| Inspect | What the checker does |
| --- | --- |
| Individual executions | Rejects duplicate IDs, empty suites and any outcome other than `passed`. Recounts each suite and the overall total. |
| Browser coverage | Requires Chromium, Firefox and WebKit to contain the same test IDs. Checks API-only cases separately and rejects any overlap with the browser IDs. |
| Replaced cases | Rebuilds each inventory fingerprint from the entire ID-to-outcome mapping. Substituting a different test for one passing test changes the fingerprint even when every count stays the same. |
| Source and summary | Matches the exact summary bytes to the case file. Optionally checks the source ZIP with `--archive` or a supplied CI commit ID with `--commit`. |

The checker establishes consistency. It cannot identify the author or show that a claimed test actually ran. Repeating the tests requires the [full verification environment](VERIFY.md). The checker does not replay accessibility scans or count recovery and mutation drills as additional primary suite tests.

### What stays private

The publisher reads checked JUnit reports and writes only stable case IDs, outcomes, fixed suite and browser labels, the format version and the summary fingerprint. Machine names, paths, test titles, arguments, failure messages, timings and logs stay out of this public projection. Keep the original XML private. A hash can reveal that the same test appeared in two runs, and someone who knows a test name may be able to match its ID.

The file format is `ri-execution-cases-1`. Each case ID is the SHA-256 digest of a canonical JSON array containing an empty host field, the suite, class and case name. For Java, the source is the already sanitized report. Playwright groups IDs under project names so a reviewer can compare membership across engines. Each suite fingerprint covers its complete mapping, including these project labels. Canonical JSON uses Python's `json.dumps` with sorted keys, two-space indentation, ASCII escapes, finite numbers and a final newline, encoded as UTF-8. See the [exporter](../scripts/verification_contract.py) and [independent recount tests](../tests/test_executions13.py).

## Run and check

After installing the local tools, run these commands at the project root.

```sh
.venv/bin/python scripts/package_release.py --preview-index
.venv/bin/python -m scripts.review --run
.venv/bin/python -m scripts.review --check
```

The review extracts the ZIP, runs full and quick verification with the installed tools, checks the candidate again and saves the results under `.local/releases/`. Each file begins with the release name.

| Suffix | Purpose |
| --- | --- |
| `-public.md` | A short account of the source, checks, test executions and scope |
| `-public.json` | A machine-readable list of stages, counts, projects and test inventory fingerprints |
| `-cases.json` | Anonymous case IDs and outcomes for full and quick, linked to the exact public JSON |
| `-verification.json` | A private receipt that also locates the underlying run folders |

Keep the two matching directories in `.local/verification/`. The check reopens the evidence and compares it with both the receipt and the public files. To restore missing or altered public files from intact evidence, run `.venv/bin/python -m scripts.review --public`. This command still checks the ZIP, receipt and underlying reports. If those checks fail, investigate the mismatch before repeating the run.

The [launch package](V160.md#before-publication) adds the offline experience, media, checker and independently checkable records to the source ZIP and public results. Building it checks the tracked test inventory and the totals printed in the README against the archived full run.

## How the README stays current

[CI staging](../scripts/ci_evidence.py) validates the original run before writing a public result. The [same check](../scripts/scorecard.py) runs during launch assembly. The exact marked README section must match the recounted executions. Suite totals, test identity fingerprints, browser projects and accessibility counts must match the tracked verification file. A local full run contains recovery. The hosted workflow checks recovery separately and cannot produce the local full receipt.

After intentionally changing the suite, run `sh verify.sh full`. Substitute the new full run directory printed by the runner for `PATH_TO_FULL_RUN` in the following command.

```sh
.venv/bin/python -m scripts.launch_bundle --scorecard PATH_TO_FULL_RUN
```

This refreshes both tracked files under `evaluation/v16.0/`. Review the changes and copy the printed line between the verification markers in the README. [Rebuild the candidate](V160.md#rebuild-the-candidate) before another archive rehearsal.

## What counts as a pass

The [shared verification contract](../scripts/verification_contract.py) lists the required stages for each mode. A missing or unexpected stage, a nonzero exit, an empty suite or a skipped, failed or errored case prevents a passing receipt. The full run includes recovery. Quick runs overlap full coverage and appear separately in the summary.

The checker recounts individual cases and checks reported totals. Playwright must have the same files and case names across Chromium, Firefox and WebKit, plus separate API coverage. For each Java test class, the runner retains hashed class and case identifiers with their outcomes in `java.xml`. It discards JVM properties, paths, timestamps, messages and console output. The checker verifies this minimal format, compares the classes to the source tree and checks the report digest. Changing a case without changing the count still changes the inventory fingerprint.

## Browser coverage and retained reports

The [view inventory](../scripts/verification_views.json) is independent of the browser scripts. Each combination of destination, theme and width must occur exactly once. Replacing a missing view with a duplicate fails even when the total stays the same.

| Surface | Destinations | Widths in pixels | Light and dark checks |
| --- | ---: | --- | ---: |
| Dashboard | 127 | 390, 1360 | 508 |
| Offline tour | 49 | 320, 390, 1360 | 294 |
| Dashboard contrast follow-up | 11 | 390, 1360 | 44 |
| Offline contrast follow-up | 1 | 320, 390, 1360 | 6 |

Each unresolved text contrast finding needs a measured sample for the same destination, theme and width. Every recorded minimum must reach 4.5 to 1. Other unresolved findings, offline requests, page errors and horizontal overflow fail the check. These automated checks cover the listed views and do not establish full accessibility.

The runner records a SHA-256 digest as each report is produced. The [report checker](../scripts/retained_reports.py) reads the saved bytes again before accepting a run. Missing, empty, linked or changed files fail. It also checks what happened in each exercise.

| Exercise | Evidence checked |
| --- | --- |
| Recovery | Debit and retry history, event order, restored snapshot, load outcomes and throughput consistency |
| Mutation testing | The nine distinct Java mutations and their detecting tests, plus a replay of each Python example against the corrected and mutated implementations |
| Scale benchmark | Source fingerprints, control cases, reader counts, sample digests, percentiles and rates |
| Engineering | The seat reservation results, the winning receipt, workload counts, timing summaries and the injected slowdown |

These checks work offline with the installed Python dependencies. They can detect inconsistencies in the saved data. A new run is required to observe the services again.

The local archive summaries omit run identifiers, machine paths, durations, input text and test names. Hosted summaries include the GitHub run ID and attempt so the two jobs can be checked together. Equivalent summaries from the same source and test inventory produce the same bytes. Keep the raw reports and logs private. Fingerprints help detect differences against retained records. They cannot establish who ran the tests or protect against someone rewriting all records together.

## Archive privacy checks

The [archive scanner](../scripts/archive_privacy.py) checks release ZIPs and the prepared CI files, including inner ZIPs even under a different extension. It reads members in memory without extracting them. It rejects unexpected links, ambiguous names, private configuration and diagnostic files, and known account, credential, machine and raw output markers. The shared budget covers four ZIP levels, 32 archives, 4,096 members and 160 MiB of expanded data. Each input archive and each member must fit within 64 MiB.

The scan checks text and printable strings in media. It cannot review pixels, audio, compressed media metadata or every possible encoding of a secret. Review the contents before sharing. See the [nested archive tests](../tests/test_archive_privacy.py) for examples of rejected files and the limited synthetic exceptions.

## Hosted workflow

The [verification job](../.github/workflows/evidence.yml) checks the candidate, source revision, run identity, required stages and retained reports. It publishes `public-summary.md`, `public-summary.json`, `public-cases.json` and `check_executions.py`. The recovery job checks its own checkout and reopens the recovery report before publishing `public-recovery.json`. Both jobs record the exact tested commit, workflow run ID and attempt. The recovery receipt also records the mode, pass flag and report digest.

Download `verification-ATTEMPT` and `recovery-ATTEMPT` from the same run and attempt. Extract the five files into one folder, inspect the checker, and run this command there.

```sh
python3 -I -S check_executions.py public-cases.json public-summary.json --recovery public-recovery.json
```

For an independent comparison with the Actions screen, append `--commit COMMIT --run-id RUN_ID --attempt ATTEMPT` using the full 40-character commit and both decimal identifiers. For a pull request, use the tested head commit. Omitting `--recovery` only recounts the primary suite. Earlier CI summaries without a run and attempt still support recounting but cannot establish a recovery match.

On public `main` the receipt job downloads both artifacts, runs the same comparison against the workflow context and shows the run link only after it passes. If an attempt contains only one successful job, rerun **all jobs** so both artifacts belong to one attempt. Mixing two attempts fails even when both tested the same commit. The digest describes the retained recovery report. Without that private report the public checker can compare the receipt identities and validate the digest format, but cannot reproduce the recovery workload.

Neither default artifact contains the candidate ZIP, raw browser traces, runner XML, log files or full benchmark reports. The [optional synthetic importer exercise](GITHUB_DEMO.md#verify-the-hosted-evidence) requires a repository variable naming one reviewed head on a specific same-repository pull request. Only that exercise adds a rebuilt `release-evidence-ATTEMPT` artifact. The original collection stays private.

For a failed run, `python3 scripts/ci_diagnostics.py RUN_DIRECTORY` prints the known stage and a bounded list of failures when available. It omits assertion text and attachments. See the [contract tests](../tests/test_verification11.py), [report tests](../tests/test_reports12.py) and [CI staging tests](../tests/test_ci_evidence.py) for the rejected inputs.
