# Launch review for v15.0.0

These 24 checks cover the tour, integration, AI studies and packaging. Continue with the [reproduction checks](DELIVERY15.md) and [final review](REVIEW15.md). [The official release](https://github.com/kilicerdal/release-intelligence/releases/tag/v15.0.0) and the [Pages deployment](https://github.com/kilicerdal/release-intelligence/actions/runs/52366404248) both use commit `6c38f97`.

**Start with the [offline copy](../demo/interactive/index.html).** Download the raw file, open it in a browser and choose **60-second tour**. Then open **Engineering portfolio** to see the architecture, or reproduce the [payment focus bug](FOCUS15.md). The [published tour](https://kilicerdal.github.io/release-intelligence/) matched the downloadable HTML at publication.

When recounting the archived dependency reviews, distinguish the missing evidence from the eight final verdicts. All 8 proposals lacked a tested merge. Two also lacked hosted image checks.

## Tell the story in a minute

| # | What to inspect | Acceptance check |
| --- | --- | --- |
| 1 | [Attribution](../app/challenge/Attribution.tsx) | Erdal Kilic is credited at the challenge and on the final report. |
| 2 | [Source link](../app/challenge/Review.tsx) | The GitHub destination is available without interrupting the decision. |
| 3 | [Phone layout](../app/challenge/workshop.css) | At 390 × 844, both first choices fit before scrolling. Text and controls still fit the width at 320 pixels. |
| 4 | [Why I built it](../demo/Signature.tsx) | The opening connects one missing test to a customer outcome and identifies the work as independent. |
| 5 | [Guided tour](../demo/Executive.tsx) · `#one-minute` | Play, pause or step through four scenes at your own pace. |
| 6 | [Source references](../app/challenge/Evidence.tsx) | Follow the evidence to the Java, Python and TypeScript implementation at a specific revision. |

## Review real changes

| # | What to inspect | Acceptance check |
| --- | --- | --- |
| 7 | [Eight proposals](WORKFLOWS15.md) | Replaying our own saved checks produces two blocks for missing runtime evidence and six reviews for missing merge evidence. |
| 8 | [Public records](../scripts/portfolio.py) | SettlementLab #37, Healthcare Quality Lab #27 and Agent Reliability Lab #41 link to their runs. Green metadata alone leaves the verdict unresolved. |
| 9 | [Timeout investigation](../app/proof/WebKitStory.tsx) · `#regression-story` | Distinguish the two hosted WebKit timeouts from the local explanation. |
| 10 | [Git replay](../scripts/replay_webkit.py) | Check two controls on two real revisions in Chromium, Firefox and WebKit. All twelve interactions work after scripts load. |
| 11 | [Merge tests](../.github/workflows/evidence.yml) | Validate the base and proposal parents and run the merged tree separately. Keep the proposal report bound to its own revision. |
| 12 | [Reusable action](../action.yml) | Compare changed paths with the base policy and a supplied JUnit report. Reject incomplete coverage, invalid inputs and altered policies. |

The [initial run](https://github.com/kilicerdal/release-intelligence/actions/runs/52311952105) timed out in two tests. In the [recorded replay](../evaluation/launch/webkit.json), delaying JavaScript exposed enabled controls on the reviews and intake pages before they could handle input. The later revision disabled them until ready. The [subsequent run](https://github.com/kilicerdal/release-intelligence/actions/runs/52316491783) passed. This supports a timing explanation. The timeouts alone cannot identify the exact interaction that failed.

After [native setup](../README.md#native-setup), the first two commands work from the source download. The last command rebuilds the two fixed commits in temporary directories and requires a Git checkout with both revisions available locally.

```sh
.venv/bin/python -I scripts/pr_assessment.py replay
.venv/bin/python -m scripts.portfolio
.venv/bin/python -m scripts.replay_webkit --run
```

## Test the AI reviewer

Open `#ai-evaluation` and use the [study guide](AI153.md) for the prompt, participants, scoring and limits. Each panel keeps its own denominator.

| # | What to inspect | Acceptance check |
| --- | --- | --- |
| 13 | [Compare assistants](../evaluation/trials/report.json) | Inspect the six recorded submissions on the same eight edits, including the rejected response. |
| 14 | Disagreements | Compare edits 7 and 4. Follow the probe and the resulting totals to explain why the expected answers differ. |
| 15 | [Confidence](../evaluation/v14.3/report.json) | Recover 73 correct out of 91 claims at 100% confidence and the Brier score of 0.1506 across all 120 answers. |
| 16 | [Fresh challenge](../scripts/blind153.py) | Try a hidden bill offline or register a new 24-receipt comparison. Check the sealed inputs and response digests before scoring. |
| 17 | [Failure types](../scripts/study153.py) | Trace missing evidence, unsupported approvals, arithmetic errors and overconfidence to observed replies. Categories can overlap. |
| 18 | Deterministic comparison | On 20 shared errors, agreement alone accepted 20 and Qwen accepted 18. The check built from the generating rule accepted zero. |

## Package a reproducible review

| # | What to inspect | Acceptance check |
| --- | --- | --- |
| 19 | [Published release](RELEASE15.md) | Confirm the v15.0.0 tag, release downloads and hosted verification all identify the reviewed commit. |
| 20 | [Download set](../scripts/release_assets.py) | Rehearse the offline kit and verify the source, HTML, case study, media, results and checksum manifest. Reject extra or changed files. |
| 21 | [Post-deployment test](../scripts/pages_smoke.cjs) | On an approved deployment, verify the HTTPS address, all three original document responses, saved challenge decisions after reload, report export and the four featured links. Local fixtures test stale and invalid responses. |
| 22 | [Performance](../scripts/performance.cjs) | Fail on an exceeded size, readiness, interaction or heap limit. Keep the observations alongside the HTML digest. |
| 23 | [Component tests](../scripts/components.test.cjs) | Check workspace commands, report calculations, test selection and input validation separately from page layout. |
| 24 | [Engineering evidence](../app/proof/Center.tsx) · `#engineering` | Move from the historical verification to public PRs, our own proposals, the regression and the AI studies. |

The [published verification](https://github.com/kilicerdal/release-intelligence/actions/runs/52363411306) covers `6c38f97`. The [older run](https://github.com/kilicerdal/release-intelligence/actions/runs/52317109823) remains available as historical evidence for `70349e6`. [Compare the release records](RELEASE_REVIEW.md).

### Performance limits

The figures here describe the published v15.0.0 build. See [v16.0.0](V160.md) for the smaller size budgets and current packaging procedure.

The Chromium check opens the local file at 390 × 844. Limits are 1,500,000 bytes raw, 480,000 bytes compressed, 2 seconds for the 75th percentile of five starts and 250 ms for the 95th percentile of 36 tab switches. After collection, JavaScript heap must stay within 32 MiB and grow by at most 6 MiB. See `.local/portable-performance.json` after a local run. This measures one controlled browser environment. It excludes network latency and real-device performance.

### Verify before publication

These instructions apply to a checkout of the original v15.0.0 tag. Use the [current checklist](V160.md#before-publication) for new builds.

Run `sh scripts/verify_launch.sh` for the additional checks. They run during [full verification](VERIFY.md) and in the hosted workflow. Keep their counts separate from the historical execution inventory.

From a prepared checkout, generate a private index, extract the ZIP and run full and quick verification. Then build and check the download set. The commands leave the real Git index alone.

```sh
.venv/bin/python scripts/package_release.py --preview-index
.venv/bin/python -m scripts.review --run
.venv/bin/python -m scripts.launch_bundle --build
.venv/bin/python -m scripts.release_assets --build
.venv/bin/python -m scripts.release_assets --check
```

The last command prints the exact review directory and manifest digest. Each distinct set has its own directory under `.local/releases/v15.0.0/`. Open the kit in a browser, compare its contents with the [notes](RELEASE15.md) and [recount the results](VERIFICATION11.md). Preserve the reviewed digest separately.

After approval, [compare the staged tree](VERIFY.md#match-the-review-package-to-git) with the reviewed ZIP. Verify the pushed commit, review the [Pages deployment](LAUNCH.md) and check the [post-deployment result](WORKFLOWS15.md#check-the-deployed-site). Use the same verified commit for the release and compare the downloaded files with the approved manifest. If any input changes, rehearse a fresh candidate.
