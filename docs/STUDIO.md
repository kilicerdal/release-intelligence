# Interactive tour

[Open the local tour](http://127.0.0.1:3000/studio) · [Portable HTML](../demo/interactive/index.html) · [Sample brief](../showcase/Northstar-v5-rc2.pdf) · [Full application setup](../README.md#try-it-locally)

The portable edition works as a single saved file. Download the raw HTML if viewing it in a repository browser. Open it with JavaScript enabled. It includes its own typeface, icons, recorded picks, payment model and PDF writer. It does not contact a bank, start a server or call a model.

## Choose a perspective

In the portable edition choose **Original nine-check tour** below the new incident room. Select **Guided review**. Choose a role, make a release decision, then open the role view. You can change perspectives without losing your payment amount or selected tests. **End guide** hides the prompts. **Start over** clears your work in this tab. A reload also clears it.

| Perspective | Decision to make |
| --- | --- |
| [Executive](http://127.0.0.1:3000/studio#executive) | Compare customer balances at $25. Switch to $500.01 and check whether the customer received confirmation. |
| [Developer](http://127.0.0.1:3000/studio#developer) | Inspect each code excerpt. Find where the funds check must move to recognize a previously posted debit. |
| [QA engineer](http://127.0.0.1:3000/studio#qa) | Try only the high-value retry. Two builds fail with one symptom. Add the small retry to expose the other fault. |

![Two retries distinguish the candidate, partial repair and full repair](../showcase/regression-v5.png)

Choose **Prepare brief** to see the payment and vote, set a recommendation and download a PDF. The test selections remain in the QA view. They do not alter the nine original checks.

## A two-minute review

1. **Your call.** Decide whether the nine green checks justify approval. Either choice reveals a separate diagnostic. The vote has no effect on a stored review.
2. **Impact graph.** Follow the change to the debit key, SET-104, the three tests reaching the edited line and the missing retry assertion. Choose any node to inspect its source. In the full application, links open the underlying evidence.
3. **Simulator.** Press **Play requests** or step forward. The bank posts $25 before its first response times out. A retry creates a duplicate debit in the candidate. All three builds return HTTP 200 on the second request. Compare the balances.
4. **You vs. AI.** Choose one test before seeing the recorded selections. Look at the Qwen 27B citation in the third round. Selecting a test that exposes a fault can still earn zero credit in the original study.
5. **Architecture.** Use **Play flow**, pause or step through a path. Compare the policy and optional AI routes. Choose public PR #41 to see why missing assertion evidence stops an import. Only the full local stack runs these components.
6. **Report.** Select a recommendation and download the one-page PDF. It includes the final step even if playback stopped earlier. The report keeps the exercise recommendation separate from the original assessment.

![The $25 retry succeeds twice in the candidate. Both repairs retain the correct $975 balance.](../showcase/simulator-v4.2.png)

## What to try next

All accounts start at $1,000. Amounts are converted to integer cents. The tour accepts $0.01 through $10,000.00 and zero to three lost confirmations. It stops on a rejection, a successful response or a configured stop after the first timeout. In a longer comparison a stopped build keeps its final state. Its report includes only actual responses.

| Payment and retry policy | What to inspect |
| --- | --- |
| $25, no lost response | All three builds settle once. This check cannot detect the defect. |
| $25, lose one response and stop | Each balance is $975. The caller still lacks confirmation. |
| $25, lose one response and retry | The candidate reaches $950. Both repairs reach $975. |
| $500.01, lose one response and retry | Each balance is $499.99. Only the full repair recognizes the debit before checking funds and confirms the retry. |
| $1,000.01 | All builds reject the first request with HTTP 409. No money moves. |
| $333.33, lose three responses and retry | The candidate debits three times and rejects the last request. The full repair confirms a single debit. |

[Payment model](../app/studio/model.ts) · [Provider parity test](../tests/test_studio.py) · [Mobile replay](../showcase/mobile-replay-v4.2.png) · [Impact graph](../showcase/impact-v4.2.png)

The provider parity test checks every status, balance, posting, debit count and payment state across 312 combinations. It exercises the three Python settlement functions directly. The server-based [evidence lab](V4.md) supplies separate executable evidence.

## Understanding the scores

The four teaching cases are 8, 5, 14 and 16 from the [saved study](STUDY_V41.md). Each round joins the original selections to the [corrected fixture replay](../evaluation/v4.1/replay.json). The practice score counts revealing selections only. A visitor has no citation requirement. The cases were selected for instruction, so the score cannot estimate a visitor’s ability or a model's accuracy. The [evaluation arena](ARENA.md) keeps its separate registered draw and historical scores.

## Navigation and data

In the full workspace, press **⌘K** on macOS or **Ctrl+K** elsewhere to search destinations and actions. Move with the arrow keys, press Enter to select and Escape to dismiss. Open the sun or moon button to switch themes. The theme persists in browser storage where permitted. The two editions keep independent preferences. The portable edition has six section links and a direct theme switch.

The vote, scenario and practice selections stay in memory. **Start over** asks for confirmation. Reloading also clears them. A downloaded report stays on the device. The report uses the UTC date and letter-size paper. It contains selectable text but lacks a tagged reading order. The HTML pages provide the accessible alternative.

![Architecture map with the PostgreSQL evidence store selected in dark mode](../showcase/architecture-v4.2.png)

## Rebuild and inspect

After `npm ci`, run the following from the project root.

```sh
npm run demo:build
node scripts/studio.cjs --check
sh verify.sh quick
```

The [builder](../scripts/studio.cjs) bundles the same components used by Next.js with a smaller file-only header. The HTML carries the third-party notices in a template. Its content policy blocks network connections and allows the embedded code, styles and fonts. The [browser suite](BROWSERS.md) opens the file under each engine, blocks HTTP and HTTPS, checks that no requests were attempted and opens the resulting PDF for validation.

The [launch guide](LAUNCH.md) covers the nested project URL and opt-in Pages workflow. For the original media, use the [film reproduction steps](../showcase/Release-Intelligence-v5-rc2.md#reproduce). The older gallery script targets the historical 4.2 files.
