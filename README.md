# Release Intelligence

[![Release evidence](https://github.com/kilicerdal/release-intelligence/actions/workflows/evidence.yml/badge.svg?branch=main)](https://github.com/kilicerdal/release-intelligence/actions/workflows/evidence.yml)

**Two tests passed. Would you ship?**

A Java rebate change passed at $1.04 and $1.06. The suite skipped $1.05. An independent check of every whole-cent price from $0 to $100 found a one-cent underpayment at **500 of 10,001 prices**. After the repair, the same check found **0 mismatches**.

**[Take the five-minute release challenge →](https://kilicerdal.github.io/release-intelligence/#case-review)** · [60-second tour](https://kilicerdal.github.io/release-intelligence/#one-minute)

Make five decisions, inspect the evidence and save your report. The customer scenarios are synthetic. No installation, sign-in or model account is required.

[![The green build skipped the half-cent tie. Open the release challenge.](showcase/social-v14.png)](https://kilicerdal.github.io/release-intelligence/#case-review)

I’m Erdal Kilic. I built this independent SDET project to connect a Git change to the customer promise it could break. The tool checks whether required tests ran. A controlled replay shows whether those tests could actually catch the defect.

[Download my one-page engineering portfolio](app/portfolio/Portfolio.pdf) · [Compare releases](evaluation/v16.0/comparison.md)

**[How I reviewed my own release · PR #9 →](https://kilicerdal.github.io/release-intelligence/#release-review)** · [Two-page PDF](app/publication/Release-review.pdf)

WebKit timed out waiting for a warning about a missing test. I held the release. Follow the investigation, compare the two focus timings and see why a green build still needed review.

**Live demo** · [Engineering portfolio](https://kilicerdal.github.io/release-intelligence/#portfolio) · [WebKit payment replay](https://kilicerdal.github.io/release-intelligence/#payment-focus) · [Guided walkthrough](docs/START_HERE.md)

<!-- release:start -->
**[v16.0.0 release](https://github.com/kilicerdal/release-intelligence/releases/tag/v16.0.0)** · [Offline HTML](https://github.com/kilicerdal/release-intelligence/releases/download/v16.0.0/Release-Intelligence-v16.0.0.html) · [Portfolio PDF](https://github.com/kilicerdal/release-intelligence/releases/download/v16.0.0/Release-Intelligence-v16.0.0-portfolio.pdf) · [Offline kit](https://github.com/kilicerdal/release-intelligence/releases/download/v16.0.0/Release-Intelligence-v16.0.0-launch.zip) · [Checksums](https://github.com/kilicerdal/release-intelligence/releases/download/v16.0.0/SHA256SUMS) · [Release guide](docs/V160.md)
<!-- release:end -->

**Upgrading the GitHub Action?** [Migrate to two steps](examples/consumer/README.md#adapt-the-workflow) or [try eight local merges](examples/consumer/README.md#run-the-example-offline). Keep your previous revision pinned until the migration is complete.

<details>
<summary>v15.0.0 archive · downloads, film and verified results</summary>

[Release](https://github.com/kilicerdal/release-intelligence/releases/tag/v15.0.0) · [Offline HTML](https://github.com/kilicerdal/release-intelligence/releases/download/v15.0.0/Release-Intelligence-v15.0.0.html) · [Offline kit](https://github.com/kilicerdal/release-intelligence/releases/download/v15.0.0/Release-Intelligence-v15.0.0-launch.zip) · [Checksums](https://github.com/kilicerdal/release-intelligence/releases/download/v15.0.0/SHA256SUMS) · [All 13 downloads](docs/RELEASE15.md#choose-a-download)

[Two-minute film](showcase/Release-Intelligence-v15.0.0.mp4) · [Transcript](showcase/Release-Intelligence-v15.0.0.md) · [Design decisions](docs/PORTFOLIO15.md) · [Verified run](https://github.com/kilicerdal/release-intelligence/actions/runs/52363411306) · [Pages deployment](https://github.com/kilicerdal/release-intelligence/actions/runs/52366404248)

</details>

## A one-cent regression

A retailer promises a 10% rebate with half-cent ties rounded up. The original suite passed at $1.04 and $1.06. At $1.05 the changed code rounded 10.5¢ to 10¢, costing the customer a cent.

| Experiment | JUnit | Reviewer’s call | CLI result |
| --- | --- | --- | --- |
| Original suite | 2 of 2 passed | **Hold** for the missing tie case | `BLOCK` · missing test · exit 1 |
| Print the $1.05 result | 3 of 3 passed | **Hold** because nothing checked the 10¢ result | No CLI run · assertion experiment |
| Assert the required 11¢ | 1 of 3 failed | **Block** the underpayment | `BLOCK` · failed test · exit 1 |
| Repair and repeat the same assertions | 3 of 3 passed | **Review** the repair and verify who ran it | `MAPPED CHECKS PASSED` · exit 3 |

**Hold** is the reviewer’s recommendation to wait for evidence. The CLI returns **BLOCK** for a missing or failing required test. A passing report alone cannot prove an assertion ran or authorize release.

[Original tests](evaluation/v12.11/rebate/RebateTest.java) · [Added assertion in the full suite](evaluation/v15.0/rebate/RebateTest.java#L15-L19) · [Recorded CLI results](evaluation/v12.11/rebate.json)

The generator reads the [written rule](evaluation/v12.11/rebate/contract.json) to set the expected amount. Here is the exact method it added.

```java
    @Test void roundHalfUp() {
        int actual = Rebate.cents(105);
        System.out.println("RI_OBSERVED=" + actual);
        assertEquals(11, actual, "REBATE-7 rounds half a cent up");
    }
```

Remove the `assertEquals` line and the defective build passes. Restore it and the same revision fails. The repair passes this test and [all 10,001 whole-cent purchases from $0 to $100](docs/REGRESSION129.md#which-inputs-actually-fail).

## How the release decision works

![Git paths and policy identify required tests. The Python CLI checks JUnit results. A person reviews the supporting evidence.](showcase/release-architecture.svg)

[Trace the architecture](docs/PORTFOLIO15.md) · [Run the reusable GitHub Action](docs/WORKFLOWS15.md#use-the-reusable-action)

## What the project caught in its own code

**A WebKit test exposed a lost edit.** I entered $333.33. The simulator kept $25.00 because the surrounding panel took keyboard focus. Replaying the same retry sequence with the focus order corrected changed the faulty build’s balance from $900.00 to $0.01. The safe build debited once and kept $666.67. [Reproduce the regression](docs/FOCUS15.md) or [read the one-page case study](showcase/Release-Intelligence-v15.0.0.pdf).

**I also reviewed eight green dependency proposals.** All 8 proposals lacked a tested merge. Two also lacked hosted image checks. The published policy produced two blocks and six requests for review. Requiring a container check for dependency changes adds one block. [Compare the eight decisions](docs/RELEASE_REVIEW.md#one-proposal-changes).

## When would I trust an AI reviewer?

**Six first replies to the same eight changes.** I compared ChatGPT Instant, GitHub Copilot Fusion, Claude Sonnet 5.6, Codex and two local Qwen models on a synthetic rainfall counter. On edit 7, four assistants correctly chose SAFE. Qwen 3.5 27B flagged a test that still passed. The parser rejected the Qwen 2.5 Coder 3B batch for formatting. Collection conditions varied, so these results describe one exercise and cannot rank the models.

[Replay the disagreement](https://kilicerdal.github.io/release-intelligence/#ai-evaluation) · [Inspect the prompt and scoring rules](docs/TRIALS.md) · [Compare the recorded replies](docs/AI153.md)

**A separate billing study.** I gave local Qwen 3.5 27B **120 synthetic receipts** and withheld the answers. Accepting matching program and test amounts got 100 decisions right. Qwen got 102. It approved **18 of the 20 shared errors**, each with 100% stated confidence. A separate implementation of the rules used to generate the bills matched all 120 answers. I use AI to propose tests and keep release decisions tied to evidence.

[Inspect the study](docs/AI144.md) · [Recount the results](evaluation/v14.3/report.json) · [Review the first replies](evaluation/v14.3/first-replies.json)

## Try to disprove the result

| Investigation | What to try |
| --- | --- |
| [Java parcel pricing](docs/JAVA14.md) | Cross the old and new tests with both programs. A changed expectation hides a $3 overcharge. Try the first fix at 501 grams. |
| [PostgreSQL refunds](docs/RACE14.md) | Race $60 and $50 refunds against $100. Roll back the first transaction while the second waits. Compare your prediction with the database. |
| [AI review](docs/AI14.md) | Correct a model’s proposed test, then check whether its advice changes your own call. Local Qwen changed its answer on 13 of 24 receipts when the same facts were presented differently. |
| [Evidence quality](docs/INTEGRITY144.md) | Inspect a screenshot that contains only a file header and a passing JUnit report with conflicting results. Follow a [Unicode regression](docs/INTEGRITY14.md) through the CLI. |

The [interactive workshop](docs/WORKSHOP144.md) uses recorded results. The local app adds live database experiments. Python, FastAPI and PostgreSQL serve a Next.js and TypeScript dashboard. AI advice never authorizes a release.

## Verification

### Published results for v15.0.0

On 28 December 2026, [PR #9](https://github.com/kilicerdal/release-intelligence/pull/9) passed [proposal and merge checks](https://github.com/kilicerdal/release-intelligence/actions/runs/52354695633/attempts/2). GitHub [verified the release commit `6c38f97` and its recovery record](https://github.com/kilicerdal/release-intelligence/actions/runs/52363411306) on Ubuntu. [Pages](https://github.com/kilicerdal/release-intelligence/actions/runs/52366404248) served the same HTML as the official download. These links describe the release. The badge follows `main`.

To inspect the records without a GitHub account, [recount the published run](docs/RELEASE_REVIEW.md#recount-the-hosted-results) or [open the published source revision](https://github.com/kilicerdal/release-intelligence/tree/6c38f97a14da7ba77254427e521d0b742e02783b).

### Local results for v16.0.0

<!-- verification:start -->
**2,871 test executions passed** across 61 local stages. 2,156 Python, 14 Java and 701 Playwright executions. No failures, errors or skips.
<!-- verification:end -->

The total counts each browser execution in Chromium, Firefox and WebKit. API cases run separately. The 30 experimental Maven builds, input sweeps, model replies and overlapping quick suite stay outside that total.

The [release comparison](docs/RELEASE_COMPARISON.md) checks which tests changed, even when totals match. It also compares demo size, browser measurements and the line and branch coverage of two Python packages. The [WebKit replay](docs/REPEATABILITY.md) keeps private diagnostics if a driver stops early.

[Results](evaluation/v16.0/verification.json) · [Execution records](evaluation/v16.0/executions.json) · [Recount offline](docs/VERIFICATION11.md) · [Release checklist](docs/V160.md) · [Accessibility review](docs/ACCESSIBILITY.md)

## Try it locally

### Docker quick start

From the repository root on macOS or Linux, with Docker and Compose running, use a POSIX shell.

```sh
sh scripts/docker-demo.sh
```

Open the [five-minute challenge](http://127.0.0.1:3000/challenge), [architecture walkthrough](http://127.0.0.1:3000/architecture) or [guided investigation](http://127.0.0.1:3000/decision). Use the printed port if it differs.

Stop with `sh scripts/docker-demo.sh stop`. Docker retains a dedicated database volume. The launcher keeps its generated password in `.local/compose/`. [Ports, storage and restarts](docs/OPERATIONS.md#container-option)

### Native setup

Use Python 3.13, Node.js 24, Git 2.38+, PostgreSQL 17 tools and curl on macOS or Linux. Run as an ordinary user. The launcher automatically selects a private short database socket for deep paths. `python3 scripts/doctor.py` lists missing quick-check prerequisites before setup.

From a trusted checkout or extracted source folder, run the following commands. Some ZIP tools discard file permissions. The first line restores execution for the file owner and is safe to repeat. If `./ri doctor` reports a permission error, check the launcher with `python3 scripts/doctor.py`.

```sh
chmod u+x ./ri
python3.13 -m venv .venv
.venv/bin/pip install -r requirements.txt
npm ci
./ri doctor
npx playwright install chromium --only-shell
sh scripts/start.sh --seed
```

Open the printed **Release decision** URL. Seeding verifies an intentional failure in a separate diagnostic. Leave `RI_DATABASE_URL` and `RI_ACCESS_FILE` unset. The demo uses a private PostgreSQL socket and loopback ports 3000 and 8114. Stop the servers with Ctrl+C and the database with `sh db.sh stop`. Resume with `sh scripts/start.sh`. Rebuild with `npm run build` after UI edits.

### Rerun the Java investigation

With native setup, JDK 17+ and Maven 3.9, run the three investigations and save a [standalone replay](docs/JAVA14.md). Choose a fresh output path.

```sh
.venv/bin/python -m scripts.regression129 --verify --out .local/LOAN-14-investigation.zip
```

Add `--offline` once Maven has cached the dependencies. The [Java dashboard](http://127.0.0.1:3000/regression) shows saved results and offers the same download.

## Verify the result

Use `sh verify.sh quick` for static checks and offline replays. With the [full prerequisites](docs/VERIFY.md), run `sh verify.sh full` for the production build, Python, Java, Playwright, accessibility, mutation, database, queue and recovery checks.

[Architecture](docs/ENGINEERING129.md) · [Engineering guide](docs/README.md) · [Evidence catalog](evaluation/README.md) · [Release history](CHANGELOG.md) · [Contribute](CONTRIBUTING.md) · [Security](SECURITY.md)

**Erdal Kilic · Independent SDET project** · [Run locally](#try-it-locally)

The workshop uses synthetic examples. A separate [public PR example](docs/PUBLIC_REVIEW.md) uses published metadata. [GitHub Actions](https://github.com/kilicerdal/release-intelligence/actions/workflows/evidence.yml) runs verification and recovery on each push to `main`. [Read the results](docs/VERIFICATION11.md#hosted-workflow) · [Publication review](docs/PUBLICATION.md)
