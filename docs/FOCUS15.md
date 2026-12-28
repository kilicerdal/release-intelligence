# WebKit kept $25 when I typed $333.33

**An input failure I found while testing my own release simulator.** This was a local browser defect in a synthetic payment exercise. No money moved.

[Open the v15.0.0 replay](https://kilicerdal.github.io/release-intelligence/#payment-focus), use [the local case](http://127.0.0.1:3000/regression-story/payment) after [setup](../README.md#try-it-locally), or open the downloaded [offline tour](PORTABLE124.md) and choose **Replay the $900.00 payment bug**. The direct fragment is `#payment-focus`. Select request 1, then move through all four requests. Before and After use the same deliberately faulty provider. The safe comparison charges the intended amount once and holds that balance through every retry.

## The first clue

A Playwright test opened the offline simulator, entered $333.33 and replayed a transfer with three missing confirmations. On request 4, WebKit showed **$900.00**. My test expected **$0.01**. I kept that assertion and worked backward from the amount.

Both runs start with $1,000.00. The faulty provider posts another debit on each retry if funds allow. Four $25.00 debits would leave exactly $900.00. That was the form's default amount.

| Attempt | Delayed focus · amount stayed at $25.00 | Immediate focus · amount changed to $333.33 |
| --- | --- | --- |
| 1 | $975.00 · confirmation lost | $666.67 · confirmation lost |
| 2 | $950.00 · confirmation lost | $333.34 · confirmation lost |
| 3 | $925.00 · confirmation lost | $0.01 · confirmation lost |
| 4 | $900.00 · confirmed | $0.01 · rejected for insufficient funds |

One cent is the expected reading for the deliberately faulty provider when the form accepts the edit. A provider that applies the transfer exactly once leaves **$666.67**. The [simulator model](../app/studio/model.ts) keeps these cases separate.

## Isolate the first edit

1. Open the payment panel and select the amount field as soon as it appears.
2. Let pending animation callbacks run before sending the first text.
3. Check which element holds focus. Send $333.33 through the browser keyboard. Inspect the field again after changing the number of lost confirmations.
4. Compare the status and balance on each request, then check the provider that charges once.

| Observation | Original timing | Repaired timing |
| --- | --- | --- |
| Focus events | Payment field → panel | Panel → payment field |
| Focus at entry | Panel | Payment field |
| Amount used | $25.00 | $333.33 |
| Fourth response | 200 | 409 |

The old navigation code scheduled panel focus for a later animation frame. A fast user could select the field first, then lose focus just before typing. The [repair](../app/studio/Studio.tsx#L226-L231) commits the route update and focuses the panel in the same turn. A later selection stays with the user. The [regression test](../e2e/studio.spec.ts#L157-L204) now checks focus and the amount on both sides of the next interaction. It still checks the original balance and PDF export with HTTP blocked.

## Reproduce the comparison

After [installing the project](../README.md#native-setup) and [Playwright browsers](BROWSERS.md), run these commands at the root of a checkout or extracted source ZIP. No server, database, model or Git history is required.

```sh
node scripts/studio.cjs --check
node scripts/focus_replay.cjs
```

The [replay](../scripts/focus_replay.cjs) builds two temporary copies of the current simulator. One restores only the old deferred panel focus. The other uses the current source unchanged. It holds the next animation frame to control the timing, observes both runs in WebKit, checks the shipped HTML against the repaired behavior and recalculates expected balances in integer cents. It then compares the results to the [saved observations](../evaluation/launch/payment-focus.json). Chromium checks the interactive comparison at three widths and in two themes. Unexpected HTTP requests fail these checks.

To inspect a fresh observation without overwriting the saved record, run `node scripts/focus_replay.cjs --observe`. This prints measurements after the arithmetic and packaged simulator checks. It skips the historical comparison and Chromium page checks.

## What this establishes

The controlled schedule reproduces the lost edit in WebKit. It does not measure the frequency of this timing window on a device or establish that every browser handles interrupted input the same way. The [two hosted timeouts](LAUNCH15.md) involved other pages and a different timing issue. This experiment cannot explain those failures.
