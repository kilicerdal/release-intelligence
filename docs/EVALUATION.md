# Evaluation report

Historical document · [Current review candidate](../README.md) · [Original phases 11–20](V2.md) · [v2 evidence](V2_VERIFICATION.md)

The product asks whether there is sufficient evidence to release. A second question is whether the change actually contains a defect. Those outcomes differ. A safe change can have a legitimate coverage gap.

## 1. Policy and recommendation fixtures

[Inputs](../evaluation/v1/inputs.json) · [Labels](../evaluation/v1/labels.json) · [Predictions and file fingerprints](../evaluation/v1/predictions.json) · [Metrics](../evaluation/v1/metrics.json)

The suite contains 28 authored snapshots. Each input describes a changed component, requirements and test results. The runner uses a fixed evaluation time for reproducible staleness checks. It writes predictions before loading the answer file. The cases and labels were authored together, so these are development fixtures. No independent labeler or controlled human study was used.

| Measure | Numerator | Denominator |
| --- | ---: | ---: |
| Needs review correctly identified | 18 | 18 |
| False alarms on labeled Ready cases | 0 | 5 |
| Insufficient evidence correctly identified | 5 | 5 |
| Failure categories matching the expected label | 7 | 9 |
| First priority matching the expected critical requirement | 8 | 8 |

RI-7369 describes a hostname resolution failure. RI-1132 describes an unexpected count. The classifier returned Unknown on both. A retry that later passed is also treated as inconclusive. The expected label for that case was Unknown. Rules do not diagnose a flaky test from a single passing retry.

### Local model comparison

The eight eligible inputs have a green suite and an uncovered critical requirement. Both models received the same structured choices and current source lines. The graph runs preparation, local inference and validation. The validator checks an allowed requirement, matching scenario, critical uncovered status, a real added line and an explanation consistent with the scenario. Human-readable prose comes from controlled templates. Source line selection is constrained and there is one added line in these fixtures. This exercise cannot measure open-ended citation quality.

| Ollama model | Validated and label-correct | Rejected | Mean request time |
| --- | ---: | ---: | ---: |
| qwen2.5-coder:3b | 6/8 | 2 | 0.906 s |
| qwen2.5:3b | 2/8 | 6 | 0.941 s |

All eight accepted outputs across sixteen trials matched their intended test and requirement. Report both the accepted fraction and the conditional result. Rejections never become new advice. A previous validated entry on the same snapshot remains available. The original development example initially confused a successful replay with an unconfirmed retry. The v1 prompt was refined after that observation. The settlement example is not blind.

The policy averaged 0.0233 ms per fixture in the recorded run. Request time includes local model identity checks and generation. Neither number covers a full build, browser launch, test execution or reviewer effort. Model API fees were $0. Electricity and hardware costs were not measured.

## 2. Executable follow-up

[Generator and oracle](../holdout.py) · [Predictions](../evaluation/holdout/predictions.json) · [Oracle outcomes](../evaluation/holdout/oracle.json) · [Metrics](../evaluation/holdout/metrics.json)

The follow-up uses a small, separate in-process posting simulator. It changes one of five controls, with two possible values and three test inventories. These 30 candidates represent ten related configurations. They are not 30 independent repositories. Seed 73952 shuffles the order. The full suite includes ordinary debit, timeout, insufficient funds and confirmed replay. The two limited inventories omit different checks. Four requirements are marked critical to stress the first-test ranking.

The program records the predictions and source fingerprints before computing full outcomes. It then runs the four behaviors and an exact-balance boundary against each variant. An oracle failure marks a defective candidate. The analyst sees candidate results and the configuration diff, never the subsequent oracle outcomes. The generator and oracle belong to this project. This is an automated holdout-style exercise, not an independently administered blind study.

| Result | Count | Interpretation |
| --- | ---: | --- |
| CI detected defects | 8/15 | A candidate test failed |
| Release rules flagged defects | 14/15 | The policy requested review |
| Safe changes flagged | 10/15 | All had incomplete direct coverage |
| Missed defect | 1/15 | Candidate 4 rejected a payment equal to the balance |
| Rules selected a defect-revealing first test | 2/16 | Eligible green runs with missing checks |
| Local Qwen Coder selected a defect-revealing first test | 2/16 | Same 16 candidates |

No improvement in first-test selection was demonstrated. The model cannot change the release verdict by design. The results point to a specific improvement for a future evaluation, an explicit requirement for a payment equal to the available balance. Preserve this run as a baseline and use fresh examples to test changes. A follow-up with another reviewer should independently label new PRs, record review time and disagreements, and separate tuning examples from held-out examples.

## Reproduce

Run from the repository root after installing the pinned environment. The commands write under .local by default and preserve the recorded study. Without models they exercise the rules only. To repeat the local model comparisons, the named models must already be installed in a loopback Ollama instance. Model digests and raw structured responses for v1 are in predictions.json. Model runtime and latency may differ across machines.

```sh
.venv/bin/python benchmark.py
.venv/bin/python holdout.py
.venv/bin/python benchmark.py --models qwen2.5-coder:3b qwen2.5:3b
.venv/bin/python holdout.py --model qwen2.5-coder:3b
```
