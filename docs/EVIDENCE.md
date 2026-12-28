# Evidence collection and review

## Walk through a run

1. From the [dashboard](http://127.0.0.1:3000), open SET-104 and inspect requirements.json. Its empty test list explains the gap. Open settlement.diff to see the changed provider key.
2. Open Test results, then confirm settlement. Open browser.xml, browser.log, settlement.png or settlement.zip. The screenshot shows $975 after **one successful attempt**. It says nothing about the retry path.
3. Select Evidence to browse all files. Each selected file gets a URL such as `/?run=9#files/settlement.png`. Use the actual run ID from your browser. These links are local to this database.
4. Download a trace and use the command in its preview. Run Playwright from this project so it uses the pinned local installation. Traces can contain source, requests and browser state. Keep them local. The original JUnit attachment paths refer to the temporary runner directory. The file links in the results point to their stored copies.

## Reproduce the collection

For a **live demo**, start PostgreSQL, FastAPI and Next.js as documented in the [README](../README.md). Run `sh scripts/demo.sh` in the project directory to add new evidence to that database. Skip this step if you already started with `--seed`. Six pytest cases and three Chromium journeys feed the candidate assessment. A separate timeout diagnostic reproduces the missing $25. Run `.venv/bin/python analyst.py` separately for an optional local recommendation. The collector and review UI work without Ollama.

For **isolated full verification**, run `sh verify.sh full` from the repository root. The verifier stages a separate source tree, private database and services. It discards inherited database settings and leaves the live demo’s selected run and decisions intact. The shorter `sh verify.sh quick` skips database and browser verification.

By default, startup and imports use the private PostgreSQL socket under `.local/pg` or an [owner-only short socket](OPERATIONS.md#startup-checks-and-recovery) for long checkout paths. The application ignores a generic `DATABASE_URL`. Set `RI_DATABASE_URL` only for a dedicated Release Intelligence database with an explicit host, database and user. Startup can apply schema changes there, and seeding writes synthetic runs.

The collector creates a temporary output directory per invocation. On a successful import, `.local/evidence.zip` holds the latest portable input and PostgreSQL retains separate files for each run. An aborted Northstar collection leaves the last successful bundle in place. The Java and Parcel runners record fresh failed assertions and identify missing, interrupted and incomplete attempts separately. Run data, artifact bytes, hashes and the queue summary commit together.

| Evidence | Contents |
| --- | --- |
| run.json | UTC start and finish, checkout fingerprint, exit codes and optional workflow identifiers |
| requirements.json and settlement.diff | Requirement map and computed before/after diff |
| api.xml and browser.xml | Original JUnit bytes |
| api.log and browser.log | Test command output, stdout followed by stderr |
| account.zip, payment.zip and settlement.zip | Playwright traces for the three separate journeys |
| settlement.png | Browser screenshot after confirmation |
| api-requests.json | Normalized HTTPX observations. Browser request data comes from the Playwright network traces |
| test-sources.json | Source snapshot for reviewing assertion intent and line numbers |
| snapshot.json | Versioned normalized observations, policy mode, version, review scope, delivery and runtime fingerprint |
| assessment.json | Original policy result, impacted and supporting checks, and failures |
| telemetry.json | Local OpenTelemetry spans for the policy evaluation |
| manifest.json | SHA-256 hashes for all other stored files |

Each current Northstar run normally has 17 files. The table describes a local collection. The optional GitHub exercise replaces the raw XML, logs and browser traces as described below. GitHub imports also add PR, workflow, change list and artifact metadata. Java suites record their tested provider, endpoint and suite fingerprint in `provenance.json`. The browser checks the selected file’s hash and size before offering a download.

## How reviews stay tied to evidence

The API verifies the artifact bytes, manifest, normalized inputs and original assessment before displaying a result. A mismatch yields **Insufficient evidence** and blocks new decisions. This includes a changed policy flag, a modified requirement or a different archived verdict. The reviewer must collect another run. Older records without the versioned seal appear as **Legacy** and retain their decision history. The checks detect accidental drift and rely on a trusted database owner.

- **Coverage policy** (`coverage-4`) checks mapped tests and available request sequences. **Assertion policy** (`assertions-4`) binds typed observations to [independent obligations](../assurance/registry.py) for the exact case, scenario, amount, response sequence and payment outcome. Collect fresh evidence after a policy change. A declared-only mismatch stays unresolved until captured observations establish what happened.
- **Revision comparison** marks a risk resolved only with current direct support. A removed requirement appears under *Scope changed*. A return without coverage reopens a previously observed gap. A prior hold remains visible as follow-up while the new revision awaits its own decision.
- **Queue** lists the latest candidate per project, source, repository and PR. The primary list excludes practice PRs. For example, [pending practice reviews](http://127.0.0.1:3000/api/reviews?page=1&size=10&practice=true&filter=Pending) return up to ten results. The response includes the total and page size. The `q` parameter matches PR, project, title, repository, owner, due date or reviewer.
- **Integrity on read** uses a compact index for the queue. A database trigger invalidates the summary when its stored evidence is changed or retired. Selecting a review and submitting a decision each verify the underlying evidence independently. A new run or intervening decision invalidates a stale submission.

## What CI must deliver

The [release evidence workflow](../.github/workflows/evidence.yml) requires a private candidate archive on the runner. A missing file fails the job even if every test passed.

1. The workflow records the requested commit, the checked-out commit and the start of the verification window. The [verifier](../scripts/verify.py) records the SHA-256 of the candidate ZIP immediately after collection, before the main test suites run.
2. The [upload check](../scripts/ci_evidence.py) requires exactly one passing CI run in a clean results directory. Its retained ZIP must match the recorded bytes. The candidate must identify this workflow run, attempt, requested commit, tested commit and application revision. Its timestamps must fall inside this verification window. A diagnostic bundle cannot stand in for the candidate.
3. The same parser used during import checks the archive inventory, source snapshot, JUnit reports, HTTP observations and browser traces. All nine candidate checks must pass with complete evidence. The workflow checks the published test inventory against the actual run, scans the proposed uploads and requires each upload to fail if its files disappear.

**By default,** a successful run uploads the [anonymous verification results and checker](VERIFICATION11.md#hosted-workflow) and a recovery receipt identifying the same commit, workflow run and attempt. The original ZIP and full `summary.json` stay on the runner. Their local digests refer to the original collection.

**For the optional importer exercise,** the publisher builds a new `evidence.zip` from the verified synthetic run. It reconstructs minimal XML, omits runner properties, replaces console output with fixed notices and retains only normalized call data from each browser recording. The archive includes the synthetic settlement screenshot, change, requirements, test sources and workflow identifiers. It identifies this format in `run.json` as `normalized-synthetic-calls-1`. The publisher parses the new ZIP contents again and compares every test, status, duration and call sequence with the original. The importer verifies the digest of the downloaded GitHub artifact that wraps this separate projection.

The nine Northstar checks still leave SET-104 untested, so the candidate still receives **Needs review**. These checks assume a trusted workflow and runner.

## Read an existing GitHub workflow

The optional command uses an authenticated GitHub CLI with read access to the repository, pull requests and Actions. It makes GET requests only. It never pushes, opens a PR, dispatches a workflow or executes downloaded code. Only use trusted Northstar demo repositories. Hosted execution and artifact storage are outside the local free path. See the [GitHub demonstration guide](GITHUB_DEMO.md).

```sh
.venv/bin/python github_import.py OWNER/REPOSITORY PR_NUMBER WORKFLOW_RUN_ID
```

The open, non-draft PR must modify only `bank/settlement.py`. Its base must match `demo/settlement.before` and its head must match the local source. To enable the exercise, use the [reviewed head procedure](GITHUB_DEMO.md#verify-the-hosted-evidence) with `RI_DEMO_EVIDENCE_HEAD` for `ri-demo/retry` into `ri-demo/baseline` in the same repository. Use a completed `pull_request` run of `.github/workflows/evidence.yml` that lists this PR and its matching base and head. The workflow checks out the PR head. Its artifact must be named `release-evidence-ATTEMPT` and contain `evidence.zip`. The workflow requests one day of retention for that artifact. Dispatch runs and expired artifacts are rejected.

The importer checks the GitHub archive digest, internal run and attempt, source fingerprint and report contents, then rechecks the PR revisions and run attempt. A changed base, head or attempt during collection causes rejection. A later push requires a fresh import. Decisions here are local snapshots and cannot approve a PR on GitHub.

The parser rejects unexpected archive names, duplicate entries, archives above 32 MiB compressed or expanded, unexpected test identities, inconsistent counts and contradictory runner exit codes. Errors, skipped checks, missing expected visual evidence and unsuccessful workflows prevent a green assessment. Rejected imports leave the prior snapshot untouched. For larger suites, redesign storage and explicitly version the inventory before expanding these limits.

## Verification scope

The isolated verification includes [CI upload checks](../tests/test_ci_evidence.py), [artifact checks](../tests/test_artifacts.py) and [decision and queue regressions](../tests/test_decisions41.py). The tests use the candidate and diagnostic bundles, the Parcel XML and transaction rollback. They simulate GitHub identities and responses around the real bundle. Browser tests cover source links, reload, download, narrow screens and an altered response. A real matching PR is still needed to validate the integration against GitHub.

GitHub references · [Workflow runs](https://docs.github.com/en/rest/actions/workflow-runs) · [Artifacts](https://docs.github.com/en/rest/actions/artifacts)
