# Verify Release Intelligence

Run these commands from the repository root after [installing the project](../README.md). No running services, AI accounts, model calls or purchased API credits are needed. Package installation and an uncached Maven build need access to public package registries.

| Command | What runs | What stays out |
| --- | --- | --- |
| `sh verify.sh quick` or `sh verify.sh` | Python lint, formatting and dependency checks, Prettier, Next.js route generation, TypeScript, bank, evidence-lab, signal and contract regression tests, tour parity, offline build comparison, arena and AI trial replay, public PR metadata, release signals, independent cases and saved benchmarks | PostgreSQL, production build, browsers, Java, mutation testing, MCP transport, Redis and recovery |
| `sh verify.sh browsers` | Production build, private database, seeded demo, [Chromium, Firefox and WebKit](BROWSERS.md), API contract checks | Full pytest and Java suites, mutations, axe scans, MCP, Redis and recovery |
| `sh verify.sh full` | All static checks, production build, private database, application, every pytest and Playwright case, Java, mutations, accessibility, MCP, Redis, restore, theatre fault drills, latency measurements, fresh queue scale benchmark and the separate crash workload | Hosted GitHub jobs, new model inference, Docker and hands-on assistive technology testing |
| `sh verify.sh recovery` | Crash, restart, duplicate delivery, migration, restore, retries and three load scenarios in a fresh cluster | Dashboard services and the main verification job |

The full command first runs [the additional launch checks](LAUNCH15.md) with `sh scripts/verify_launch.sh`. The hosted workflow invokes them separately before its CI run. The [final review](REVIEW15.md) covers the additional browser exercises, focused tests and the separate real Compose restart. These stay outside the 61-stage execution count. A failure stops verification.

## Prerequisites

Use an ordinary non-root account on macOS or Linux. Quick mode uses Git, the project Python environment and installed Node dependencies. Browser and full modes use the Chromium headless shell, Firefox, WebKit, PostgreSQL tools and curl. Full mode also requires Java 17 or newer, Maven, Redis (`redis-server`) and Git. Have `initdb`, `pg_ctl`, `pg_dump` and `pg_restore` on the PATH. The separate recovery mode uses Python and PostgreSQL. The Java example targets release 17 and the workflow selects JDK 21. Maven uses its own ignored project cache.

After `npm ci`, install the three browser engines and the separate MCP environment once for full mode.

```sh
npx playwright install chromium firefox webkit --only-shell
.venv/bin/python -m venv .local/bridge
.local/bridge/bin/pip install -r requirements-mcp.txt
sh verify.sh full
```

The [verification runner](../scripts/verify.py) stages source and test data under a private temporary directory. It reuses installed dependencies, clears inherited database and review settings, and builds outside your checkout. Full verification starts PostgreSQL on a private Unix socket, uses separate loopback ports for Next.js and FastAPI, checks the production app and API through the same proxy a user sees, then seeds the disposable database. Existing demo services and decisions stay in place. Practice writes are enabled only in the temporary environment.

## Current v16.0.0 checks

The [v16.0.0 guide](V160.md) covers the release checks, the two-phase Action and the PR #9 case study. The local tests exercise missing and changing repository information, workflow receipts and deployment preconditions without publishing a site. The browser tests open the evidence for each decision in the workshop and return to the same draft. The [integrity dashboard](INTEGRITY144.md) runs synthetic controls through the same validation functions as intake. The [new 120-receipt study](AI144.md) uses recorded replies. Verification rebuilds the scores without sending any prompts. The [workshop](WORKSHOP144.md) covers storage failure, reset confirmation, export and print styling. The kit includes the original v15.0.0 film and payment brief alongside the new publication case study.

