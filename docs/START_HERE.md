# Start with one cent

**Would you release a change that passed both tests?** A retailer promised to round a half-cent rebate up. Try the decision before reading the result.

**Review a real release** · [Follow PR #9 from failure to publication](RELEASE_REVIEW.md) or [download the illustrated brief](../app/publication/Release-review.pdf). To try the interactive replay in this checkout, open the [single HTML file](../demo/interactive/index.html) locally and select **Review PR #9**.

The [one-page PDF](../app/portfolio/Portfolio.pdf) summarizes the project for interviews. The [engineering portfolio](PORTFOLIO15.md) connects the Java change, the [WebKit payment replay](FOCUS15.md) and the AI study.

Start with the [60-second tour](https://kilicerdal.github.io/release-intelligence/#one-minute) or [download the released HTML](https://github.com/kilicerdal/release-intelligence/releases/download/v15.0.0/Release-Intelligence-v15.0.0.html) for offline use. For a deeper review, follow [what happened when the project checked itself](WORKFLOWS15.md) or [where AI reviewers disagreed](AI153.md).

- **In your browser**, [take the five-minute challenge](https://kilicerdal.github.io/release-intelligence/#case-review) or [explore all cases](https://kilicerdal.github.io/release-intelligence/). The examples use recorded synthetic evidence.
- **Offline**, open the [HTML file](../demo/interactive/index.html) on GitHub, choose **Download raw file** and open the saved copy.
- **With the [local dashboard](../README.md#try-it-locally)**, open [the review](http://127.0.0.1:3000/challenge#case-review). Use the port printed by the launcher. The dashboard can also run live PostgreSQL checks.

## Follow the evidence

[Trace the architecture](https://kilicerdal.github.io/release-intelligence/#system-trace) in your browser or [open the local walkthrough](http://127.0.0.1:3000/architecture). Start on **1 · Change** to see the full calculation and the first 12 characters of the Git revision. Select **3 · Validate** and switch between the three builds. The **Change** button still shows the first eight characters.

The [changed code](../evaluation/v12.11/rebate/candidate/Rebate.java) rounds ties to the nearest even cent. Both rounding rules turn 10.4¢ into 10¢ and 10.6¢ into 11¢. At **$1.05**, the 10% rebate is exactly **10.5¢**. Half-even gives 10¢. The [contract](../evaluation/v12.11/rebate/contract.json) requires 11¢.

| Try this              | Look for                                                                            | Inspect the source                                                                                                      |
| --------------------- | ----------------------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------- |
| **Original tests**    | The suite covered $1.04 and $1.06. The required $1.05 test was missing.             | [Test mapping](../evaluation/v12.11/rebate/policy.json) · [Original tests](../evaluation/v12.11/rebate/RebateTest.java) |
| **Add the assertion** | The Git revision stays `4fa02f0e9618`. The new check expected 11¢ and observed 10¢. | [Added test](../evaluation/v15.0/rebate/RebateTest.java#L15-L19) · [Generator](../scripts/regression_replay.py)         |
| **Repair the code**   | The test fingerprint stays `ddabcf5fc92b`. The repair restores the missing cent.    | [Repair](../evaluation/v12.11/rebate/repair/Rebate.java) · [Recorded builds](../evaluation/v12.11/rebate.json)          |

Select **Decide** and switch builds again. A reviewer chooses **Hold** to request missing evidence. The [CLI](../scripts/regression129.py) returns `BLOCK` with exit 1 when the required test is missing or fails. After repair, exit 3 means the mapped checks passed. The reviewer still needs to verify who ran them.

**Try to fool the test.** Choose **Repair the code** and **Inspect this build**, then **How strong is this test?** Switch between **Assertion removed** and **Assertion present**. The same test name appears in both reports. Only one catches the defect. [Replay the comparison](REGRESSION129.md#can-a-passing-test-miss-the-bug) or [inspect the recorded values](../evaluation/v13.3/strength.json).

## Challenge the reviewer

- **AI advice.** In [Confidence study](https://kilicerdal.github.io/release-intelligence/#model-study), choose **False pass** and inspect R29911. Qwen approved $13.99 at 100% confidence. [Check the $11.94 calculation](AI144.md#inspect-one-receipt) against the [first reply](../evaluation/v14.3/first-replies.json) and [scorer](../scripts/blind144.py). The [24-receipt wording study](AI14.md) and [multi-assistant trial](TRIALS.md) answer different questions.
- **Concurrent refunds.** In [Race the refunds](https://kilicerdal.github.io/release-intelligence/#race), let Wallet write first. Change **At read** to **At update**. Compare the [recording](../evaluation/v14/race.json) with a [live run](RACE14.md) and inspect the [PostgreSQL harness](../assurance/field/race14.py).

[Rebuild the Java investigations](../README.md#rerun-the-java-investigation) · [Verify the project](VERIFY.md) · [Engineering index](README.md)
