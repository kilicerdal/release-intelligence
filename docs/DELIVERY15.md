# Reproduction and presentation checks for v15.0.0

These checks extend the [launch review](LAUNCH15.md). Continue with the [final review](REVIEW15.md). The [release guide](RELEASE15.md) identifies what belongs in the download set. The [publication checklist](PUBLICATION.md) keeps local review, a GitHub pull request, hosting and release approval separate.

## Reproduce and diagnose

| # | Improvement | How to verify it |
| --- | --- | --- |
| 1 | [Public WebKit case study](FOCUS15.md) | Compare the focus order, retained amount and fourth attempt. The incorrect repeated debit and the input defect have separate explanations. |
| 2 | [Controlled replay](../scripts/focus_replay.cjs) | Restore only the old focus order in a temporary build. In WebKit the old field keeps $25.00, the repaired field keeps $333.33 and the safe balance is $666.67. |
| 3 | [Private ZIP diagnostics](../scripts/review.py) | A failing rehearsal keeps a bounded report after the temporary extraction disappears. No successful receipt is issued for the failure. |
| 4 | [Merge diagnostics](WORKFLOWS15.md#diagnose-a-failed-review) | The failure path identifies the tested merge and stage in a sanitized job summary. A merge cannot overwrite proposal evidence. |
| 5 | [Eight proposals](WORKFLOWS15.md) | All 8 proposals lacked a tested merge. Two also lacked hosted image checks. The resulting decisions are two blocks and six reviews. |
| 6 | [Evidence consistency](../scripts/check_launch.py) | Changing a proposal, deleting evidence or contradicting the archived counts must fail a check. |

## Present the evidence

| # | Improvement | How to verify it |
| --- | --- | --- |
| 7 | [WebKit brief](../showcase/Release-Intelligence-v15.0.0.pdf) | A single page identifies the synthetic scenario, all four balances, the independent project and the release version. |
| 8 | [Two-minute film](../showcase/Release-Intelligence-v15.0.0.mp4) | Compare 15 eight-second chapters to the [transcript](../showcase/Release-Intelligence-v15.0.0.md). The silent 1080p video consists of 2,880 frames captured and composed at 24 fps. |
| 9 | [Repository introduction](../README.md) | The opening question, first action and preview lead to the same five-minute release decision. The offline copy has a one-minute option. |
| 10 | [Architecture diagram](../showcase/release-architecture.svg) | Follow Git policy and Maven evidence into the Python CLI. Check that the review decision remains with a person. |
| 11 | [Release naming](../CHANGELOG.md) | The public materials share one release name. Compare the version on the downloads, the brief and the launch instructions. |
| 12 | [Engineering portfolio](PORTFOLIO15.md) | At `#portfolio`, compare the three builds by keyboard, inspect the WebKit case and check the limits of the AI study. |

## Run the checks

After [native setup](../README.md#native-setup), run the following commands from the project root. The checks use installed local tools. No provider calls or GitHub credentials are required.

```sh
npm run demo:build
sh scripts/verify_launch.sh
sh verify.sh full
sh verify.sh quick
```

Full verification includes the additional launch checks. The quick suite overlaps the full inventory. Run the [archive rehearsal](LAUNCH15.md#verify-before-publication) to bind the results to the exact download.

## Rebuild the media locally

The committed files can be viewed without media-generation packages. To regenerate them, use ReportLab 4.4.10 for the brief and Playwright Chromium with an H.264-capable FFmpeg for the film. The renderer accepts the path to an executable in `FFMPEG` or uses the optional `imageio-ffmpeg` package in the local environment.

```sh
python3 scripts/brief156.py
node scripts/film156.cjs --proof
node scripts/film156.cjs --build
```

The [PDF source](../scripts/brief156.py) checks the recorded WebKit results before rendering. The [film source](../scripts/film156.cjs) opens the local HTML, refuses HTTP requests, interacts with controls, checks visible results and saves previews under `.local/film156/`. Build mode encodes and decodes the full video before replacing the featured film and transcript. Recheck the new media, the [distribution tests](../tests/test_delivery144.py) and the ZIP before release. The files for earlier versions remain historical records.
