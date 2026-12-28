# Would you ship it? A five-minute interview demo

[Open the walkthrough](http://127.0.0.1:3000/briefing#decision) after [starting the app](../README.md). Use the port printed by the launcher. Share the browser and keep these notes on a second screen. The links beside each chapter open deeper evidence in a new tab. Save them for questions.

## 0:00–0:40 · [Decision](http://127.0.0.1:3000/briefing#decision)

*Point to 09, 03 and 00. Pause after the question.*

Nine checks passed on a payment change. Would you ship it?

I built Release Intelligence to answer that question. This is Northstar, a fictional payment service. Six API tests and three browser journeys passed. Three tests reached the line that changed how we identify a debit. None retried after a debit posted and the confirmation got lost.

I'd hold the release. So far, I've found a missing test. Let's replay that scenario.

## 0:40–1:55 · [Replay](http://127.0.0.1:3000/briefing#retry)

*Select **Next · Replay**. Leave **$25.00** selected.*

Each build starts with a thousand dollars. I send a $25 payment, lose the first response and retry with the same payment ID. All three versions say the payment settled. Look at the candidate's balance. It should be $975. It's $950.

The candidate puts the attempt number in the debit key. A retry looks like another payment. The partial repair uses a stable key, and that fixes this example.

*At 1:10, select **$500.00** and compare the first two balances.*

At $500 the candidate drains the account. The partial repair still works. That's exactly half the opening balance. Now I'll add a penny.

*At 1:25, select **$500.01**. Pause on the two rejections.*

All three balances agree at $499.99. Only the full repair confirms the payment. The partial repair checks whether we can afford another debit before it recognizes the one we already made.

That's why I'd assert the debit count, the final balance and the receipt. Each tells me something different.

## 1:55–2:55 · [Architecture](http://127.0.0.1:3000/briefing#evidence)

*Select **Next · Architecture**. Follow Collect → Verify → Assess → Decide.*

How do I know which build produced those results? I tie the evidence to the requested commit, the actual checkout, the workflow run and the attempt. I record a fingerprint of the candidate archive before the main tests. If that archive disappears or changes, the CI job must fail.

The Python service checks the reports and traces against the source, then stores a snapshot in PostgreSQL. In the review screen I can trace the gap back to requirement SET-104.

I also saved a real pull request from a separate project. Two jobs passed. The record doesn't tell me which checkout ran or which assertions executed. That's **Insufficient evidence**. With Northstar I can identify the exact missing behavior. That's **Needs review**.

## 2:55–3:55 · [AI review](http://127.0.0.1:3000/briefing#advice)

*Select **Next · AI review**. Compare the two columns for Qwen 2.5 Coder 3B.*

I wanted to see whether a model would challenge bad advice. I ran six cases twice, keeping the evidence fixed and changing only the recommendation. I scored the action, the cited trace and the reason together.

*Open **Inspect the six pairs** and keep R01 selected.*

Qwen Coder scored two out of six in both columns. Here's what it missed. In the first case, attempt two checked the balance. Attempt three displayed it, but never asserted it. The model cited attempt two and supported release both times.

The 27B follow-up cited the current trace and asked for the missing check. That's where I use AI. It can suggest what to verify next. The policy applies the rules, and a person owns the decision.

## 3:55–5:00 · [Verdict](http://127.0.0.1:3000/briefing#proof)

*Select **Next · Verdict**. Point to the request and response rows, then the eight review controls.*

I also measured false alarms. My first contract checker flagged all 186 examples. It caught every breaking change, but also flagged all 84 compatible changes.

When the sender lists every possible value, I can test each one against the receiver's rules. That cleared all 84 false alarms. I knew the answers, so I treated that as a regression check.

I froze the checker and recorded the expected results for a new courier API exercise before running it. It caught 24 breaks, cleared 24 compatible changes and left eight separate cases for review. We designed and scored those examples locally.

Back to the payment. I'd hold this candidate. Before recommending the repair, I'd want proof on that exact build, at $500 and $500.01, of one debit, the right balance and a confirmed receipt.

## If the server is unavailable

1. Open the downloaded [portable tour](../demo/interactive/index.html) in a browser. Start at **Your call**, then select **Simulator**.
2. Keep **First response** and **Retry until confirmed**. Enter `25.00`, `500.00` and `500.01` in **Payment in USD**. Select **Request 2** after each change.
3. Use **Architecture** for the pipeline. For AI review, find `R01` in the saved [case and answer key](../evaluation/adversarial/registration.json), [3B replies](../evaluation/adversarial/local-1.json) and [27B replies](../evaluation/adversarial/local-2.json). The offline tour's **You vs. AI** exercise is a different study.
4. Open the [courier results](../evaluation/contract-study/report.json) from the local project and close with the payment decision.

## Questions I would expect

**How do you know the browser simulation matches the code?** I [compare each state transition](../tests/test_studio.py) with the three Python implementations, including balances, debit counts and response codes. That covers the scenarios in the test matrix.

**What if two retries arrive at the same time?** The [repair](../bank/repaired.py) assumes the caller holds an account lock. For a distributed service I'd enforce a unique transfer key in the ledger transaction, then test concurrent retries and a crash after commit.

**Would you rank the models from these results?** No. It's six paired examples. The 3B run used a schema constraint. The 27B engine couldn't enforce that format, so I [registered a separate follow-up](../evaluation/adversarial/followup.json) using prompt instructions alone. I'd compare the two conditions within each model.

**What would you validate next?** I'd run the [hosted PR exercise](GITHUB_DEMO.md) to verify artifact delivery. To test how well the checker generalizes, I'd ask another engineer to choose unseen cases and keep the answer key.
