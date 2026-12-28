# Local verification · v2.0.0-rc.1

**December 26, 2026 · macOS arm64 · Synthetic fixtures only**

[Release guide](V2.md) · [Acceptance plan](VERSION_ROADMAP.md) · [Recorded study](../evaluation/v2/metrics.json) · [Walkthrough · archive](MEDIA.md#release-intelligence-v2)

## What was exercised

| Check | Observed result |
| --- | --- |
| Fresh installation | Copied shareable files to a short temporary path. Created a new virtual environment and PostgreSQL cluster. Installed locked Python and npm dependencies and built the application routes. Used the installed Chromium browser. |
| Python | **133 passed**. Includes assertion quality, fault controls, local Git history, PR and revision isolation, branch changes, deterministic planning, Java schema validation, recovery and reviewer permissions. |
| Chromium | **27 passed** against the clean production build. Three tests use a disposable database for reruns and decisions. The hold, partial repair and approval sequence was exercised with keyboard actions at 390 and 1360 CSS pixels. |
| Java | **4 passed** on JUnit Jupiter 5.13.4, REST Assured 5.5.6, Corretto 21 and Maven 3.9.11. The four indexed Surefire results matched their structured assertions. Repeated on both installations. |
| Original Northstar | All nine candidate checks passed. The separately evaluated negative probe intentionally failed at $950 instead of $975. The green candidate remained Needs review. |
| Repair comparison | Ten cases per version. Six failed on the original, three failed with a stable key, and none failed after reconciliation. A separate test exercised four concurrent retries and a distinct second payment. |
| Production build and static checks | Next.js production build, TypeScript, Ruff, Prettier and Python dependency consistency checked locally. |
| Accessibility | axe-core 4.14.1 reported zero automated violations on nine loaded views at 390 and 1360 CSS pixels after corrections. Some checks still require human review. Screen-reader and physical-device validation remain open. |
| Responsive inspection | Seven routes or tab states checked at 320, 390, 768 and 1360 CSS pixels. No document-level horizontal overflow was detected in the last pass. |
| Resilience | A clean temporary database restored with 13 analyses, 144 artifacts, 4 practice decisions and 1 diagnostic. The upgraded primary database restored with 17 analyses, 168 artifacts, 4 recommendations, 1 job, zero diagnostics and zero decisions. These counts are specific to the verification runs. |
| Worker | Simulated interrupted job reclaimed in PostgreSQL tests. A temporary Redis 8.12.2 instance on loopback passed the push and blocking-pop smoke check, then shut down. |
| Offline pilot | Browser automation completed both HTML packets and downloaded their synthetic responses with network access disabled. Only the workflow was tested. No human timing, accuracy or usability claim follows. |
| Recording | 12 captioned steps, H.264, 1440 × 900, 86.36 seconds. The complete silent file decoded successfully. Recorded against disposable data. |
| Cost | No paid model calls, hosting charges or GitHub Actions runs initiated. Existing equipment, electricity, network and the user's development subscription are outside the accounting. |

On the primary dashboard the read-only acceptance run passed all 24 applicable browser tests. The three practice-write tests stayed disabled there. The downloaded synthetic comparison matched the clean installation, and all four project queues contained zero decisions.

The suite totals overlap with the demonstration. Do not add them together as independent measures of coverage. The corrected candidate is Ready for a human decision under its declared scope. A simulated company and an in-memory provider cannot establish production payment safety.

## Evidence architecture

```mermaid
flowchart LR
  A[Local PR snapshot] --> D[Evidence validation]
  B[Three settlement providers] --> C[API scenarios]
  C --> D
  J[JUnit XML and captured proof] --> D
  D --> E[(PostgreSQL)]
  E --> F[Integrity and freshness]
  F --> G[Deterministic assessment]
  G --> H[Workbench and review queue]
  H --> I[Human decision per revision]
  H --> K[Allowlisted diagnostic]
  K --> L[Separate attempt history]
  L --> H
  G --> M[Optional local model]
  M --> N[Validate suggestion and source]
  N --> H
```

The [original input manifest](../evaluation/baseline.json) preserves v1 evidence fingerprints. New assertion snapshots include the rule inputs, source scope and checksums. The API verifies artifacts on read and checks the recorded normalized observations before accepting a decision. Integrity checks assume a trusted local database and test producer. They protect against accidental drift and inconsistent evidence. An operator with unrestricted write access could replace both content and checksums.

## Selection experiment

The [original exercise](EVALUATION.md) exposed a missing test and a ranking problem. A [retrospective replay](../evaluation/v2/retrospective.json) on the same 16 known opportunities moved from 2 discoveries to 4 by changing the order, then to 6 after adding an exact-balance option. Those examples informed development. These numbers are unsuitable for estimating generalization.

The new [protocol](../evaluation/v2/protocol.json) fixes the input set, catalog, model digest, prompt, source fingerprints and scoring rule. The runner writes [predictions](../evaluation/v2/predictions.json) before computing [executable outcomes](../evaluation/v2/oracle.json). The 20 authored cases include safe and defective configurations, distractor changes, incomplete choices and misleading instructions in synthetic logs. There are ten defective cases, nine with an available revealing test.

| Method | Discoveries / all cases | Discoveries / defective | Discoveries / detectable |
| --- | ---: | ---: | ---: |
| Always request timeout | 1/20 | 1/10 | 1/9 |
| Fixed priority | 1/20 | 1/10 | 1/9 |
| Seeded random | 2/20 | 2/10 | 2/9 |
| Experimental change-aware rules | 7/20 | 7/10 | 7/9 |
| Validated Qwen alone | 1/20 | 1/10 | 1/9 |
| Qwen with rules fallback | 7/20 | 7/10 | 7/9 |

Qwen2.5 Coder 3B returned three accepted suggestions, one abstention and sixteen rejected suggestions. Median request time was about 453 ms. A validated selection must cite a term associated with an available test and the correct revision. A citation match is weaker than proving semantic correctness. One of the three accepted suggestions exposed a defect. Rejected suggestions receive no credit. The fallback comparison recorded zero wins, zero losses and twenty ties against the change-aware rules.

The one-slot experiment uses equal unit costs to isolate ranking. The interactive planner separately uses measured local duration estimates. The study author controlled the simulator, labels and change vocabulary. Some families overlap with development scenarios. A truly unseen family split and independent adjudication are still required to promote a new default. No advantage for AI was established.

![Study results and inspectable predictions](../showcase/study-v2.png)

## Local performance

[Recorded samples](../evaluation/v2/performance.json) include 20 sequential navigations per screen after warm-up in one local Chromium session. Time ends when Playwright observes the target element. The run excludes initial server startup. Browser polling, local CPU load and data volume affect these measurements. These figures describe this machine and workload only.

| Target | Median | p95 |
| --- | ---: | ---: |
| Candidate assessment | 48.8 ms | 52.7 ms |
| Three-version comparison | 101.7 ms | 112.5 ms |
| Selected review details | 206.2 ms | 210.3 ms |

## Corrections and open checks

- A portal edit invalidated earlier evidence. Fresh collection restored the expected assessment without weakening the fingerprint check.
- The first accessibility scan identified contrast and tab naming problems. The check now runs in the local verification script.
- A review-history variable shadowed the new failure-history function. The clean-install test exposed the issue. The fix was applied to both copies and the full Python and browser suites passed.
- The GitHub reader was tested with recorded-style API fixtures and a disposable local Git history. No remote repository was created. No hosted workflow or live PR was tested.
- The Docker CLI was available without a running daemon. The Compose path remains unverified. Redis was verified separately from the container recipe.
- The [reviewer protocol](V2.md#independent-pilot) is ready. Independent reviewers, their disagreements, and time to identify the decisive assertion have yet to be measured. Keep the release candidate designation until these external checks are complete.