The [connected Java experiment](REGRESSION129.md) is part of full verification and CI. Thirty Maven builds cover three projects. Ten reproduce the loan and rebate investigations, six remove their assertions and fourteen cross-check the [parcel price](JAVA14.md). Each failure must match its specified test and values on the changed revision. See [what runs live](ENGINEERING129.md) and [how the published totals are checked](V160.md#rebuild-the-candidate). To replay the Java case separately after the Maven cache is ready, run `.venv/bin/python -m scripts.regression129 --verify --offline`.

Verify the [sample review](RECEIPTS124.md) with Python alone. Use the project environment to replay the [blind AI study](AI124.md). Both commands work offline.

```sh
python3 -m scripts.check_review evaluation/v12.4/review.json
python3 -m scripts.check_review evaluation/v12.6/postgres.json
.venv/bin/python -m scripts.regression129 --check
.venv/bin/python -m scripts.calibration14
.venv/bin/python -m scripts.blind144
.venv/bin/python -m assurance.blindfirst verify
```

Use `python3 scripts/doctor.py` to see missing quick prerequisites even before creating the virtual environment. Use `./ri doctor --full` after installation. If a running demo already occupies your ports, use `./ri doctor --full --isolated` for a disposable test run. This command checks available tooling, package versions and browser installation markers without starting services. Passing it does not prove that the services can run.

Quick and full verification compare each of the 400 synthetic benchmark records, replay the [independent amount study](AI11.md) and [shared-error study](AI12.md) offline and exercise the [revision-bound import](PROJECT10.md). Full mode adds all 15 decision states, deep-path restart coverage, three live controls, export failures, filtered project selections, Java outcome inventories and accessibility scans.

The [fresh installation check](V160.md#before-publication) uses a disposable checkout and home directory, a new virtual environment, disabled pip caching and an empty npm cache. It requires public package access. It starts with all execute bits removed, restores the owner permission on `ri`, runs `./ri doctor --check --isolated`, quick verification and the production build. It reuses neither node_modules nor the project Python environment. The separate [release rehearsal](VERIFICATION11.md) reuses installed tools for the full and quick suites and binds both to the exact ZIP.

The [clone rehearsal](V160.md#rehearse-a-new-clone) creates a temporary local repository and a separate clone. It verifies the staged bytes and modes in that clone before running the application checks. It leaves the current branch, index and remotes alone.

## Additional v10 checks

Quick and full runs need Git 2.38 or newer. Both modes replay the [history](HISTORY10.md), [systems](SYSTEMS10.md), [test quality](SUITES10.md), [AI](AI10.md) and [case benchmarks](V10.md). A registered model study is verified without invoking Ollama. Full mode reruns the historical Chromium checks, Java revision comparisons, PostgreSQL migrations, service interruption experiments, native tests and timing workload. It also checks the six investigation views in both themes.

Use the [exact archive procedure](VERIFICATION11.md) to bind the full and quick results to the same ZIP. Counts overlap. The source receipt excludes separate Docker, Gradle, VS Code and interactive model checks.

## Earlier v8.4 checks

Quick and full modes cover shared posting defects, release policy properties, [archived gate comparison](../scripts/replay_gap.py), template qualification and the held-out model study. Full mode also runs the [independent library project](../examples/library/README.md) offline after the main Maven build populates its cache.

## Earlier v8 checks

Quick and full modes replay the [local AI evidence](ADVICE.md), [paired rollout](V8.md) and two additional installed-package inventories. Full mode also runs the [Maven interoperability study](INTEROP.md) from the staged directory against temporary PostgreSQL and Chromium. Gradle comparison and the VS Code host test are separate so that the standard suite can run without those installations. Use the instructions in the interoperability guide to repeat both.

## Replay the evidence

The quick and full commands already include these offline replays. Run them separately to investigate an unexpected result.

```sh
.venv/bin/python -m assurance.adjudication verify
.venv/bin/python -m assurance.blind verify
.venv/bin/python -m assurance.advice verify
.venv/bin/python -m assurance.rollout verify
.venv/bin/python -m assurance.showcase verify
.venv/bin/python -m assurance.ledger verify
.venv/bin/python -m assurance.intake verify
.venv/bin/python -m assurance.research verify
.venv/bin/python -m assurance.research sweep
.venv/bin/python -m assurance.reviewer_study verify
.venv/bin/python -m assurance.public_review verify
.venv/bin/python -m assurance.signals verify
.venv/bin/python -m scripts.independent verify
.venv/bin/python -m assurance.contract_study verify
.venv/bin/python -m assurance.adversarial verify
.venv/bin/python -m scripts.trials verify
.venv/bin/python -m assurance.benchmarks verify
```

The [Dispatch replay](CONTRACT_STUDY.md) verifies 48 new comparisons and eight review controls against sealed inputs. The [paired AI replay](ADVERSARIAL.md) checks archived local responses against executable evidence. Neither replay starts a model or needs a network connection.

The [contract replay](INDEPENDENT.md) requires both the historical 84 false alarms and the corrected result of 102 direct breaks and 84 compatible changes. The AI replay preserves an [invalid model response](TRIALS.md). The [fresh queue measurement](BENCHMARKS.md) is stored in the private run directory as `benchmarks.json`. Compare the input sizes and returned results before comparing timing.

## Read the result

The terminal prints a private directory under `.local/verification/`. Start with `summary.json`. It records the mode, pass status, timings, command exit codes and test counts. Each stage has a separate log. A failed stage stops the run. Inspect the reported stage before rerunning. A missing suite, unexpected skip, failing assertion, surviving required mutant or inconsistent restore blocks a successful full run.

- The original candidate has nine checks. The separate timeout diagnostic must fail on the named missing $25 assertion. This expected failure is validated during seeding and never counted as a candidate check.
- The Java importer selects four mapped settlement assertions from the full Java suite. A separate compatibility matrix and validator tests contribute to the Java suite total. Check `java.log` for the breakdown.
- `mutations.xml` and `mutations.json` are from the current run. The Java gate checks at least nine mutations of the legacy receipt validator and a 100% kill threshold. The Python gate requires a failing witness and a passing control for each of six seeded variants.
- `recovery.json` describes a new disposable drill. The runner also compares a fresh dump and restore of the application database, including artifact integrity and the review index. These tests exercise bounded synthetic workloads.
- Review the accessibility and contrast JSON files, especially incomplete automated checks. The [keyboard and screen-reader walkthrough](ACCESSIBILITY.md) is a separate check.
- The reports, traces and raw logs stay local. They can include machine details. Keep them out of commits.

## Repeat one stage

Use `sh scripts/java.sh` with a local API to store a new Java review or `.venv/bin/python -m assurance.runner parcel` to store a new Parcel review. Both commands intentionally modify the selected demo history. They allocate a fresh directory per attempt, check report timestamps and preserve a failing test runner’s exit code. A failed assertion with consistent proof remains visible. An interrupted, stale, malformed or missing report produces an incomplete assessment. A forced machine or process shutdown can prevent a final report from being recorded.

Use `sh scripts/mutations.sh` for a fresh Java mutation run. The command prints its report location. To run the Python mutation gate directly, create `.local` first and run `.venv/bin/python -m assurance.gates mutations .local/mutations.json`.

## GitHub workflow

The [engineering lab](ENGINEERING.md) writes a fresh `engineering.json` in the verification directory. Each run uses a new PostgreSQL cluster. The hosted job verifies this file and keeps it private. Run `npm run demo:build` after changing the [portable tour](STUDIO.md). The verification runner compares its bytes with a fresh local build.

The [workflow](../.github/workflows/evidence.yml) targets pushes to main, pull requests and manual dispatch. The main job uses `sh verify.sh ci`, which runs the full sequence except the separate recovery workload. A second job runs `sh verify.sh recovery` independently. Only the [optional synthetic PR exercise](GITHUB_DEMO.md#verify-the-hosted-evidence) exports a rebuilt importer ZIP. The original candidate archive stays private. Workflow configuration alone does not establish a hosted result.

### Diagnosing a failed run

After a verification or recovery failure the job requests three days of retention for a single `failure-diagnostics.json` artifact. The [diagnostic exporter](../scripts/ci_diagnostics.py) emits the failed stage, process exit and suite counts when available. Python and Playwright reports can include up to 50 failed, errored or skipped cases, with the case position in its suite, a category, a matching source file and a line number. Browser projects are limited to Chromium, Firefox, WebKit and API checks. Unknown values are withheld. A setup failure without a usable report yields an unavailable status.

Test titles, raw XML, assertion messages, captured values, host paths, screenshots, traces and console output are excluded from this artifact. Hosted verification suppresses the raw log excerpts printed by local checks. The full reports remain in the private run directory on the machine executing the tests. Successful jobs default to [four anonymous verification files and a separate recovery receipt tied to the same commit, workflow run and attempt](VERIFICATION11.md#hosted-workflow).

For a local failure, substitute the timestamp printed by the verification runner.

```sh
.venv/bin/python scripts/ci_diagnostics.py .local/verification/RUN_TIMESTAMP
```

### Match the review package to Git

Run the [packaging checks](../scripts/package_release.py) in a Git checkout on macOS or Linux. Use `--check` to inspect the current files without creating a ZIP. Before the first commit, rehearse staging without changing the real Git index or object store.

```sh
.venv/bin/python scripts/package_release.py --preview-index
archive=.local/releases/Release-Intelligence-v16.0.0.zip
.venv/bin/python scripts/package_release.py --preview-index --verify "$archive"
```

Run `.venv/bin/python -m scripts.release_assets --check` after [assembling the download set](V160.md#before-publication). It checks the notes against the files a visitor receives, opens the extracted demo and compares its downloadable brief byte for byte. The PDF checks compare each link with recorded destinations. External site availability requires a separate live check.

The [publication audit](PUBLICATION.md) explains the additional checks on private files, embedded notices, credentials and historical evidence.

The preview uses a temporary index and object directory. It checks the staged blobs against the working files, including file names, content and executable bits. The ZIP contains the same files plus a generated `SHA256SUMS` manifest. The adjacent `.zip.sha256` file records the archive checksum. Verification checks that file when present. Keep the reviewed archive and checksum together. Run the full suite from a clean extraction before publication.

Once the intended files have actually been staged, compare them to the **same reviewed ZIP** without regenerating it.

```sh
.venv/bin/python scripts/package_release.py --staged --verify "$archive"
```

This reads the current index or the one supplied through `GIT_INDEX_FILE`. A missing file, extra file, unstaged edit, changed mode, symlink, unmerged entry or altered manifest prevents a match. An intentional change needs a new review package. The hosted job runs `--staged --check` to compare Git blobs to its checkout. Only the local `--staged --verify` step compares the actual staged files to the privately reviewed package.
