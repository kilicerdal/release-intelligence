# Make a release decision offline

Save the [single HTML file](../demo/interactive/index.html) using **Download raw file** and open the saved copy in a browser. JavaScript must be enabled. No install, account or network connection is needed. Customer examples use synthetic records. The engineering pages also include public workflow snapshots.

The file opens on **All cases**. Use Tab to move, Enter to follow a link and Enter or Space to activate a button. Use the theme button to change the appearance. The v15.0.0 tour also includes a historical incident exercise.

## Explore in one minute

Choose **60-second tour** (`#one-minute`). Pause to inspect the proposed test and move between steps with the controls. From All cases, choose **Explore the engineering evidence** (`#engineering`) for historical pull requests or **Evaluate the AI reviewer** (`#ai-evaluation`) for recorded replies. Follow the WebKit investigation (`#regression-story`) to compare two revisions. Links to GitHub open online. All review exercises work offline.

## Investigate a lost payment edit

Choose **Engineering portfolio** (`#portfolio`) and switch between the original tests, the assertion and the repair. Choose **Reproduce the focus bug** (`#payment-focus`) for the recorded WebKit experiment. Step through all four requests. Compare the original input, corrected input and single-debit balance. After three debits of $333.33, the faulty provider rejects the fourth attempt. The safe provider leaves $666.67. The [reproduction guide](FOCUS15.md) runs a fresh comparison locally.

## Make five decisions

Choose **Take the five-minute challenge** or open `#case-review`. Inspect the green build, choose an assertion, advance both transactions, check a model’s suggested bill and defend the release decision. The [workshop](WORKSHOP144.md) remembers answers in the current tab across reloads if session storage works. You can print a report or download the JSON. If storage is blocked, save your report before closing or reloading. **Test effectiveness explorer** remembers its check selection across reloads when the browser allows storage in the current tab.

| Exercise | Try this |
| --- | --- |
| Trace the architecture · `#system-trace` | Switch between the two suites on the same revision, then follow the repaired calculation. |
| Remove evidence · `#proof-lab` | Remove the failing report and then the execution trace. Find the shortest way to restore the missing claim. |
| [Parcel pricing](JAVA14.md) · `#parcel` | Cross old and new programs and tests. Inspect a repair one gram beyond the boundary. |
| [Race the refunds](RACE14.md) · `#race` | Decide whether to commit or roll back while the other writer waits. Compare with the saved database run. |
| [Fix an AI test](AI14.md) · `#model-test` | Change the expected amount. Require the test to pass on the control and fail on the defect. |
| Second opinion · `#second-opinion` | Commit to your call before seeing the model’s advice. Inspect your confidence change. |
| Confidence study · `#model-study` | Choose a false pass in the 120-receipt study. Compare with the earlier three-prompt study below it. |

After a decision, open its supporting evidence. Compare the two original tests with the missing boundary, check the actual result and return to your review. The final report lets you revisit the evidence behind any of your five decisions. [Review guide](WORKSHOP144.md)

## Would you ship a green build?

Choose **Review the Java change**. Read the code and the two passing tests. Make your call before opening the result. **Try again** lets you change your mind. **Trace all five builds** shows the missing check, the original code with that check, the new failure and the repair. Compare the test fingerprints in the final three runs.

From **All cases**, try **Review a rebate change**. Two purchases differ by only two cents, yet neither existing test exercises the half-cent tie between them. The [Java guide](REGRESSION129.md) explains how to reproduce both investigations with Git and Maven. The browser replays the saved records.

## What does another test buy us?

Choose **Test effectiveness explorer** or open `#effectiveness`. Start with the four original tests. Both defects escape. Add `dueDayIsInclusive` and only the rebate defect escapes. Add `roundHalfUp` and the selection catches both. Check the result against the recorded outcomes. A test must pass on the original, fail on the change and pass on the repair. The browser filters these observations without running Java.

Choose **Select all**. Now open **Inspect the failing build** and return with Back. The six selections and two detections should remain. **Original suites** restores the four original checks. If tab storage is unavailable, the choices survive navigation while the page stays open.

On either Java investigation, expand **How strong is this test?** and switch between the versions with the assertion removed and present. Compare the observed results, then inspect the [independent calendar and rounding checks](REGRESSION129.md#which-inputs-actually-fail).

## Would you accept the AI recommendation?

Choose **AI vs. rules** or open `#ai-challenge`. Compare the supplied pricing rule with the program output, existing test and saved Qwen opinion. Pass a charge only when the program and test both match the rule. After your choice the exercise shows the independent answer and reasoning. Try the next charge and compare your score with the model’s after all three.

These three selected illustrations come from the [48-receipt experiment](AI12.md). Scores count the decisions, so a correct decision can coexist with a wrong amount. The challenge is a learning exercise and cannot measure a model’s general accuracy.

## Which repair still pays the customer?

Choose **Compare repairs** or open the file with `#compare` at the end of its address. Change the second request on a single $100 payment.

| Choose | What to look for |
| --- | --- |
| Valid split | Rejecting every second request prevents excess credits but loses $40 owed to the customer. |
| One cent over | The second request for $40.01 must be refused in full. Only the first $60 should post. |
| Overpayment | The candidate credits $110 against $100. Both proposed repairs catch this case. |

Each policy shows the posted credits in order. Its score counts matches across all three cases. The [recorded benchmark](../evaluation/v10/benchmark.json) supplies the original and repaired results. The [comparison](../app/decision/replay.ts) also simulates blanket rejection. The exercise makes no payments and runs no database transactions.

## Which tier includes unit 51?

Choose **AI audit** or use `#counsel`. On receipt C72873, the program, test and first local Qwen reply all gave $18.31. Use **Next calculation step** twice. The first tier stops at unit 50. Charging unit 51 at 11 cents instead of seven raises the cost to $18.35. The check sends the receipt for review. **Replay calculation** returns to the first step.

The HTML embeds a single example from the [recorded study](AI12.md). It calls no language model. The original [report](../evaluation/v12/challenge/report.json) records the arithmetic and review decisions. The incident exercise and utility bill are separate cases.

## Check the offline build

After [installing the project](../README.md#native-setup), run these commands from the repository root.

```sh
node scripts/studio.cjs --check
node scripts/portable.cjs
node scripts/contrast.cjs --portable
```

The [builder](../scripts/studio.cjs) compares a fresh bundle with the distributed HTML byte for byte. The offline scan covers 44 destinations at 320, 390 and 1360 pixels in both themes. It rejects attempted network requests, page errors and horizontal overflow. The [workshop tests](../e2e/workshop14.spec.ts) check the report and the shortest explanations across all 256 evidence selections. The [challenge tests](../e2e/portable13.spec.ts) exercise all 64 test selections, both Java cases and the AI decisions. The [earlier browser tests](../e2e/portable124.spec.ts) compare each policy with the recorded credits, verify the three calculation steps, and check keyboard navigation and return to the incident. Follow the [local site rehearsal](LAUNCH.md) to check a nested project URL.
