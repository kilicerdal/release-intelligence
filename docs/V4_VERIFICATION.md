# Verification · Release Intelligence v4.0.0-rc.1

Historical record · [Current v4.1 verification](V41_VERIFICATION.md) · [Original file checks](../evaluation/history/README.md)

Local results recorded December 26, 2026. This is an independent engineering exercise using synthetic transactions. The recorded traces come from the local lab. No employer or customer data was involved.

[Local walkthrough](http://127.0.0.1:3000/lab) · [Phase-by-phase implementation](V4.md) · [Recorded evidence](../evaluation/v4/manifest.json) · [Reproduction notes](V4.md#reproduce-locally)

## What changed the decision

In case 8, the standard replay of a settled payment succeeds twice. It misses the fault. Using one payment with two lost confirmations instead gives HTTP 504, 504 and 200. The receipt belongs to that payment. One posting is recorded. A $1,000 account ends at $950 for a $25 payment. The missing balance assertion is decisive.

![Three builds and the individual checks for the same payment](../showcase/test-replay-v4.png)

The reduced property-test witness adds a useful qualification. A **single lost confirmation, followed by a success and another submission**, also exposes the variant. A one-cent payment suffices. The seeded implementation charges again on the third attempt. Two timeouts were necessary for discovery within the original seven offered tests. They are not necessary over all possible event schedules. Compare [the reduced input](../evaluation/v4/properties.json) with [the original replay](../evaluation/v4/observations.json).

## Local checks

| Check | Result | Boundary |
| --- | --- | --- |
| Production build, TypeScript, Ruff, Prettier, dependency check | Passed | Local macOS build |
| Python | 193 passed, including 60 release-lab tests | Includes checks for changed artifacts and reviewer permissions |
| Chromium | 46 passed with disposable practice reviews enabled | Includes 8 portal client fixtures, keyboard review and practice receipt download |
| Java | 14 passed | 4 payment checks, 8 compatibility cases, 2 validator tests |
| Generated drafts | 1 pytest, 1 Playwright and 1 REST Assured draft passed separately | Case 8, repaired service. No generated source was promoted into the permanent suite |
| Mutation testing | 6 of 6 seeded Python variants and 9 of 9 generated Java mutations detected | Selected Python payment functions and Java receipt validator only |
| Accessibility | 30 axe scans across 15 routes at two widths, zero reported violations | Gradient text received a separate rendered-background check. Physical devices and screen readers remain unverified |
| Responsive layout | Six lab views at 320, 390, 768 and 1360 pixels, no page-level overflow | Wide tables scroll within their labeled containers |
| Clean installation | Fresh Python environment, npm ci, production build, private empty PostgreSQL, local review through receipt passed | Separate loopback ports, preinstalled browser, external browser requests blocked. Dependency installation needed package access |
| MCP | 3 allowed tool calls and 11 denials using a real stdio client | Only the read-only synthetic export was in scope |
| Presentation | 19 captioned chapters, 1440 × 900, 3 min 1 s, full decode passed | Silent browser recording. The review is a demonstration |
| Original green-build control | 9 candidate checks passed. Separate timeout diagnostic failed as intended | The diagnostic is checked for the precise missing $25 |

The [verification snapshot](../evaluation/v4/checks.json) records the counts and local reproduction boundaries. The hosted workflow was extended but has not been run on GitHub. No pull request, public repository, tag or deployment was created.

## AI experiment

Each strategy can select one additional test per case. The [protocol](../evaluation/v4/protocol.json) fixes the input fingerprints and strategies. The [predictions](../evaluation/v4/predictions.json) and protocol were [sealed](../evaluation/v4/seal.json) before running the separate scorer. Results were recomputed from the saved predictions and the executable API. File hashes allow local drift checks. Anyone who can rewrite the bundle and its hashes can replace the record, so independent custody would be required for an adversarial study.

| Strategy | Discoveries / all | / defective | / detectable | Wins / losses against rules | Additional tests on 11 complete safe inputs |
| --- | --- | --- | --- | --- | --- |
| Rules | 9/28 | 9/14 | 9/11 | Reference | 11 |
| Qwen2.5 Coder 3B | 3/28 | 3/14 | 3/11 | 1 / 7 | 1 |
| Qwen3.5 27B | 3/28 | 3/14 | 3/11 | 0 / 6 | 3 |
| 27B with rules fallback | 9/28 | 9/14 | 9/11 | 0 / 0 | 11 |
| Selective second opinion | 9/28 | 9/14 | 9/11 | 0 / 0 | 11 |

The 3B model gave four accepted picks, 22 unrelated citations and two unsupported selections. The 27B model gave eight accepted picks, four abstentions and 16 unrelated citations. Two accepted larger-model suggestions missed defects. An accepted response is a structurally supported recommendation. Correctness depends on execution.

The 3B model used structured output. Schema-constrained generation failed with HTTP 501 on the 27B runner, so the run continued in plain-text mode under the same application validator. This difference limits direct comparisons. First calls included compatibility and loading costs. Median model time was 933 ms for 3B and 8,183 ms for 27B. The corresponding p95 values were 996 ms and 9,317 ms. Selective review would request eight second opinions. Its outcomes use the already collected outputs. It was not a separately timed deployment.

Four inputs have incomplete evidence. Cases 4 and 25 lack the relevant offered test and case 21 requires a one-cent probe outside the catalog. Incomplete inputs remain in the denominator. An additional request on a safe change is a measure of possible review work, separate from an incorrect decision to hold. Inspect [case-level results](../evaluation/v4/metrics.json) and [failed fields](../evaluation/v4/oracle.json).

Twenty inputs were already inspected in earlier work. Eight additional authored inputs exercise four families, including a payment boundary outside the limited catalog. Cases are related, intentional, and too few for a model ranking or business impact estimate. The [four-case pilot](ai-roadmap/local-trial.json) used a different prompt and remains separate. No paid model API was invoked. ChatGPT, Codex, Claude and GitHub Copilot manual-import tests use constructed replies. Live hosted product performance is unknown.

## Failure and recovery

- **Process stop.** A disposable PostgreSQL worker committed the full $1,000 posting and an outbox entry before exiting with code 73. A new process finished reconciliation in 353.22 ms. A repeated request left one posting, zero remaining and two distinct outbox events.
- **Event order.** Six deliveries include four duplicates. The settled event arrives first. The projection remains terminal. Delivery offsets are simulated.
- **Rollback.** A premature constraint failed. The resumed backfill changed one record and a second run changed zero. A deliberate one-cent drift was detected. Restoring to a fresh database took 91.85 ms. Wallets, payment IDs, postings, event and receipt records matched the pre-migration fingerprint.
- **Load.** A 24-payment sequence, 120-attempt retry storm and a separate 48-request ingestion burst preserved the checked invariants. The stalled consumer and offline model are controlled simulations. The [four-run comparison](../evaluation/v4/bands.json) uses three calibration runs and a separate validation run. The alert line is twice the median baseline p95, a local heuristic. All three validation readings fell within their bands.
- **Policy.** A balance requirement adds two holds, one useful and one unnecessary. A 24-hour limit alone adds two unnecessary holds. Ages and omissions are simulated. The immutable test discoveries are from the recorded study.
- **Rollout.** Four scenarios per version. The candidate returns HTTP 200 on the repeated-timeout case despite a balance mismatch. The application recommends a human hold or rollback review. It has no deployment authority.

These [rehearsals](../evaluation/v4/drill.json) do not measure production capacity, distributed consensus, host power loss or operator response. The database cluster and reviewer data remain separate. Repeated receipt requests re-execute the scenario, and the exported receipt is a local practice record.

## Acceptance still requiring independent evidence

The [challenge kit](../examples/challenge/README.md) includes a separate service, two reviewer arms, a commitment protocol and an independent minute-by-minute oracle. The automated rehearsal exercises missing responses, a witnessed defect and changed-input rejection. A different engineer still needs to supply a genuinely unseen change and reviewers must complete the exercise without coaching. Live hosted interactions, independent time savings and production readiness remain unverified.
