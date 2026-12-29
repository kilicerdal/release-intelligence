# How I reviewed my own release

**Erdal Kilic · Release Intelligence · PR #9**

[Two-page case study](../app/publication/Release-review.pdf) · [The pull request](https://github.com/kilicerdal/release-intelligence/pull/9) · [Published release](https://github.com/kilicerdal/release-intelligence/releases/tag/v15.0.0)

The first proposed build passed 2,156 Python and 14 Java checks. Then WebKit waited for a warning that never appeared. Should I retry the test or hold the release?

**I held it.** The warning was supposed to tell a reviewer that a required test was missing. If that message could disappear, the review itself needed investigation.

## Try the investigation

Open the [single-file demo](../demo/interactive/index.html) from this checkout in a browser and choose **Review PR #9**. Download the raw file if viewing on GitHub. The direct fragment is `#release-review`. With the [local app](../README.md#try-it-locally), open [the publication review](http://127.0.0.1:3000/publication) on the printed port.

1. Advance from **Failure** to **Release**. The original runs and commits open in separate tabs.
2. Switch from **Original timing** to **Fixed timing** and inspect how many first edits survived.
3. Select a proposal and compare both policies on the same files. Expand the file list to see why the decision changes.
4. Download the case study from the page. The replay and PDF work without an account or network connection.

The [v16.0.0 candidate](V160.md) adds this replay and the new case study. The [official downloads](RELEASE15.md#choose-a-download) preserve the original v15.0.0 build.

## What I learned during publication

| Observation | Decision and evidence |
| --- | --- |
| [First hosted run](https://github.com/kilicerdal/release-intelligence/actions/runs/52349970192) | One of 701 Playwright checks timed out. The [diagnostic](../evaluation/publication/intake.json) identifies [the missing-evidence assertion](https://github.com/kilicerdal/release-intelligence/blob/ea22799009729cde941db331a19606b2c14cac43/e2e/intake.spec.ts#L91). It cannot identify the exact cause. |
| First edit lost in a controlled replay | The intake heading could take focus after the tester selected Repository. [The fix](https://github.com/kilicerdal/release-intelligence/commit/8ff9edc26960392ba44fd0403b6802712ba17e72) focuses the persistent heading during navigation. Eight repeats each in Chromium, Firefox and WebKit passed. |
| A separate WebKit queue timeout occurred locally | The original case passed 30 isolated repeats. The [stronger check](https://github.com/kilicerdal/release-intelligence/commit/158d49e4d873296d56629329c81bc438916fa127) follows keyboard input through the URL, API response and selected review. All 30 repeats passed. The original cause remains unknown. |
| Installation stalled during the final proposal's first attempt | I stopped the stalled installation after 22 minutes. [Attempt 2](https://github.com/kilicerdal/release-intelligence/actions/runs/52354695633/attempts/2) tested the branch and proposed merge on fresh runners. Recovery passed on the same attempt. |
| [Main branch verification](https://github.com/kilicerdal/release-intelligence/actions/runs/52363411306) | Commit [6c38f97](https://github.com/kilicerdal/release-intelligence/commit/6c38f97a14da7ba77254427e521d0b742e02783b) passed 2,871 executions with no failures or skips. Recovery matched the same commit, run and attempt. The 1,220 staged files matched the release ZIP. |
| [Preview](https://github.com/kilicerdal/release-intelligence/actions/runs/52363493199) and [Pages](https://github.com/kilicerdal/release-intelligence/actions/runs/52366404248) | The live HTML matched the approved download. The browser completed five decisions, corrected one, reloaded and checked the saved report. All 13 release attachments matched the reviewed files. |

The [new repeatability experiment](REPEATABILITY.md) isolates one order of keyboard and animation events. The old build retained zero of six first edits. The repaired build retained all six. All 18 queue trials restored the selected review, including concurrent searches and deliberately reversed response order. These are bounded local experiments. They do not establish a production failure rate.

## One proposal changes

The [archived comparison](../evaluation/policy-comparison.json) uses the same eight proposals and the same evidence under both policies. All eight lacked a tested merge. The original policy also required a runtime check for the two container proposals.

| Rule | BLOCK | REVIEW | Why the count changes |
| --- | ---: | ---: | --- |
| Published v15.0.0 | 2 | 6 | The Node and Python image changes lacked hosted container results. |
| Include dependency inputs | 3 | 5 | [PR #6](https://github.com/kilicerdal/release-intelligence/pull/6) changed the Node manifests that Docker reads. Its archived run lacked the required image check. |

The [Dockerfile](../Dockerfile#L8-L9) installs dependencies from `package.json`, `package-lock.json` and `requirements.txt`. The new rule calls for a real startup and restart check when any one changes. Missing evidence can justify a block without showing that the image actually failed. The historical records are unchanged.

After [native setup](../README.md#native-setup), compare the decisions and test the [sample consumer](../examples/consumer/README.md) using temporary Git repositories.

```sh
.venv/bin/python -I scripts/pr_assessment.py replay
.venv/bin/python -I scripts/pr_assessment.py strict
.venv/bin/python examples/consumer/run.py
```

## Recount the hosted results

Run this from the repository root with Python 3.11 or newer. No packages, Git history or network access are needed.

```sh
python3 -I -S scripts/published.py
```

The [release record](../evaluation/publication/release.json) includes separate identities for the final proposal and main branch. The [checker](../scripts/published.py) reconstructs each case file from the identical anonymous inventory, compares the original download's SHA-256, recounts each suite and checks the corresponding recovery receipt. It also checks all 13 download links against the [published manifest](../evaluation/publication/assets.txt). The 2,871 executions on successive builds overlap. Adding them together would misstate coverage.

This verifies consistency of archived records. To verify the actual downloads, follow the [checksum instructions](RELEASE15.md#check-your-copy). For current changes, [run the verification suite](VERIFY.md). To regenerate the two-page PDF with ReportLab 4.4.10, run `python3 scripts/publication_pdf.py` followed by `npm run demo:build`. Normal use and verification rely on the embedded copy.
