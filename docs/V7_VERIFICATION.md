# v7.0.0-rc.1 · Local verification

[Review all 42 improvements](V7.md) · [Reproduce the run](VERIFY.md) · [Machine-readable record](../evaluation/v7.0/verification.json) · [Publication review](PUBLICATION.md)

**1,161 test executions passed locally. Zero failures, errors or skips.** Counts describe one run. Repeated runs and extra workloads do not inflate the total.

| Suite | Executions |
| --- | ---: |
| Python, including storage and policy tests | 815 |
| Java, including REST Assured | 14 |
| Chromium | 108 |
| Firefox | 108 |
| WebKit | 108 |
| Playwright API contracts | 8 |
| **Total** | **1,161** |

The browser check matches test names and files across engines. The [quick command](../scripts/verify.py) runs a 408-test Python subset. It also checks the TypeScript planner against 8,192 Python configurations, covering every combination of exclusions for twelve probes in two assertion modes.

## Release checks outside the total

| Check | Observation |
| --- | --- |
| Evidence integrity | [Seven verdicts](../evaluation/v7.0/verdicts.json) reproduce from the actual providers. All ten required cases have omission tests. A valid $25 retry under a high-value name cannot substitute for that payment. |
| Real API and storage | The new trace exercises the local bank provider, worker thread, PostgreSQL write and read-back, collector and policy. The [review journal](INTAKE.md) exercises stale writes, role separation, blocked dependencies and historical reads. |
| Payment durability | The [live drill](LEDGER.md) matched the saved PostgreSQL results. The provider worker exits while PostgreSQL remains available. |
| Application accessibility | 276 scans across 69 routes or states in two themes at 390 and 1360 pixels. No violations were reported. The [contrast check](../scripts/contrast.cjs) samples text where automated inspection needs a rendered background. The minimum sampled ratio across 370 dashboard measurements was 5.148 to 1. |
| Offline tour | Ten views at three widths in two themes. Script errors, HTTP activity, overflow and accessibility are checked. The browser tests also read back tagged PDF structure from both export paths. |
| Mutation controls | Six Python and nine Java mutations detected. The separate [test research matrix](RESEARCH.md) measures a different set of ten faults. |
| Service checks | MCP verified nine permitted reads and eleven denials. Redis delivered and consumed a wake-up. A private restore compared table contents and evidence integrity. |
| Earlier release experiments | Both supported encodings still detected 102/102 known breaks and cleared all 84 compatible examples. The separate Dispatch replay matched 48/48 cases and kept eight review controls open. |
| AI inference | 96 generations on two local models, then offline replay from saved first replies. The matched study found 4/8 exact on the initial 27B condition and eight format failures on 3B. No new hosted replies were collected. |
| Human experiment | Both assignment orders, consent, withdrawal, validation, scoring and ten answer keys are tested. No participant data is included. |

The local CI rehearsal reran the complete browser matrix, checked the original candidate evidence identity and verified the retained ZIP byte for byte. It used synthetic workflow identifiers. The separate full run includes the recovery workload. The [record](../evaluation/v7.0/verification.json) preserves the full-run stage timings and the additional quick-run sweep separately.

The Docker rehearsal used a temporary VM and a dedicated database volume. The dashboard started, served 15 routes including the four new workspaces, ran a live PostgreSQL trace and reproduced the local contract and adversarial results. After a stop and restart the same checks passed again. The application fingerprint matched the native build.

## What changed during testing

The original omission and substitution reproductions both passed the runner. The registry now forces review in both cases. Hardening also prevents a generic project import from claiming the built-in recovery or Java review identity. Changing a collector's mode, omitting a timestamp or adding an unknown impacted requirement now blocks a current assessment.

The frozen adversarial study detected a source change during development. The original proof module was restored byte for byte. The new binding check lives in the registry. The earlier arena and benchmark verifiers use [the actual historical inputs](../evaluation/history/v5.1/README.md) for their stored runs. New measurements use the current code.

A browser test originally matched both an application warning and the framework's route announcer. The assertion now checks the warning within the main region. All engines execute the same scenario. No tests were disabled.

## Limits

These are local executions with isolated services. The GitHub transport fixtures and a local Actions rehearsal do not establish a successful hosted workflow. The study has no human outcomes. The PDF has structural and rendering checks, with independent assistive-technology review still open. A small synthetic model evaluation, payment simulation and local throughput sample do not establish production reliability.
