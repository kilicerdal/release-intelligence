# v8.0.0-rc.1 · Local verification

[Review all 67 items](V8.md) · [Machine-readable results](../evaluation/v8.0/verification.json) · [Reproduce the checks](VERIFY.md) · [Review findings](TECHNICAL_REVIEW.md)

**1,334 test executions passed in the full local run. No failures, errors or skips.** The three browsers ran the same named scenarios. The API contracts ran once. Repetitions and earlier versions are excluded from the total.

| Suite | Passed |
| --- | ---: |
| Python | 961 |
| JUnit and REST Assured | 14 |
| Chromium | 117 |
| Firefox | 117 |
| WebKit | 117 |
| Playwright API contracts | 8 |
| **Total** | **1,334** |

## Separate gates

- The focused quick suite passed 503 tests. The original suite planner still matched all 8,192 configurations. All 32 refund assertion selections were compared against executable behavior.
- The compatibility replay detected all 102 known breaking changes and cleared all 84 compatible examples. Dispatch matched 48 direct comparisons and kept eight ambiguous cases open.
- The dashboard passed 304 automated accessibility scans. The portable edition passed 96 checks across three widths and two themes without HTTP requests, page errors or horizontal overflow. Sampled contrast minima were 5.148 to 1 across 370 dashboard samples and 5.604 to 1 across 96 offline samples. Automated checks do not establish full assistive-technology usability.
- All six required Python mutations and nine Java mutations were detected. These counts describe specific seeded faults.
- The live exercise used PostgreSQL, Chromium, Python, Java and Maven. A separate Gradle run produced the same normalized evidence. jqwik and Hypothesis each ran 3,000 generated checks. Their samples and the additional three Java build checks stay outside the suite total.
- The installed VS Code extension host verified the diagnostic, affected line and check. The IntelliJ External Tools command was tested in a directory containing spaces. The IntelliJ graphical interface was unavailable.
- The installed-package replays matched 41 jsonschema, 110 referencing and three certifi tests. The requirement maps and paths are illustrative.
- Service verification exercised nine permitted MCP reads, eleven denials, Redis delivery, database restore, queue scale, migration, crash recovery and three recovery workloads.
- Two isolated Docker development snapshots each passed a cold start and restart. Six endpoints, both new workspaces, the replay archive and retention of the original analysis were checked. These runs cover the staged application. Documentation and packaging continued afterward.
- The 90-second, 1,920 × 1,080 silent film decoded all 2,160 frames. Rebuild it with `node scripts/incident-film.cjs` after preparing the project. Regeneration writes the film, transcript and screenshots.
- The new AI study preserved 76 fresh local responses. [Study results and limitations](ADVICE.md) include format failures, wrong decisions and a regression that failed for an unrelated reason. The verification run replays the saved outputs without starting inference.

## Corrections made during verification

An accessibility run caught an inherited white background behind pale text in the incident room. The fix scopes the header background to that page. The full run above followed the repair. The [development record](FIELD_NOTES.md) describes the observed issue and additional engineering fixes. No failing scenario was disabled.

A visual review after that timing run found split two-digit step numbers on narrow screens and a low-contrast expanded report in the light dashboard. The release adds a single-line assertion at 320 pixels and opens the handoff during the accessibility scan. A deeper scan of the release comparison also found two charts missing their image roles. Both are now named graphics with browser assertions. The machine-readable record distinguishes the five changed fingerprints from the earlier timing run. Repeat verification from the packaged files with the [full command](VERIFY.md).

## Open evidence

No volunteers took part. The technical review was internal and automated. Independent technical sign-off, live GitHub Actions and a public Pages URL remain open. All payment traffic and rollout outcomes are synthetic. This release has no production deployment authority.
