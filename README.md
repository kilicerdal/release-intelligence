# Release Intelligence

[![Release evidence](https://github.com/kilicerdal/release-intelligence/actions/workflows/evidence.yml/badge.svg?branch=main)](https://github.com/kilicerdal/release-intelligence/actions/workflows/evidence.yml)

**Would you ship a green build if it skipped the one purchase that matters?**

[![Release Intelligence by Erdal Kilic. Purchases at $1.04 and $1.06 passed. The $1.05 purchase was never tested.](showcase/social-v14.png)](https://kilicerdal.github.io/release-intelligence/)

**[Take the five-minute challenge](https://kilicerdal.github.io/release-intelligence/#case-review)** · [Explore all cases](https://kilicerdal.github.io/release-intelligence/)

Make five release decisions, inspect the evidence and save or print your review. No account or installation required. To work offline, open the [single HTML file](demo/interactive/index.html), choose **Download raw file** and open the saved copy.

[Watch the 30-second answer](showcase/Release-Intelligence-v13-intro.mp4) · [Two-minute demo](showcase/Release-Intelligence-v14.4.mp4) · [Transcript](showcase/Release-Intelligence-v14.4.md) · [One-page case study](showcase/Release-Intelligence-v14.4.pdf) · [Run locally](#try-it-locally) · [Interview guide](docs/INTERVIEW129.md) · [MIT](LICENSE)

I built Release Intelligence to connect changes in Git to the customer promises they put at risk. It checks which required tests appear in a JUnit report. In the Java investigations, controlled replays show whether those tests catch a known defect.

**[Start here](docs/START_HERE.md)** to follow one decision from the dashboard to the Java source, the test report and the release gate.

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

## How well did AI catch a shared mistake?

I gave local Qwen 3.5 27B **120 new synthetic receipts**. I kept the answers out of the prompts and scored every first reply. Accepting matching program and test amounts got 100 decisions right. Qwen got 102. It approved **18 of the 20 shared errors**, each with 100% stated confidence. A separate implementation of the written rules matched all 120 answers on this controlled set.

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

[GitHub verified the deployed version](https://github.com/kilicerdal/release-intelligence/actions/runs/52242377857) on Ubuntu. The [deployment](https://github.com/kilicerdal/release-intelligence/actions/runs/52311527171) serves the [offline HTML from that commit](https://github.com/kilicerdal/release-intelligence/blob/9b6c6ae2e896539ef1c0581bb699937f2be328a8/demo/interactive/index.html). The badge above tracks the latest run on `main`.

### Local results

<!-- verification:start -->
**2,871 test executions passed** across 61 local stages. 2,156 Python, 14 Java and 701 Playwright executions. No failures, errors or skips.
<!-- verification:end -->

The total counts each browser execution in Chromium, Firefox and WebKit. API cases run separately. The 30 experimental Maven builds, input sweeps, model replies and overlapping quick suite stay outside that total.

[Results](evaluation/v15.0/verification.json) · [Execution records](evaluation/v15.0/executions.json) · [Recount offline](docs/VERIFICATION11.md) · [16 acceptance checks](docs/V150.md) · [Accessibility review](docs/ACCESSIBILITY.md)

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

**Erdal Kilic · Independent SDET project · v15.0.0-rc.1**

The workshop uses synthetic examples. A separate [public PR example](docs/PUBLIC_REVIEW.md) uses published metadata. [GitHub Actions](https://github.com/kilicerdal/release-intelligence/actions/workflows/evidence.yml) runs verification and recovery on each push to `main`. [Read the results](docs/VERIFICATION11.md#hosted-workflow) · [Publication review](docs/PUBLICATION.md)
