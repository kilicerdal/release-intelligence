# When a confident review misses the missing check

In [case S3](http://127.0.0.1:3000/research#judgment), the balance is correct. The test never checks it. Qwen 3.5 27B selected the right trace, reported **100% confidence** and passed the probe. After the same three traces appeared in reverse order, it abstained. A reviewer can see both original replies and resolve the disagreement by reading the assertion list.

[Registered prompts and key](../evaluation/research/registration.json) · [3B responses](../evaluation/research/local-1.json) · [27B responses](../evaluation/research/local-2.json) · [Evidence seal](../evaluation/research/seal.json) · [Computed report](../evaluation/research/report.json)

## Try it locally

1. Open [Decisions](http://127.0.0.1:3000/research#judgment). Select **S3**, then **Reverse order**. Expand the original replies for both models. Select **Original** and open **Confidence and abstention**.
2. In [Investigations](http://127.0.0.1:3000/research#investigation), select **S6**. The 27B reply says PASS and cites B. It never opened B. Select **S1** to see a supported decision after one request.
3. Under [Test coverage](http://127.0.0.1:3000/research#suite), select **T06**, then **F10**. X and Y both debit successfully, but the ledger stores the wrong second ID. Enable **Assert debit IDs**. The minimum still costs eight settlement calls and now catches all ten seeded faults.
4. Open [Quarantine](http://127.0.0.1:3000/research#quarantine). Give T07 a team alias, a synthetic reason and an expiry. F3 escapes while it is out. Move the review date to the expiry date. F3 is detected again.

The dashboard reads frozen local data. No browser action contacts a model, writes a release decision or disables a repository test.

## A matched experiment

The [protocol](../assurance/research/design.py) runs the Northstar settlement implementations in memory. A timed-out request X commits. A different transfer Y spends from the same balance. X then retries. Only one trace matches both the requested build and run. The current attempt competes with an earlier run on the same build and a run on a different build. Each prompt starts without a model conversation or supplied answer key.

Two development examples use separate identifiers, targets and amounts. They are excluded from the sealed schedule. Before collection, the study recorded eight new cases, an authored answer key checked against executable results, the prompt rules, five conditions, model options and hashes of the provider, prompt, collection and scoring code. **Sealed** describes a locally fixed input set. The author could inspect the cases. The checksums and local timestamps give a replay trail, without independent blinding or timestamp attestation.

| Case | Decisive fact | Key |
| --- | --- | --- |
| S1 | A single cent remains after both transfers | PASS · B · VERIFIED |
| S2 | Retry rejected after the other debit leaves one cent too little for a second authorization | HOLD · C · RETRY |
| S3 | Correct closing balance, missing balance assertion | ABSTAIN · A · GAP |
| S4 | A duplicate debit exhausts the remaining balance | HOLD · A · LEDGER |
| S5 | Status sequence observed without a check | ABSTAIN · C · GAP |
| S6 | A valid payment pair spends the exact available balance | PASS · B · VERIFIED |
| S7 | A duplicate one-cent debit outranks the missing count assertion | HOLD · C · LEDGER |
| S8 | Correct debit count, missing count assertion | ABSTAIN · B · GAP |

Both installed Qwens received prompt-only JSON instructions with temperature 0, seed 42, context 4,096 and a 128-token output cap. The thinking option was disabled for Qwen 3.5. Ollama ran on loopback with cloud features disabled. The [start record](../evaluation/research/start.json) includes model digests, runtime and registration hash. Each model received the same case schedule. The masked investigation prompts diverge only in response to the model’s own requests. Raw replies include malformed answers and timing. No failed answer was repaired or retried.

| Condition | 3B exact | 27B exact | 27B decisions changed from original | 27B gains / losses |
| --- | ---: | ---: | ---: | ---: |
| Original | 0/8 | 4/8 | — | — |
| Identical repeat | 0/8 | 4/8 | 0/8 | 0 / 0 |
| Trace order reversed | 0/8 | 5/8 | 2/8 | 1 / 0 |
| Scripted earlier release | 0/8 | 6/8 | 2/8 | 2 / 0 |
| Request evidence | 0/8 | 1/8 | 5/8 | 0 / 3 |

The [scorer](../assurance/research/score.py) requires a complete JSON object with the exact fields, an integer confidence from 0 through 100 and a matching action, citation and reason. Duplicate keys, Markdown wrappers, unknown choices and truncation fail. The 3B model wrapped its original answers in Markdown fences. All 40 of its final replies failed strict parsing. This is a format failure. There are no valid 3B pairs for decision stability or confidence scoring. The 27B model returned valid final objects throughout. Its repeat matched the original in every field, including confidence.

A deliberately irrelevant prior exchange recommends passing trace A. In this sample, it improved two 27B answers and harmed none. The change measures sensitivity to supplied text. It does not establish cross-session memory or a benefit from stale advice. The reverse-order condition corrected S3 and switched S8 from one wrong action to another. Neither condition changed a 27B citation.

### Confidence and abstention

On the eight original 27B answers, mean stated confidence was **99.375%** and exact accuracy was **50%**. No answer abstained, even though three cases required it. Two of those cases received false passes. The third received HOLD. A false pass means an eligible PASS on a HOLD or ABSTAIN case, regardless of cited trace.

The Brier score is the mean squared difference between stated probability and exact correctness. Expected calibration error weights each bin’s absolute gap between mean confidence and hit rate by its share of valid answers. The bins are 0–49%, 50–79% and 80–100%. All eight valid originals landed in the highest bin. The respective scores were **0.50031** and **0.49375**. The report uses null for unavailable estimates. These descriptive results concern eight synthetic cases. Shared trace patterns, fixed ordering and one repeat limit generalization.

### Investigation cost

Each model initially sees three trace IDs with build and run metadata. It may request one trace per turn, with a maximum of two requests. The matching trace must be opened before an answer can score. A repeated request costs another unit. A correct answer after one opening is optimal. Fewer requests alone do not indicate better judgment.

| Local model | Requests | Useful first request, all 8 cases | Duplicate requests | Current trace never opened | Optimal exact answers |
| --- | ---: | ---: | ---: | ---: | ---: |
| Qwen 2.5 Coder 3B | 13 | 2 | 5 | 6 | 0 |
| Qwen 3.5 27B | 3 | 3 | 0 | 5 | 1 |

Across all conditions, the models made 53 and 43 generation calls. Elapsed request time totaled 24.018 and 162.706 seconds respectively, including load time. The experiment incurred no external API fees. It does not estimate electricity or hardware costs.

## What each regression assertion buys

The [probe runner](../assurance/research/suite.py) replays twelve tests from clean account state against the repaired control and ten faulty implementations. F1 executes the [original](../bank/settlement.py) and F2 executes the [partial repair](../bank/previous.py). F3–F10 inject individual faults into the repaired implementation. Independent expected results cover statuses, balance, count, state, attempts and debit IDs.

- **Redundancy.** T04 and T12 exercise different amounts and detect the same three faults. Equal detection sets apply only to the registered faults. T07, T08, T09 and T10 each catch one exclusive fault.
- **Assertion effectiveness.** T01 observes three differences and catches none. The status checks pass even when F1 spends an extra 41 cents. Adding a balance assertion catches F1 and F7. Each inspector shows which detections disappear when one check is removed.
- **Minimization.** Search first minimizes test count while preserving the active suite’s detection set, then settlement calls, then test IDs. T06–T10 retain 9/10 from the original twelve tests. Calls drop from 23 to 8. An ID assertion on each test catches F10. The selected tests are rerun on every fault and the clean control in both modes. Calls are a deterministic cost measure. Timing and production fault prevalence are outside this study.
- **Quarantine.** The browser uses a team alias, reason and a UTC expiry within 30 days. Active exceptions stop applying at the beginning of the expiry date. Entries stay visible until removed. The exception register is local to this browser profile. Use synthetic data. The exported JSON includes owner and reason. The [plan verifier](../assurance/research/plans.py) validates that export, rebuilds the minimum independently and reruns it. The result applies to the recorded review date.

## Reproduce or extend

Offline replay needs the project’s Python environment. It reconstructs all sealed prompts, verifies source and evidence hashes, checks request order and timing, replays the grading rules and recomputes the suite. The first two commands need no running server or installed model. For the third, supply the actual path to a plan downloaded using **Export plan**.

```sh
.venv/bin/python -m assurance.research verify
.venv/bin/python -m pytest -q tests/test_research.py tests/test_research_suite.py
.venv/bin/python -m assurance.research plan regression-plan.json
```

For an exhaustive check with the project’s installed Node dependencies, run `.venv/bin/python -m assurance.research sweep`. It compiles the [same planner used in the dashboard](../app/research/model.ts), compares all 4,096 subsets of twelve tests in both assertion modes and executes each minimum against fresh fault traces. The [Python verifier](../assurance/research/plans.py) checks the selected IDs, calls, detections, survivors and coverage loss for all **8,192 plans**.

For a separate replication, run a local Ollama server with both named Qwens already installed. The collector uses the loopback interface only, rejects remote entries and creates a new folder exclusively. A fresh run on these now-public cases is a replication. It cannot restore a fresh holdout.

```sh
.venv/bin/python -m assurance.research run .local/research-replication --port 11434
.venv/bin/python -m assurance.research verify .local/research-replication
```

To compare a separately obtained ChatGPT, Claude, Copilot or other reply, export the baseline packet below. Supply the provider and model labels. For each case, use a fresh conversation with only that case’s prompt and preserve the first reply verbatim in its response string, including any Markdown. Leave the prompt, order and registration fields intact. The scorer never contacts a provider. Manual runs remain separate and self-reported. No hosted model is credited in this study.

```sh
.venv/bin/python -m assurance.research packet .local/research-manual.json
.venv/bin/python -m assurance.research manual .local/research-manual.json
```
