# Local verification report

Historical document · [Current review candidate](../README.md) · [Original phases 11–20](V2.md) · [v2 evidence](V2_VERIFICATION.md)

**December 26, 2026 · macOS · Synthetic data only**

The primary dashboard uses Northstar candidate 21, follow-up 20 and Parcel run 19 in this working database. IDs are assigned locally. A new installation will have different IDs. The walkthrough records the same evidence on a restored copy.

## Results

| Check | Observed outcome |
| --- | --- |
| Fresh installation | Copied source and lock files to a separate directory, created a new Python environment, installed npm dependencies with npm ci and started a new PostgreSQL cluster |
| Production startup | Built Next.js and served both local listeners with the seed script. Parcel and Northstar loaded independently |
| Clean verification | CI=1 sh verify.sh passed after the run-ID test correction. Ruff lint and format, dependency consistency, Prettier, TypeScript and production build passed |
| Python | 69 passed, including HTTP role checks, concurrent review protection, rollback, job recovery, fixture scoring, replay, artifact integrity and alternate project import |
| Chromium | 13 passed, including three customer journeys, direct links, damaged downloads, the coverage map, experiment isolation and dataset export |
| Visual inspection | Checked local dashboard, impact map, diagnostic, second project and evaluation at 320, 390, 768 and 1360 CSS pixels. No page or tab-strip horizontal overflow in that check |
| Candidate | 6 API and 3 browser checks passed. 3 of 4 affected requirements had direct evidence. SET-104 remained indirect. 16 stored artifacts |
| Diagnostic | A separate run produced exactly one expected test failure. A 504 and a successful retry on the same payment left 95,000 cents instead of 97,500 |
| Advisor | Local Qwen Coder validated SET-104 with the timeout scenario. The dashboard displayed the recommendation and evidence links |
| Decision | A fictional QA lead recorded a hold against the disposable copy. The primary run remained undecided. The API suite also exercised explicit overrides and stale writes |
| Backup | New private cluster restored from a consistent dump. Compared all five tables and artifact digests. The final rehearsal included 10 analyses, 90 artifacts, 3 recommendations, 1 job and zero decisions before recording |
| Recording | 16 captioned steps, 1440 × 900 H.264, approximately 2 minutes 23 seconds. Decoded the entire file and inspected key frames |
| Cost | No paid model calls, cloud resources or hosted runs. Local resources and electricity were not priced |

The Python and browser totals include the standard candidate suites. The expected failing diagnostic is verified separately. Counts should not be added together as independent evidence of coverage.

## Issues found during development

- A payment replay test received two successful responses. The provider key was only reached on the first. Direct evidence now requires the appropriate request sequence on the same payment.
- The portal displayed a creation response while its account requirement named the balance endpoint. It now fetches the account snapshot after creation.
- Both local models initially recommended a confirmed replay for an unconfirmed timeout. Validation blocked these answers. The prompt now distinguishes the preconditions. The validator was not relaxed.
- A test assumed the next database ID was unused. A diagnostic run on a clean installation occupied it. The corrected test queries an impossible ID.
- The recording rehearsal exposed a character encoding issue and incorrect scroll position for the executable study. Both were corrected before the final export.

## Boundaries

A real GitHub import, hosted Actions workflow, Docker runtime, Redis wake-up service, external deployment, physical mobile devices, independent human labeling and another team's adoption remain unverified. The local launch, PostgreSQL worker path and controlled fixtures are the verified paths. No GitHub repository was created or pushed. The policy has known misses and false alarms documented in [the evaluation](EVALUATION.md).
