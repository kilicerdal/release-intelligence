# Release Intelligence · v4.1.0-rc.2

**Local verification** · Synthetic changes and transactions · Human approval only

[The investigation · archive](MEDIA.md#release-intelligence-v41) · [Read the transcript](../showcase/Release-Intelligence-v4.1.md) · [Run the checks](VERIFY.md) · [Inspect the results](../evaluation/v4.1/verification.json)

## What a green build missed

Nine checks pass on the original simulated payment change. Three reach the changed line. No check loses confirmation after a committed debit. The assessment correctly keeps SET-104 open. A separate diagnostic retries the $25 payment and finds $950 where it expects $975. The runner checks the identity of the failing test and the specific balance discrepancy. An unrelated failure stops the demo.

![Northstar assessment with nine passing checks, an open critical requirement and a reviewer decision](../showcase/assessment-v4.1.png)

Case 8 in the [AI study](STUDY_V41.md) is a different synthetic change. One debit ID survives after two lost confirmations, yet $25 is missing. The 3B model chose a test that exposed this failure. The 27B model and the rules missed it. The rules identified more faults overall. Both statements can be checked against the [saved choices](../evaluation/v4/predictions.json).

## Local verification and scope

**476 passed · 0 failed · 0 skipped** in the local full suite. The total counts each browser execution. It includes 304 Python tests, 14 Java tests, 50 UI scenarios on each of three engines and 8 independent API contracts. All 15 targeted mutations were detected separately.

The [first candidate](../evaluation/v4.1/verification-rc1.json) had 325 executions with one browser engine. The added coverage and new counting method explain the increase. The original AI study is unchanged. The [new presentation](STUDY_V41.md) shows both the four faults exposed by the 27B picks and the three discoveries that earned credit.

The [machine-readable report](../evaluation/v4.1/verification.json) records suite counts, failures, skips, stage exit codes and timings. The standard suite count excludes the expected diagnostic failure, screen-reader exercise, Docker checks and mutation totals. Times reflect a single local run.

| Check | What was verified |
| --- | --- |
| Application | Clean temporary source tree, production Next.js build, FastAPI, private PostgreSQL and API proxy |
| Browser | [Chromium, Firefox and WebKit](BROWSERS.md) covered keyboard decisions, anonymous comparisons, reviewer roles, navigation, responsive tables and account errors |
| Java | 4 payment scenarios, 8 consumer compatibility examples and 2 legacy validator tests |
| Mutations | Fresh witnesses for six Python payment variants and nine PIT mutations of the Java receipt validator |
| Recovery | Reordered delivery, crash after commit, retry, migration, three bounded workloads and application database restore |
| Assistant access | Nine permitted MCP reads and eleven denials against the versioned synthetic export |
| AI replay | 28 saved inputs, original results and corrected controls. No model calls were made during replay |
| Container | Fresh local Compose build and database. The helper returned nine checks and Needs review, retained the volume and reused its private password after a stop and restart |
| Accessibility | 30 automated axe scans covering 15 views at two widths. No violations were reported. Eight scans left contrast unresolved. Separate checks sampled 84 rendered text backgrounds across those eight views. Keyboard and accessibility-tree assertions covered the case ledger |
| Presentation | Four gallery views tested at 320, 390, 768 and 1360 pixels. Decoded the full 19-chapter recording and all 1,440 frames of the [One-minute film · archive](MEDIA.md#release-intelligence-60s) |

## Changes since v4.0

| Review items | What changed | Where to verify |
| --- | --- | --- |
| 01–04 | Dedicated database selection, policy and snapshot integrity, failed reports, evidence-backed resolution and diagnosis | [Evidence contract](EVIDENCE.md) · [Decision regressions](../tests/test_decisions41.py) |
| 05–08 | Missing tests separated from failing diagnostics, overdraft and retry controls, citation and request accounting | [Study notes](STUDY_V41.md) · [Original checks](../evaluation/history/README.md) |
| 09–10 | Repaired Java target, test and configuration revisions, accurately labeled receipt validator | [Java importer](../assurance/junit.py) · [Validator cases](../e2e/contracts.spec.ts) |
| 11–16 | Evidence-first assessment, project-aware return links, practice filtering, mobile results, guarded drafts and permission-aware forms | [Interaction tests](../e2e/experience.spec.ts) · [Review queue](../showcase/reviews-v4.1.png) |
| 17–20 | Named tabs, extracted forms and replay components, indexed queue, isolated verification and main-branch CI | [Queue reader](../assurance/review_index.py) · [Verification](VERIFY.md) |
| 21–24 | Guided setup, historical labels, two-arm rehearsal, checked packaging and a reproducible PR fixture | [Challenge](../examples/challenge/README.md) · [GitHub rehearsal](GITHUB_DEMO.md) |

The five-row review queue used one SQL statement with 10 synthetic reviews (3.26 ms) and with 100 (3.14 ms). This measures query count. It does not establish production capacity. The original v4.0 study stays available with its own [verification record](V4_VERIFICATION.md).

## Publication checks

The [packaging guide](VERIFY.md) covers two separate checks. A temporary index previews the files in a first push. The actual staged index can be verified against the reviewed ZIP immediately before committing. Both checks compare paths, file contents and executable bits. The ZIP also carries a per-file SHA-256 manifest.

The [release history](../CHANGELOG.md), [case study](CASE_STUDY.md), [one-minute transcript](../showcase/Release-Intelligence-60s.md) and [social preview](../showcase/social-preview.png) are included for review. Refresh the screenshots, short film and share card against the same running local build with `node scripts/gallery.cjs` and `node scripts/spotlight.cjs`. Use `RI_WEB_PORT` if the service is on another port. The short film generates a practice receipt using a fictional identity.

The [GitHub rehearsal](GITHUB_DEMO.md) uses offline fixtures. Hosted Actions, a matching hosted PR, public repository settings and independent reviewer testing remain pending. The synthetic results do not certify a production deployment, physical device coverage or complete accessibility conformance.
