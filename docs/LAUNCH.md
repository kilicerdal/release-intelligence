# Verify the public tour

[Open the live tour](https://kilicerdal.github.io/release-intelligence/) · [Try the five-minute challenge](https://kilicerdal.github.io/release-intelligence/#case-review) · [Launch verification](https://github.com/kilicerdal/release-intelligence/actions/runs/52242377857) · [First deployment](https://github.com/kilicerdal/release-intelligence/actions/runs/52311527171)

[Release evidence](https://github.com/kilicerdal/release-intelligence/actions/workflows/evidence.yml) tracks verification on GitHub. [Tour deployment history](https://github.com/kilicerdal/release-intelligence/actions/workflows/pages.yml) records packaging and deployment runs. The [portable tour](../demo/interactive/index.html) contains synthetic cases and public engineering records. Check the [post-deployment smoke test](WORKFLOWS15.md#check-the-deployed-site) before accepting a new deployment. The [Pages workflow](../.github/workflows/pages.yml) packages that single HTML file. It leaves the Next.js server, APIs, reports from local runs and reviewer data out of the site.

## Rehearse a project URL locally

Run these commands from the repository root with the [project prerequisites](../README.md). If dependencies are already installed, skip `npm ci`.

```sh
npm ci
node scripts/studio.cjs --check
site=$(mktemp -d)
python3 scripts/launch.py stage "$site/release-intelligence"
python3 -m http.server 4173 --bind 127.0.0.1 --directory "$site"
```

Open [the landing page](http://127.0.0.1:4173/release-intelligence/) with no fragment. Choose **Take the five-minute challenge**, inspect the first decision and return to the case list. Choose **Review the Java change**, select a decision and follow **Trace all five builds**. Reload a build to check that the project path and selected view survive.

Open [the local simulator](http://127.0.0.1:4173/release-intelligence/#simulator). Select **Request 2** and confirm **$25.00 missing** appears. Open the report and check the **$950.00** balance. Reload with `#report` in the address and confirm that **Download PDF** is available. Stop the server with Control+C.

The bundle check compares a fresh build with the committed demo file. The [staging command](../scripts/launch.py) copies only `index.html` into a new directory and prints the SHA-256 digest of its bytes. The [browser test](../e2e/launch.spec.ts) serves the same file under a project path on an ephemeral loopback port, blocks other HTTP requests, completes the five decisions, reloads the report, checks the JSON download and repeats the navigation in [three browsers](BROWSERS.md). Run `sh verify.sh browsers` for that suite.

## Publish an approved update

1. **Review the evidence run.** Inspect the [Release evidence workflow](../.github/workflows/evidence.yml) for the reviewed **push to main**. Record its numeric run ID, final attempt and full commit. Confirm the [verification and recovery receipts](VERIFICATION11.md#hosted-workflow) match. The summary links the run and shows Markdown for the [live main-branch badge](https://docs.github.com/en/actions/how-tos/monitor-workflows/add-a-status-badge) after verification and recovery succeed. The badge changes with later runs. Save the run URL for a fixed reference.
2. **Rehearse packaging.** In Actions, [run the Interactive tour workflow manually](https://docs.github.com/en/actions/how-tos/manage-workflow-runs/manually-run-a-workflow) on `main` with **Publish** unchecked. Leave the three approval fields blank. All jobs are restricted to public repositories and `main`. This preview skips authorization and deployment. The build runs the bundle check again. Compare the commit and HTML digest in its summary with the local review. The [artifact download](https://github.com/actions/upload-artifact#outputs) requires sign-in and has one day of retention. It contains a tar archive. Compare the digest of the extracted HTML file.
3. **Deploy only after the site is approved.** Under Settings → Pages, select **GitHub Actions** as the source and restrict the `github-pages` environment to `main`. GitHub documents [custom Pages workflows and free public repository support](https://docs.github.com/en/pages/getting-started-with-github-pages/using-custom-workflows-with-github-pages). Run **Interactive tour** again with **Publish** checked and the three reviewed values below. Only the deployment job has Pages and identity-token write access. It consumes the freshly verified artifact from that run.
4. **Verify the public result.** Open the URL returned by the deployment step. Verify the saved challenge report, simulator and featured routes against that run’s HTML digest. Confirm the README shortcuts open the one-minute tour, portfolio, payment replay and AI comparison before announcing the update. A successful build alone establishes neither a live URL nor a successful evidence run. A later push can run release checks but cannot redeploy the tour.

### Publication inputs

| Field | Where to find it |
| --- | --- |
| `approved_commit` | The 40 lowercase hexadecimal characters of the reviewed main commit, identical in both summaries |
| `approved_sha256` | The 64 lowercase hexadecimal characters of the extracted `index.html` digest from the rehearsal |
| `evidence_run_id` | Numeric ID from the successful **Release evidence** push URL, separate from the attempt number |

The [read-only authorization job](../scripts/pages_gate.py) compares the dispatch revision and rebuilt HTML with those values. It reads the named run and the current main branch through the GitHub CLI. A failed, pending, manual, pull request, different-repository or different-workflow run cannot authorize deployment. If the commit moves, the HTML differs or either lookup fails, deployment stops. Review the new source and repeat the rehearsal. The comparison is a point-in-time check. Keep any environment approval in place.

Rehearse the controls locally after setup. These [tests](../tests/test_release150.py) simulate the GitHub responses and never publish a page.

```sh
.venv/bin/python -m pytest -q tests/test_release150.py tests/test_launch.py
```

## Add real README links

For the v16.0.0 case study, the [activation command](V160.md#after-a-pages-deployment) opens the project directly at `#release-review` from a blank page, then reloads it. Both responses and the three preceding requests must match the reviewed HTML. A stale response, missing title or missing PDF control leaves the README pointing to the case notes. The command edits only the local README. Keep the candidate label until the [release confirmation](V160.md#confirm-the-public-release) verifies the published tag and all attachments. Review the documentation diff separately.

Copy the snippets from the successful [job summaries](https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-commands#adding-a-job-summary) or set `GITHUB_REPOSITORY` to the actual owner/repository pair and `PAGE_URL` to the exact HTTPS deployment URL. Use the first command for the badge alone or the second for both links.

```sh
python3 scripts/launch.py links "$GITHUB_REPOSITORY"
python3 scripts/launch.py links "$GITHUB_REPOSITORY" --page-url "$PAGE_URL"
```

The command prints Markdown for review. It checks the repository and standard GitHub Pages path, accepts a supplied HTTPS custom domain and makes no network requests. Verify custom-domain ownership and availability separately. It never edits the README, uploads files or starts a workflow.
