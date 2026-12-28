# Would this project pass its own review?

A green pull request can still leave an important question unanswered. Two updates changed the container image. The existing launcher tests used a stand-in for Docker. A passing launcher test could not show whether the new runtime built.

## Replay eight dependency proposals

After [native setup](../README.md#native-setup), run the review locally. It works from the source ZIP without Git history or a GitHub token.

```sh
.venv/bin/python -I scripts/pr_assessment.py replay
```

Each linked run recorded 2,871 passing executions on its proposal head. This table applies today's evidence requirements to the saved reports. The labels describe the scope of the archived evidence. They do not describe current PR state or authorize a merge.

| Proposal and historical run | What changed | Result from hosted evidence |
| --- | --- | --- |
| [#1](https://github.com/kilicerdal/release-intelligence/pull/1) · [run](https://github.com/kilicerdal/release-intelligence/actions/runs/52318043352) | Node container runtime | BLOCK · image execution missing |
| [#2](https://github.com/kilicerdal/release-intelligence/pull/2) · [run](https://github.com/kilicerdal/release-intelligence/actions/runs/52314313504) | Maven Compiler | REVIEW · merge result missing |
| [#3](https://github.com/kilicerdal/release-intelligence/pull/3) · [run](https://github.com/kilicerdal/release-intelligence/actions/runs/52313520211) | Python container runtime | BLOCK · image execution missing |
| [#4](https://github.com/kilicerdal/release-intelligence/pull/4) · [run](https://github.com/kilicerdal/release-intelligence/actions/runs/52314315989) | Maven Surefire | REVIEW · merge result missing |
| [#5](https://github.com/kilicerdal/release-intelligence/pull/5) · [run](https://github.com/kilicerdal/release-intelligence/actions/runs/52242659484/attempts/2) | Java setup action | REVIEW · merge result missing |
| [#6](https://github.com/kilicerdal/release-intelligence/pull/6) · [run](https://github.com/kilicerdal/release-intelligence/actions/runs/52314172224) | esbuild and regenerated tour | REVIEW · merge result missing |
| [#7](https://github.com/kilicerdal/release-intelligence/pull/7) · [run](https://github.com/kilicerdal/release-intelligence/actions/runs/52316714009) | Checkout action | REVIEW · merge result missing |
| [#8](https://github.com/kilicerdal/release-intelligence/pull/8) · [run](https://github.com/kilicerdal/release-intelligence/actions/runs/52314182005) | MCP client and server | REVIEW · merge result missing |

Separate local Docker rehearsals for #1 and #3 built the images, loaded the dashboard, checked installed dependencies and verified the same database and revision after a restart. Those checks stay separate from the Actions receipts. Both proposals also lack a tested merge in this snapshot.

The [retained comparison](../evaluation/self-review15.json) records the observed base, proposal head, tested SHA, changed paths, workflow run, attempt and original public file digests. The base and paths came from PR metadata and diffs. Each CI receipt binds the tested head, run and attempt. The receipt alone cannot authenticate the path list.

All eight anonymous case inventories matched. The [replay](../scripts/pr_assessment.py) reconstructs each pair of JSON files using the shared [original candidate inventory](../evaluation/launch/candidate-executions.json), checks the two original SHA-256 values and recounts the cases. The [original summary](../evaluation/launch/candidate-verification.json) stays paired with those identities. Two parametrized Python test names include the package version. Moving from the release candidate to the stable package changed those names while preserving the totals. The [current inventory](../evaluation/v15.0/executions.json) comes from its own full verification. Never refresh an old digest to make new results fit. Recounting retained bytes cannot establish authorship or reproduce a missing job.

## Check the proposed merge

The [evidence workflow](../.github/workflows/evidence.yml) keeps the original [exact-head evidence and recovery](VERIFICATION11.md#hosted-workflow) for imports. On pull requests, the additional **merged-result** job runs the CI suite on the event's merge commit with read-only repository access. It checks that the base and proposal head are the two ordered parents, compares the base with the tested merge, and treats a rename as both removal and addition. It accepts 1–200 changed paths.

The [assessment](../scripts/pr_assessment.py) checks the execution inventory, run and attempt. It maps changed files to named verification stages and selected individual cases, including the same tour exercise in three browsers. Changes to the container or its startup checks also require a [Compose rehearsal](../scripts/compose_review.py). The production entry point starts the dashboard and PostgreSQL in a disposable project. Both boots must serve the correct revision, application pages and valid assessment. The second boot must also recover the previous assessment. The check inspects the production build output, Node and Python dependencies inside the running service. The job publishes no image or additional raw evidence. Its summary includes the three commits, policy results, uncovered file count and missing checks. Unmapped changes and missing evidence fail the job.

The adapter presents observed signals to the [existing intake engine](../assurance/intake/evidence.py). The signals never increase the test count. The workflow runs on the PR revision, so review changes to the workflow and its policy before relying on this result. If the base or head moves, obtain evidence for the new comparison.

### Diagnose a failed review

On GitHub, open the **merged-result** job summary. It identifies the proposed merge commit and the failing phase, covering setup, test execution, evidence validation or policy assessment. For a failed test run, the [diagnostic reader](../scripts/ci_diagnostics.py) reports the stage, available counts and up to 50 case outcomes. A browser failure can include the engine, a category and a verified source location. Test names, messages, screenshots, traces and runner paths stay private. This job uploads no artifacts. A policy rejection can follow a passing test run, so check the affected rules and missing checks in the assessment summary.

During a [local ZIP rehearsal](../scripts/review.py), a failed verification writes a separate private JSON file under `.local/review-failures/` before the temporary checkout disappears. The terminal prints its path. Match the source ZIP digest and run mode, then inspect the failure details. If the run stopped early or its reports were ambiguous, the record marks details unavailable. A failed run cannot issue a passing receipt. Rerun verification after fixing the cause. Keep the diagnostic directory outside the release.

## Use the reusable action

The [composite action](../action.yml) is for another project's `pull_request` workflow on a Linux runner. The caller generates the JUnit file. The action reads its JSON mapping directly from the base commit. Commit a reviewed map to the base branch first. Replace the example repository, workflow path and exact test IDs with yours.

```json
{
  "repo": "example/basket",
  "workflow": ".github/workflows/tests.yml",
  "dependencies": [],
  "requirements": [
    {
      "key": "TAX-1",
      "title": "Apply local tax",
      "severity": "Critical",
      "paths": ["tax.py"],
      "tests": ["basket.Price::tax"]
    }
  ]
}
```

Save that map as `policy.json`. In this example the project's test command produces `reports/result.xml`. Choose a reviewed full commit SHA containing the action when it is available on GitHub. Substitute that SHA for `REVIEWED_ACTION_COMMIT`. Use a read-only job without secrets.

```yaml
name: Check the basket
on: pull_request
permissions:
  contents: read
jobs:
  mapped-checks:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v6
        with:
          fetch-depth: 2
          persist-credentials: false
      - uses: actions/setup-python@v6
        with:
          python-version: '3.13'
      - name: Generate JUnit with the project test runner
        run: sh scripts/test.sh
      - uses: kilicerdal/release-intelligence@REVIEWED_ACTION_COMMIT
        id: evidence
        if: success() || failure()
        with:
          policy: policy.json
          junit: reports/result.xml
```

Keep the test step's own failure status. The comparison requires the default PR merge checkout and both parents. A changed working copy of the policy cannot replace the base policy. Supply a regular workspace-relative UTF-8 report of at most 256,000 bytes with 1–500 unique `classname::name` identities and accurate suite counters. Include an exact path or a directory ending in `/` for every affected file.

The action installs five pinned packages in a disposable environment. It emits counts and digests without printing XML, filenames, test names or failure messages. `decision`, `tested`, `blockers`, `policy_sha256` and `report_sha256` are available as step outputs for valid reports.

- **BLOCK** fails for missing mappings, missing required tests, failures, errors or non-passing checks outside the active map.
- **REVIEW** fails for a skipped advisory check or unresolved upstream dependency.
- **MAPPED CHECKS PASSED** means the supplied report satisfied the map. Imported XML cannot prove who ran the tests. Deployment requires a separate decision.

Invalid inputs fail before a decision is emitted. Review the workflow and report-generation step in the consuming repository. A contributor who controls those steps could supply fabricated XML. The action makes no model calls and has no publishing capability.

## Check the deployed site

After the [manual publication checks](LAUNCH.md#publication-inputs), a separate read-only [Pages job](../.github/workflows/pages.yml) runs only after deployment. It accepts the exact HTTPS GitHub Pages project address. Custom domains require a separately reviewed address policy. The [browser check](../scripts/pages_smoke.cjs) refuses redirects and unexpected requests. It verifies the decoded HTML digest on all three document loads. Chromium completes five decisions, corrects one and reloads the challenge. It checks the saved JSON for the original and corrected answers, the synthetic note, all five evidence links and both scores. It then reproduces the missing $25, checks the $950 simulator report and verifies the PDF control after a separate reload. Finally, it follows the tour, engineering portfolio, payment replay and AI comparison links from the home screen.

The initial check has up to three retries after 5, 15 and 30 seconds. Persistent mismatches fail the workflow. The deployment has already occurred at this point. Investigate before announcing the release. No automatic rollback runs.

## Rehearse locally

These checks use disposable Git repositories and a browser with intercepted responses. The test reads the shell step directly from the Action and installs its five dependencies in fresh environments using temporary wheels made from the installed packages. It verifies the installation records, results and cleanup with package indexes disabled. It cannot confirm package availability on a future hosted runner.

```sh
.venv/bin/python -I scripts/verification15_checks.py
node --test scripts/pages_smoke.test.cjs
```
