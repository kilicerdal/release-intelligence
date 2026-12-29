# Erdal Kilic · Release Intelligence

**Independent SDET project** · Java, Python, TypeScript, Playwright and PostgreSQL

A green build answered one question. The two tests it ran passed. I wanted to know whether either test could catch the change that mattered. I built a release review tool that connects the customer rule, the changed code and the checks that actually ran.

[Download the one-page interview portfolio](../app/portfolio/Portfolio.pdf). It covers the missing rebate assertion, the PR #9 investigation and the limits of the AI reviewer. In the local dashboard or offline HTML, choose **Engineering portfolio** and then **Download portfolio PDF**. The PDF works offline. Its five links open public examples when connected.

[Open the live portfolio](https://kilicerdal.github.io/release-intelligence/#portfolio), [try the portfolio locally](http://127.0.0.1:3000/portfolio) after [setup](../README.md#try-it-locally), or open the [offline file](PORTABLE124.md) and choose **Engineering portfolio**. Switch from **Original tests** to **Add assertion** and then **Repair code**.

## How a missing test becomes a decision

![A policy requires an 11-cent rebate at $1.05. Two passing tests omit that price. The Python CLI blocks the change. Adding the assertion exposes the underpayment. Human review follows the repair.](../showcase/release-architecture.svg)

| Question | Evidence | Decision |
| --- | --- | --- |
| What changed? | [The Java rule](../evaluation/v12.11/rebate/contract.json) requires half-up rounding. The new implementation used half-even. | Check $1.05, where the two methods differ. |
| Did the suite protect the rule? | [The original tests](../evaluation/v12.11/rebate/RebateTest.java) cover $1.04 and $1.06. | Block for the missing tie case. |
| Would a third passing test be enough? | [The generated test](../evaluation/v15.0/rebate/RebateTest.java#L15-L19) failed only when it asserted 11 cents. | Keep the assertion and fix the code. |
| What does the repair prove? | [The independent sweep](REGRESSION129.md#which-inputs-actually-fail) found 500 mismatches before the repair and none afterward across 10,001 whole-cent purchases. | Review who produced the report and what remains outside the tested range. |

## Three choices I would defend in a design review

**Keep the release rule deterministic.** On [120 synthetic bills](AI153.md), Qwen approved 18 of 20 shared mistakes with 100% confidence. The rule check caught every shared mistake. It had access to the specification used to generate the cases. I let models suggest tests and keep the decision traceable to evidence.

**Check the first edit as well as the final balance.** [WebKit lost a payment edit](FOCUS15.md) while the surrounding panel was taking focus. I reproduced the focus order, checked which amount reached the simulator and compared each debit. Fixing the UI exposed the intentionally faulty retry logic. A safe provider would debit once.

**Separate a tested branch from a tested merge.** I [reviewed eight archived proposals](WORKFLOWS15.md). None had evidence for the combined tree. Two also lacked hosted container checks. The workflow tests the proposed merge separately and keeps the original head report available for comparison.

## What you can verify

The [two-minute film](../showcase/Release-Intelligence-v15.0.0.mp4) shows the working offline demo. The [transcript](../showcase/Release-Intelligence-v15.0.0.md) describes each screen. The [one-page case study](../showcase/Release-Intelligence-v15.0.0.pdf) follows the input bug through the fourth payment attempt.

Run the [verification suite](VERIFY.md) to exercise the database, browser and Java paths. The [portable tour](PORTABLE124.md) uses recorded observations. Customer scenarios are synthetic and the public workflow evidence is historical. A passing report cannot authorize deployment.

## Rebuild the interview portfolio

Run `python3 -I -S scripts/portfolio_pdf.py` to check the handout against the retained evidence and approved file digest. The check uses the standard library. To regenerate a draft, run `python3 scripts/portfolio_pdf.py --write` in a separate environment with ReportLab 4.4.10. The generator refuses to print stale figures. Review the rendered page and its five destinations with `node scripts/kit_pdfs.cjs` before updating the approved digest. Rebuild the offline HTML and refresh the [performance record](RELEASE_COMPARISON.md) whenever the embedded file changes.
