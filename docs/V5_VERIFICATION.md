# Release Intelligence · 5.0.0-rc.1

**Historical candidate.** The [second candidate](V5_RC2_VERIFICATION.md) fixes the 84 false alarms reported here. The original study and counts below describe RC1.

**799 passed · 0 failed · 0 errors · 0 skipped** in the local test suites. This counts each browser execution once. GitHub publication and hosted checks remain pending.

[Start the tour](../demo/interactive/index.html) · [The 90-second walkthrough · archive](MEDIA.md#release-intelligence-v5) · [Transcript](../showcase/Release-Intelligence-v5.md) · [Sample PDF](../showcase/Northstar-v5.pdf) · [Verification data](../evaluation/v5.0/verification.json)

## A short review

1. Open the portable file. Choose **Guided review** and **QA engineer**. Vote. Select the $500.01 retry. Two builds fail with one symptom. Add the $25 retry and check the distinct fault count.
2. Switch to **Developer**. Inspect where each build checks available funds. Use **Executive** to compare the customer outcomes and prepare a brief.
3. In the [full application](../README.md#try-it-locally), inspect [R3 and R4](http://127.0.0.1:3000/signals#compare/R3/R4), [the false alarm on change 7](http://127.0.0.1:3000/trials#cases/7) and [public PR #41](http://127.0.0.1:3000/source). The examples come from different sources. Each page describes what the evidence can establish.

## The twenty improvements

The table covers the v4.3 through v5.0 plan. The versions are development milestones in one local candidate. No intermediate GitHub tags were created.

| # | Capability | What to inspect |
| ---: | --- | --- |
| 1 | Zero-install tour | [One offline HTML file](STUDIO.md) and a [nested-path rehearsal](../e2e/launch.spec.ts) in three browsers. **Public deployment pending.** |
| 2 | Real GitHub review | [Four files and two successful jobs](PUBLIC_REVIEW.md) from a different repository. The checkout and executed assertions remain unverified. |
| 3 | Actions evidence and badges | [Run summaries and badge generation](LAUNCH.md) use the actual repository. **First hosted run pending.** |
| 4 | Independently sourced evaluation | [186 new upstream cases](INDEPENDENT.md) scored after predictions. Public labels preclude a claim of independent blinding. |
| 5 | Multi-assistant trial | [Six first responses](TRIALS.md) across three archived collections. Browser and desktop comparisons preserve the earlier results. |
| 6 | Interactive architecture | [Play or step through](STUDIO.md) the policy path, optional AI path and metadata-only stop. |
| 7 | Risk history | [Six synthetic revisions](SIGNALS.md) include 240 provider executions and 30 virtual-clock observations. |
| 8 | Explainable scoring | [Inspect R4](../showcase/signals-v5.png). Every factor shows its count, weight, cap and contribution. |
| 9 | Mutation explorer | [Seven selectable probes](BENCHMARKS.md) change the surviving set from five to zero. Inspect Java PIT operators independently. |
| 10 | Accuracy, timing and cost | [Recorded trial results](../evaluation/trials/report.json) show credit by case, batch duration and API charge where measured. |
| 11 | OpenAPI compatibility | [Directional JSON comparisons](SIGNALS.md#screen-other-client-contracts) cover requests, responses and unsupported changes. |
| 12 | Flake and regression history | [Compare receipt deadlines](SIGNALS.md#investigate-reruns-and-failure-clusters). Identical arrival times can give different outcomes under different deadlines. |
| 13 | Failure investigation | [Inspect a failure cluster](http://127.0.0.1:3000/signals#failures/R3/R4) by assertion signature, affected tests and first observed revision. Suggested causes need confirmation. |
| 14 | Candidate comparison | [Compare revisions](http://127.0.0.1:3000/signals#compare/R3/R4), swap direction and include unchanged failures. |
| 15 | Guided onboarding | [Vote, investigate and prepare a brief](../e2e/perspectives.spec.ts). End the guide without erasing a vote. |
| 16 | Role-specific review | [Executive, developer and QA views](STUDIO.md#choose-a-perspective) share a payment. The selected regression set survives role changes. |
| 17 | Film | [90 seconds · archive](MEDIA.md#release-intelligence-v5) of actual UI states, on-screen captions and a [reproducible capture](../scripts/flagship.cjs). |
| 18 | Repository presentation | [README](../README.md) opens with a decision, a portable exercise and links to the evidence. |
| 19 | Engineering decisions | [Five records](decisions/README.md) document alternatives, costs and triggers for revisiting the choices. |
| 20 | Scale benchmark | [1,728 verified reads](BENCHMARKS.md#queue-scaling) across three history sizes and three reader counts. Timings describe a local workload. |

## Test accounting

| Suite | Executions | Scope |
| --- | ---: | --- |
| Python | 513 | Providers, API, evidence, policy, replay, studies and packaging |
| Java | 14 | Payment and receipt contracts plus the legacy validator |
| Browser UI | 264 | 88 scenarios per engine in Chromium, Firefox and WebKit |
| API contracts | 8 | HTTP-only Playwright project, run once |

The first integrated run found that inserting commands changed keyboard navigation. Restoring the original leading choices fixed the regression. The [same test](../e2e/system.spec.ts) passed in all three browsers on the rerun. The nine checks in the teaching example, its separate intentionally failing diagnostic, the quick subset and repeated verification runs are excluded from the total above.

## Additional verification

- The full gates killed six Python and nine Java mutations. The engineering exercises covered four fault drills, three delay controls and 27 reservation traces. The database restore reconciled 25 analyses, 282 artifacts and 12 decisions. The crash, event ordering, migration and restore rehearsal passed all three workloads.
- All 176 automated full-app scans reported zero violations. The browser sampled 298 text regions across the 32 screens with unresolved contrast. The lowest measured ratio was 5.148 to 1. The separate portable audit covered 60 layouts with no script errors, HTTP requests, overflow or reported violations. Its six contrast follow-ups sampled 96 text regions. The lowest measured ratio was 5.604 to 1.
- A disposable Linux container build and restart preserved the PostgreSQL cluster identity and generated password. Nine HTTP endpoints responded on both starts. The revision matched the local app, and rebuilding the HTML inside the container reproduced the saved file.
- The silent film decodes to 2,160 frames at 24 frames per second. The [transcript](../showcase/Release-Intelligence-v5.md) links to the one-page sample. The [reproduction guide](VERIFY.md) explains the local checks, evidence files and source archive.

## Limits for review

- The score prioritizes work. It has no calibration against incident probability. The strict contract screen flagged all 84 compatible upstream examples as well as the 102 breaks. Review findings individually.
- Rainline is a controlled eight-change exercise. Each assistant supplied one batch. There was no outside evaluator, equal-latency comparison or measurement of subscription costs.
- The earlier [Orca exercise](ACCESSIBILITY.md) has a narrower scope. Automated checks cannot establish accessibility for all users. The PDF is untagged. Its findings also appear in HTML.
- The public example cannot establish this repository’s hosted CI status. [Publication](LAUNCH.md) is a separate decision. Local tests do not establish production capacity.

[Reproduce the suite](VERIFY.md) · [Previous local candidate](V42_VERIFICATION.md)
