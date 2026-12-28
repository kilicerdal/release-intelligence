# What two successful jobs can prove

**Insufficient evidence.** A public pull request added 70 lines to a browser test. The workflow recorded a successful browser test step. Did that step execute the new assertions against the exact revision under review? The [saved GitHub response fields](../evaluation/public/pr41.json) leave both questions open.

## Follow the record

The snapshot covers [Agent Reliability Lab PR #41](https://github.com/kilicerdal/agent-reliability-lab/pull/41), “Show all eight recovery scenarios in the evidence viewer.” It records a different repository from Release Intelligence. The PR merged on December 26, 2026. The capture took place on December 27 at 05:09:35 UTC.

Start the [full app](../README.md#try-it-locally) and open [Pull request replay](http://127.0.0.1:3000/source). The page reads the bundled snapshot. External links open GitHub for comparison.

| View | What to check | Recorded observation |
| --- | --- | --- |
| [Changed files](http://127.0.0.1:3000/source#files) | Choose **Test paths only**. | Four files changed, with 259 additions and no deletions. Only [showcase.spec.ts](https://github.com/kilicerdal/agent-reliability-lab/blob/285bcf53a2f693558281190aca29904ab531c485/dashboard/tests/showcase.spec.ts) matched the filename rule. |
| [Workflow jobs](http://127.0.0.1:3000/source#jobs) | Select **native** and filter for `test:browser`. | [Lab verification, attempt 1](https://github.com/kilicerdal/agent-reliability-lab/actions/runs/51920239189/attempts/1) recorded success for [native](https://github.com/kilicerdal/agent-reliability-lab/actions/runs/51920239189/job/160525536867) and [compose](https://github.com/kilicerdal/agent-reliability-lab/actions/runs/51920239189/job/160525537205). |
| [Run identity](http://127.0.0.1:3000/source#identity) | Compare the PR head, run head and association. | The repository, `pull_request` event, branch `codex/recovery-viewer` and [head commit](https://github.com/kilicerdal/agent-reliability-lab/commit/285bcf53a2f693558281190aca29904ab531c485) agree. The run supplied no direct PR links. |

**Matching branch and head** is the association this record supports. The PR head identifies the proposed revision. The tested commit identifies the checkout that produced the test results. A successful checkout step does not reveal whether the job used that head, a merge revision or another tree. A stronger assessment needs the checkout identifier, a report naming the executed checks and evidence connecting their assertions to the changed behavior. The [Northstar importer](GITHUB_DEMO.md) demonstrates a separate, stricter contract for the synthetic payment case.

## Verify offline

From the repository root with the Python dependencies installed, run the [review tool](../assurance/public_review.py) and its [tests](../tests/test_public_review.py). These commands use local files and simulated API responses. They require no GitHub login, server or model.

```sh
.venv/bin/python -m assurance.public_review verify
.venv/bin/python -m pytest -q tests/test_public_review.py
```

Expect two successful jobs, one matching test path, **Matching branch and head** and **Insufficient evidence**. Use **Download JSON** to save a copy from the page. To check that copy, append its path to `verify`.

Verification recomputes the assessment and checks selected identity fields, counts and line totals. It cannot authenticate the file, detect every metadata edit or establish the current state on GitHub. All records in this mode retain **Insufficient evidence**, even when a workflow explicitly links the PR and every job succeeds. A filename match is a search aid. It can miss unconventional test names and include files that contain no tests.

## Optional read-only capture

For a fresh observation, use a GitHub CLI session with read access to public data. The arguments are the exact owner and repository, PR number and workflow **run ID**. The tool reads the attempt number from that run. A new local directory keeps earlier observations intact.

```sh
(
  set -e
  mkdir -p .local
  capture_dir=$(mktemp -d .local/public-review.XXXXXX)
  .venv/bin/python -m assurance.public_review capture \
    kilicerdal/agent-reliability-lab 41 51920239189 \
    --out "$capture_dir/pr41.json"
  .venv/bin/python -m assurance.public_review verify "$capture_dir/pr41.json"
  printf 'Saved %s/pr41.json\n' "$capture_dir"
)
```

The [GitHub client](../github_import.py) uses `gh api` GET requests to github.com. Capture checks public visibility before and after collecting metadata and rereads the PR and run to detect changes. It creates a new local file, refuses to overwrite an existing one and leaves the bundled replay unchanged. Repeated captures have different observation times. A rerun may also change the latest attempt. If a record has disappeared or access changes, the saved copy remains available for offline review.

- **Scope.** Only same-repository public PRs and completed `pull_request` runs qualify. If GitHub supplies direct links, the PR number must be among them. A mismatched branch, head, job attempt or incomplete list stops the capture. The limit is 100 changed files and 100 jobs for the selected attempt, with at least one of each.
- **Data handling.** The snapshot keeps the title, branch, paths, counts, revisions, timestamps, workflow details and job and step labels with their outcomes. The collector discards PR bodies and patches, skips logs and artifacts, and never checks out or executes the remote project. Treat labels as untrusted text and review new snapshots before sharing. The command cannot approve a PR, post a comment, trigger a run or publish a release.
