# Engineering decision records

These decisions describe the v5 review candidate. The links point to implementations, counterexamples and the checks that would justify revisiting each decision.

| Decision | Constraint | Consequence |
| --- | --- | --- |
| [001 · Approval evidence](#001--require-direct-evidence) | Passing jobs can hide untested behavior | Some successful builds remain unresolved |
| [002 · Portable review](#002--share-the-replay-model) | A first-time reviewer may have no developer tools | Browser simulation needs an executable parity test |
| [003 · Model comparison](#003--separate-suggestions-from-authority) | Model output and availability vary | Preserve first responses, including format failures |
| [004 · Risk scoring](#004--show-review-priority-separately) | Evidence quality and urgency answer different questions | The score never approves a release |
| [005 · Scale measurement](#005--measure-verified-pages) | Faster queue reads can return incorrect records | Check results against an independent calculation from the fixture rules |

## 001 · Require direct evidence

**Accepted.** In the [Northstar case](../STUDIO.md), three passing tests execute the edited line. None exercises a lost confirmation followed by a retry. An approval rule based on the line hit or successful job would miss the second debit.

Keep the [coverage assessment](../../intelligence.py) tied to the requirement, tested revision and observed assertions. The [public snapshot](../PUBLIC_REVIEW.md) has useful job and file history but lacks the assertion record. Keep its insufficient-evidence verdict outside the review database. The separate [archive importer](../../github_import.py) can associate richer evidence with a candidate.

**Trade-off.** This excludes useful workflows which supply only a pass indicator. Extend eligibility when a producer can identify its tested checkout and connect its assertions to the behavior. Test a mismatched checkout and a rerun with missing outputs before admitting a new producer.

## 002 · Share the replay model

**Accepted.** A repository visitor should be able to inspect the bug without a database or an account. A screenshot cannot answer what happens at $500.01. A hosted application would require maintaining writable infrastructure.

Bundle the same [React tour](../../app/studio/Studio.tsx) and [integer-cent model](../../app/studio/model.ts) into one HTML file. The server retains the real review queue and provider execution. The file has a separate header and omits server links. A portable vote disappears on reload.

**Trade-off.** The TypeScript model can drift from the Python services. The [parity check](../../tests/test_studio.py) compares intermediate states across 312 combinations. Revisit the split if settlement needs concurrent clients or external state the browser cannot represent.

## 003 · Separate suggestions from authority

**Accepted.** A test recommendation may be executable even when its explanation cites irrelevant code. A plausible answer can also arrive in an unusable format. The [earlier citation example](../STUDY_V41.md) and [Rainline format failure](../TRIALS.md) exercise different failure modes.

Record one response per participant under a fixed prompt and scoring rule. Preserve separate cohorts when later assistants become available. [Score](../../assurance/trials/score.py) choices against executable examples. Keep practice imports separate from recorded results and the release policy. Leave unmeasured costs and times unknown.

**Trade-off.** A strict batch rejection sacrifices information about individual choices. A repair parser would change the experiment. Register that as a separate evaluation before comparing it on fresh inputs. Comparing provider latency requires the same timing boundary and repeated measurements.

## 004 · Show review priority separately

**Accepted.** A reviewer needs to know what to inspect first. A calibrated chance of a production incident would require outcome data that the six synthetic revisions cannot provide.

Use a [capped, additive score](../SIGNALS.md) with drill-down to attempts and contract findings. Keep the baseline fixed for the trend and make the selected pair explicit for directional comparisons. Preserve the [independent evaluation](../INDEPENDENT.md) of the frozen contract screen. The first version flagged all 84 compatible changes. The repaired checker validates each possible value for supported finite schemas, clearing all 84 while retaining all 102 breaks. These known cases cannot establish production reliability.

**Trade-off.** Caps hide further increases in a category. Inspect the underlying counts even when the score stays flat. Before tightening a release rule, benchmark a candidate checker on newly held examples and report false alarms alongside misses.

## 005 · Measure verified pages

**Accepted.** Reviewers need the correct page and ordering as the history grows. A fast query that loses entries would produce misleading throughput.

The [benchmark](../BENCHMARKS.md) exercises the PostgreSQL review index at three history sizes and three concurrency levels. Validate each returned page against an independent calculation from the fixture rules and publish individual samples with the workload. Run a fresh measurement in an isolated database during full verification.

**Trade-off.** A local read workload omits browser rendering, network hops and competing writes. Treat timings as observations. Revisit deployment sizing with a representative environment, mixed traffic and a defined latency objective.
