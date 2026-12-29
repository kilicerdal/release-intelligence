# Would this project pass its own review?

A green pull request can still leave an important question unanswered. Two updates changed the container image. The existing launcher tests used a stand-in for Docker. A passing launcher test could not show whether the new runtime built.

## Replay eight dependency proposals

After [native setup](../README.md#native-setup), run the review locally. It works from the source ZIP without Git history or a GitHub token.

```sh
.venv/bin/python -I scripts/pr_assessment.py replay
.venv/bin/python -I scripts/pr_assessment.py strict
.venv/bin/python -I scripts/pr_assessment.py compare
```

Each linked run recorded 2,871 passing executions on its proposal head. The table shows the **published v15.0.0 policy** from `replay`. The labels describe the scope of the archived evidence. They do not describe current PR state or authorize a merge.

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

## Why one decision changes

The [Dockerfile](../Dockerfile#L8-L9) copies three inputs before installing the runtime dependencies. A change to `package.json`, `package-lock.json` or `requirements.txt` can change the image even if the Dockerfile stays identical. The current policy requires the same build, startup and persistence checks for each of those paths. A documentation-only change still skips Compose.

Run `strict` to apply the new rules to the same records. Only **#6** changes. Its two Node manifests now require image evidence alongside browser checks. Without a hosted startup and restart record, the result moves from REVIEW to BLOCK. This tells us what the evidence cannot establish. It does not establish that the image would fail.

| Policy | Block | Review | Tested merges in the archive |
| --- | ---: | ---: | ---: |
| Published v15.0.0 | 2 | 6 | 0 |
| Include image dependency inputs | 3 | 5 | 0 |

The `compare` command prints the [paired decisions](../evaluation/policy-comparison.json). The [regression checks](../scripts/check_release_infra.py) reproduce the file, test each dependency path and require exactly one changed decision. No proposal is rebuilt during this replay.

## Check the proposed merge

The [evidence workflow](../.github/workflows/evidence.yml) keeps the original [exact-head evidence and recovery](VERIFICATION11.md#hosted-workflow) for imports. On pull requests, the additional **merged-result** job runs the CI suite on the event's merge commit with read-only repository access. It checks that the base and proposal head are the two ordered parents, compares the base with the tested merge, and treats a rename as both removal and addition. It accepts 1–200 changed paths.

The [assessment](../scripts/pr_assessment.py) checks the execution inventory, run and attempt. It maps changed files to named verification stages and selected individual cases, including the same tour exercise in three browsers. Changes to the container or its startup checks also require a [Compose rehearsal](../scripts/compose_review.py). The production entry point starts the dashboard and PostgreSQL in a disposable project. Both boots must serve the correct revision, application pages and valid assessment. The second boot must also recover the previous assessment. The check inspects the production build output, Node and Python dependencies inside the running service. The job publishes no image or additional raw evidence. Its summary includes the three commits, policy results, uncovered file count and missing checks. Unmapped changes and missing evidence fail the job.

The adapter presents observed signals to the [existing intake engine](../assurance/intake/evidence.py). The signals never increase the test count. The workflow runs on the PR revision, so review changes to the workflow and its policy before relying on this result. If the base or head moves, obtain evidence for the new comparison.

### Diagnose a failed review

The [stage runner](../scripts/release_stages.py) separates dependency installation from application checks. The setup job installs the browser system libraries and browser binaries in separate steps. A stalled system package download gets four minutes per attempt. A download that times out or reports a recognized transport error can retry once after five seconds, within the total setup budget of 15 minutes. Recovery setup has four minutes. Launch checks have 15 minutes overall and three minutes per stage. Tests and policy checks never automatically retry.

The installation and launch summaries list each stage, attempt, outcome and elapsed time for the checked commit and workflow attempt. On failure, `verify` and `recovery` retain a structured diagnostic for three days. Check its `class` and `stage` first. For example, a timeout installing `browser-libraries` points to infrastructure. A Playwright assertion points to a test failure that still needs investigation. A failed dependency installation cannot count as a test execution.

In the verification and recovery jobs, a receipt failure means the tests passed but preparing their evidence failed. Delivery diagnostics distinguish demo uploads, result uploads and summary writes. If the artifact service itself is unavailable, the job log still carries a short diagnostic without private test output.

On GitHub, open the **merged-result** job summary. It identifies the proposed merge commit and the failing phase, covering setup, test execution, evidence validation or policy assessment. For a failed test run, the [diagnostic reader](../scripts/ci_diagnostics.py) reports the stage, available counts and up to 50 case outcomes. A browser failure can include the engine, a category and a verified source location. Test names, messages, screenshots, traces and runner paths stay private. This job uploads no artifacts. A policy rejection can follow a passing test run, so check the affected rules and missing checks in the assessment summary.

During a [local ZIP rehearsal](../scripts/review.py), a failed verification writes a separate private JSON file under `.local/review-failures/` before the temporary checkout disappears. The terminal prints its path. Match the source ZIP digest and run mode, then inspect the failure details. If the run stopped early or its reports were ambiguous, the record marks details unavailable. A failed run cannot issue a passing receipt. Rerun verification after fixing the cause. Keep the diagnostic directory outside the release.

On a successful ZIP rehearsal the full run retains `launch-stages.json` beside its suite records. The review command checks the ZIP digest, stage order and outcomes again before packaging. Run `sh scripts/verify_launch.sh` for a standalone local check. Its latest private summary appears in `.local/launch-stages.json`. Launch controls stay separate from the historical case totals.

## Use the reusable action

**Breaking change in v16.0.0.** The [migration guide](../examples/consumer/README.md#adapt-the-workflow) shows how to replace the single Action call with a fresh JUnit destination, the runner’s original outcome and a complete base-branch inventory. Callers pinned to v15.0.0 keep the interface below.

[Run the basket example](../examples/consumer/README.md) to inspect a failed tax calculation and its repair. Eight local test merges exercise the [composite Action](../action.yml), including [adding, renaming and retiring a test](../examples/consumer/README.md#change-the-suite-safely) with a separate plan already accepted on the base. A proposal cannot approve its own test IDs.

### Published v15.0.0 Action

The [published Action](https://github.com/kilicerdal/release-intelligence/blob/6c38f97a14da7ba77254427e521d0b742e02783b/action.yml) accepts a base policy and a workspace-relative report. It does not receive the runner outcome or enforce a separate inventory. This example makes a new directory and runs the reviewer only after a successful test step.

Copy [basket.py](../examples/consumer/basket.py), [checks.py](../examples/consumer/checks.py) and [policy.json](../examples/consumer/policy.json) to the root of a disposable consumer repository. Set the policy’s `repo` to the consumer’s exact owner and name. Commit the policy on the base branch with this workflow in `.github/workflows/tests.yml` before opening a pull request that changes `basket.py`.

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
      - name: Generate fresh JUnit
        id: tests
        shell: bash
        run: |
          set -eu
          report="$(mktemp -d ri-tests-XXXXXXXX)/result.xml"
          python3 -B checks.py "$report"
          echo "report=$report" >> "$GITHUB_OUTPUT"
      - uses: kilicerdal/release-intelligence@6c38f97a14da7ba77254427e521d0b742e02783b
        if: success() && steps.tests.outcome == 'success'
        with:
          policy: policy.json
          junit: ${{ steps.tests.outputs.report }}
```

Keep the default PR merge checkout and both parents. A changed working copy of the policy cannot replace the base policy. Include an exact path or a directory ending in `/` for every affected file. Both interfaces accept UTF-8 JUnit reports up to 256,000 bytes with 1–500 unique `classname::name` identities and accurate suite counters.

The [two-phase workflow](../examples/consumer/workflow.yml) retains `decision`, `tested`, `blockers`, `policy_sha256` and, for valid XML, `report_sha256`. It adds `junit` on preparation and `runner`, `report`, `suite_sha256`, `transition` and `plan_sha256` on review. Keep a failed test step red. A passing report cannot prove who ran the tests or authorize deployment.

## Check the deployed site

After the [manual publication checks](LAUNCH.md#publication-inputs), a separate read-only [Pages job](../.github/workflows/pages.yml) runs only after deployment. It accepts the exact HTTPS GitHub Pages project address. Custom domains require a separately reviewed address policy. The [browser check](../scripts/pages_smoke.cjs) refuses redirects and unexpected requests. It verifies the decoded HTML digest on all five document loads. Chromium completes five decisions, corrects one and reloads the challenge. It checks the saved JSON for the original and corrected answers, the synthetic note, all five evidence links and both scores. It then reproduces the missing $25, checks the $950 simulator report and verifies the PDF control after a separate reload. Finally, it follows the tour, engineering portfolio, payment replay, AI comparison and PR #9 review links from the home screen. It opens the PR #9 address from a blank page and reloads it. The [separate local command](V160.md#after-a-pages-deployment) repeats this check before changing the README shortcut.

The initial check has up to three retries after 5, 15 and 30 seconds. Persistent mismatches fail the workflow. The deployment has already occurred at this point. Investigate before announcing the release. No automatic rollback runs.

## Rehearse locally

These checks use disposable Git repositories and a browser with intercepted responses. The test reads the shell step directly from the Action and installs its five dependencies in fresh environments using temporary wheels made from the installed packages. It verifies the installation records, results and cleanup with package indexes disabled. It cannot confirm package availability on a future hosted runner.

```sh
.venv/bin/python -I scripts/verification15_checks.py
node --test scripts/pages_smoke.test.cjs
```
