# Release signals

[Risk timeline](http://127.0.0.1:3000/signals) · [Comparison](http://127.0.0.1:3000/signals#compare/R3/R4) · [Recorded evidence](../evaluation/signals/report.json) · [Reproduction tests](../tests/test_signals.py)

A developer changes the debit key to stop duplicate postings. Three more tests now pass. Is the repair complete?

Start the [local application](../README.md#try-it-locally), open **Release signals** and compare R3 with R4. The dashboard reads the local evidence file. It never changes a release decision, contacts a provider or requires a model.

## Follow the repair

1. In **Risk timeline**, select R3. Click **Breaking changes** to inspect the request and response contract. Existing clients face a required channel, a lower payment limit and a weaker receipt ID guarantee. Both R3 and R4 include these breaks against R1. Switch **Contract reference** to the selected base to see the difference between the chosen revisions instead.
2. In [Compare](http://127.0.0.1:3000/signals#compare/R3/R4), select **Lost confirmation**. A $25 payment leaves $950 in R3 and $975 in R4. Turn off **Changes only** and select **Above half**. A $500.01 payment leaves the correct $499.99 in both versions. The expected response is HTTP 200, yet each retry returns 409.
3. Open [Failures](http://127.0.0.1:3000/signals#failures/R3/R4). The two high-value cases account for ten failed attempts. Inspect the proposed explanation, the first affected snapshot and the experiment. Compare R5 with R6 to see the result of looking up the earlier debit before checking available funds.
4. In [Reruns](http://127.0.0.1:3000/signals#stability/R3/R4), inspect attempts 2 and 3. A receipt arriving at 47 ms misses a 40 ms deadline. One arriving at 26 ms succeeds. Inspect R5 and select **Receipt visibility** again. With 80 ms available, the same five arrivals all succeed.

Changing either selector updates the URL. Selecting the opposite revision swaps the two. Browser history restores each pair. **Download JSON** includes every attempt, score contribution, failure signature and directional contract comparison.

## Evidence and scoring

The six [synthetic commits](../examples/signals/history.json) describe a controlled release story. R1–R6 are local labels. The snapshot digest covers the parent digest, scenario configuration, declared contract and Python provider source. It is a content fingerprint for the exercise. No Git commits or production incidents are claimed.

| Revision | Provider | Client contract | Receipt deadline | Score |
| --- | --- | --- | ---: | ---: |
| R1 | [Reconcile first](../bank/repaired.py) | Reference | 80 ms | 0 |
| R2 | [Attempt key](../bank/settlement.py) | Reference | 80 ms | 45 |
| R3 | Attempt key | Required channel | 40 ms | 85 |
| R4 | [Stable key](../bank/previous.py) | Required channel | 40 ms | 70 |
| R5 | Stable key | Optional channel | 80 ms | 30 |
| R6 | Reconcile first | Optional channel | 80 ms | 0 |

The [runner](../assurance/signals/replay.py) executes eight settlement cases five times each against all six snapshots. Each starts with a separate $1,000 account. The resulting 240 observations come from the Python provider functions. The 30 receipt checks use a separate virtual clock. JSON client declarations are illustrative specifications evaluated independently. They do not intercept provider calls. The case history is independent of the nine original candidate checks.

The [index](../assurance/signals/analysis.py) assigns points for review priority. Weights reflect design choices. They have no empirical calibration as incident probabilities.

| Signal | Points per finding | Cap |
| --- | ---: | ---: |
| Consistently failed test | 15 | 45 |
| Breaking declaration against R1 | 10 | 30 |
| Intermittent test | 10 | 10 |
| Incomplete evidence or a contract item requiring review | 15 | 15 |

Multiply each count by its weight, apply its cap, then sum. R4 has two consistent failures, three contract breaks and one intermittent test. That gives 30 + 30 + 10 = 70 points. Changing the comparison base changes the displayed difference, while the reference contract remains R1. A zero score only means these checks found no issues. The existing release policy remains authoritative.

## Run locally

Use the project Python environment. These commands need no database, API keys or network.

```sh
.venv/bin/python -m assurance.signals verify
.venv/bin/python -m pytest -q tests/test_signals.py
.venv/bin/python -m assurance.signals stability examples/signals/attempts.json
.venv/bin/python -m assurance.signals contract examples/signals/baseline.json examples/signals/required-channel.json
```

The verifier recomputes and compares the entire report. To inspect a new result without replacing the recorded evidence, run `.venv/bin/python -m assurance.signals report` and redirect stdout to a new local file. Browser coverage lives in [the signals suite](../e2e/signals.spec.ts).

### Screen other client contracts

**Finite request and response checks.** On the 186 [upstream regression examples](INDEPENDENT.md), the original strict screen flagged every change. The current version identifies all 102 breaks and clears all 84 compatible changes. Open the [contract view](http://127.0.0.1:3000/signals#contract/R3/R4) and compare **False alarm** with **Real break** under the selected revisions. These examples use public schemas and are separate from the synthetic timeline.

The [comparator](../assurance/signals/contracts.py) accepts two local OpenAPI 3.0 or 3.1 JSON files in old-to-new order. Append `--strict` to return exit code 1 for any breaking or review item. Code 0 means no such item was detected. A malformed invocation, unreadable input or detected data error returns 2. Without strict mode, a successful comparison prints the findings and returns 0.

- Old client requests must remain valid. Newly required fields, narrower ranges and smaller request enums can break clients.
- New responses must fit old readers. Removing a guaranteed field or widening the possible response values can break clients.
- The tool checks operations, response codes, media types, parameters, request bodies, object properties, array items, types, enumerations, nullable flags and common size and numeric bounds. It follows local JSON pointers. It never retrieves external references.
- The checker expects valid specifications. It is a targeted compatibility screen. Recursive schemas, composition and unsupported references can produce review findings. Changes in security behavior, vendor extensions, dynamic schemas, server defaults and arbitrary JSON Schema interactions need separate review. New optional fields assume tolerant readers unless a closed response schema explicitly rules them out.

For OpenAPI 3.1, an old request or new response restricted to `enum` or `const` can be tested directly against the receiving schema. Only reachable values count. The checker reports the first rejected position and rule. Unsupported finite comparisons still require review. The [implementation and limits](INDEPENDENT.md#how-the-comparison-works) cover numeric equality, nested objects, arrays and dialects.

Compare the [reference](../examples/signals/baseline.json), [breaking proposal](../examples/signals/required-channel.json) and [compatible extension](../examples/signals/extended.json) in both directions. The dashboard can compare any pair drawn from these versions.

### Investigate reruns and failure clusters

For your own reruns, use the [attempt format](../examples/signals/attempts.json). Supply a nonempty array of rows with exactly five fields. Use `revision`, `environment` and `test` to identify comparable results, including the test parameters in the test ID. Number each group from one using a contiguous integer `attempt`. Set `outcome` to `pass`, `fail`, `skip` or `error`. Duplicate or missing attempt numbers cause a validation error.

The analyzer keeps profiles, revisions and test IDs separate. A mix of passing and failing outcomes signals intermittent behavior. Skips and errors never count as assertion failures or bridge two otherwise nonadjacent attempts. A single conclusive attempt, or an incomplete series without a mixed outcome, is insufficient evidence. The illustrative receipt schedule deliberately varies delivery timing. It demonstrates sensitivity to timing rather than estimating a production flake rate.

The payment replay groups failures by the exact failing assertion set and a recognized symptom. Failed attempts and distinct test IDs are shown separately. The first observed revision starts the current consecutive sequence of the same signature. A symptom can have multiple causes. The suggested experiments must be run before attributing an incident to a change.
