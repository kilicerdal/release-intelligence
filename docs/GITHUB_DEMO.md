# Rehearse a pull request review

This optional two-branch exercise is separate from [verification of the main branch](https://github.com/kilicerdal/release-intelligence/actions/workflows/evidence.yml). The demonstration follows a single change to a fictional payment service. The importer reads an existing pull request and its matching workflow. It cannot open a PR, approve a change or deploy a release.

[Importer](../github_import.py) · [Release evidence workflow](../.github/workflows/evidence.yml) · [Offline fixtures](../tests/test_github_demo.py) · [Evidence contract](EVIDENCE.md)

## Free local rehearsal

After [installing the project](../README.md), run this command from the root.

```sh
.venv/bin/python -m pytest -q tests/test_github_demo.py
```

The fixtures exercise the importer through simulated read responses. The positive case accepts the exact candidate and baseline. Negative cases change the repository identity, branch, revision, workflow or attempt. Some keep both commit hashes fixed and rename a branch only after the download. A baseline that already contains the candidate, a draft PR or a diagnostic bundle also stops the import. This exercise needs no remote, credentials, server or model. It uses a small synthetic archive to test provenance.

For the full local integration, run `sh verify.sh full` with the [verification dependencies](../README.md). It collects a fresh test bundle in an isolated checkout. The [artifact tests](../tests/test_artifacts.py) wrap that bundle in simulated GitHub responses, check invalid archives and store imported assessments in a disposable database. A failed workflow must prevent a green assessment. These local results cover application behavior. They cannot establish how a hosted runner packaged its artifact.

The [Northstar reader](../github_import.py) and [mapped importer](../assurance/intake/github.py) read the pull request and workflow before and after retrieving the artifact. Both sides must name the expected repository explicitly. An absent, null, empty or foreign identity ends the import. The workflow must tie the same PR number, branch names and commits to the completed run. Owner and repository comparisons ignore capitalization. Branch names are case sensitive. If the branches, revisions, changed-file count, run attempt or conclusion differ between reads, start again with fresh evidence.

## Why the demo uses two branches

The proposed main branch already contains the candidate. Opening a normal feature PR against that branch would use the wrong starting point for this particular comparison. Prepare a dedicated pair in the same repository.

| Branch | Content of `bank/settlement.py` | Role |
| --- | --- | --- |
| `ri-demo/baseline` | [Previous provider](../demo/settlement.before) | PR base, stable payment key |
| `ri-demo/retry` | [Candidate provider](../bank/settlement.py) | PR head, key changes on every attempt |

**Optional hosted exercise, after publication approval.** Review the repository’s Actions and storage settings first. The local rehearsal above covers the free path. Use only this fictional repository and synthetic evidence. Keep credentials, real logs, private trace files and reviewer records out of the demonstration.

Once a reviewed `main` commit exists, the following local recipe creates two new commits in a separate worktree. It requires unused branch names and a new sibling directory. The baseline is only a comparison fixture. Run the application and verification from the candidate.

```sh
(
  set -eu
  start=$(git rev-parse --verify 'main^{commit}')
  git worktree add -b ri-demo/baseline ../ri-pr-rehearsal "$start"
  cd ../ri-pr-rehearsal
  cp demo/settlement.before bank/settlement.py
  git add -- bank/settlement.py
  git commit -m "Prepare the stable settlement comparison"
  git switch -c ri-demo/retry
  git restore --source="$start" --worktree -- bank/settlement.py
  git add -- bank/settlement.py
  git commit -m "Demonstrate the retry coverage gap"
  test "$(git diff --name-only ri-demo/baseline HEAD)" = bank/settlement.py
  git diff --exit-code "$start" HEAD
  git diff ri-demo/baseline HEAD -- bank/settlement.py
  git rev-parse ri-demo/baseline HEAD
)
```

The candidate tree must match the starting main tree. The final two hashes identify the new base and head commits. Keep main unchanged throughout this demonstration.

## Verify the hosted evidence

**The importer exercise is off by default.** A normal run publishes anonymous test records, a checker and a [matching recovery receipt](VERIFICATION11.md#hosted-workflow). It keeps the collected ZIP, console output, raw traces and runner XML private. The optional artifact contains the fictional change, requirements and test sources, nine reconstructed case records, normalized call sequences, the settlement screenshot and run identifiers. It preserves the existing import format with fixed notices in place of logs and browser recordings. This projection cannot replay a browser session.

1. After approval to publish the demo branches, publish both to the same repository. Confirm the candidate tree matches reviewed main and the only changed file against the demo baseline is `bank/settlement.py`. Set the Actions repository variable `RI_DEMO_EVIDENCE_HEAD` to the exact 40-character lowercase SHA of that reviewed **head**. Open a non-draft PR from `ri-demo/retry` into `ri-demo/baseline`. Keep it open during review. A fork, unrelated branch, additional changed file or different head disables the export.
2. Select the **Release evidence** run triggered by that PR. Confirm the workflow path is `.github/workflows/evidence.yml`, the event is `pull_request` and the run checked out the recorded PR head. A main push or manual run can verify a build but cannot satisfy the import contract.
3. Wait for completion and remove the repository variable, even if the run failed. Record the PR number, base and head hashes, run ID, attempt and conclusion. Check for one unexpired `release-evidence-ATTEMPT` artifact containing `evidence.zip`. Its requested retention is one day. The verification summary and recovery files are separate artifacts. Import promptly while the evidence is fresh.
4. Use a clean checkout of the candidate, with the project installed, the local demo running and the GitHub CLI authenticated for read access. In a second terminal, substitute the repository name, PR number and workflow **run ID** below. Do not use the attempt number in place of the run ID.

```sh
.venv/bin/python github_import.py OWNER/REPOSITORY PR_NUMBER WORKFLOW_RUN_ID
```

The command makes read requests to GitHub and writes a **local** review snapshot. Open the printed analysis ID at `http://127.0.0.1:3000/?run=ANALYSIS_ID` on the default port. Compare the displayed PR and workflow with the recorded identifiers. In the evidence view inspect `pull.json`, `workflow.json`, `artifact.json` and `run.json`. The tested commit and the head must agree. Check that `run.json` marks the projection as `normalized-synthetic-calls-1`. Verify the archive digest, attempt and candidate test results.

For a successful, fresh run the nine candidate checks should pass. **SET-104 remains uncovered and the assessment should say Needs review.** The separate failing timeout diagnostic stays outside the candidate archive. A reviewer can record a local decision. Reopening or refreshing this page never submits a GitHub approval.

If the head, base, draft status or PR state changes, run `.venv/bin/python github_import.py OWNER/REPOSITORY PR_NUMBER` to refresh the local target without importing a bundle. Obtain a fresh matching PR run before making a decision on a changed revision. Keep the PR URL, run URL, commit identifiers, artifact digest and observed verdict with the verification record. Report hosted success only after that round trip passes.
