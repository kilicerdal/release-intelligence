# Release comparison · v15.0.0 → v16.0.0

**v15.0.0** · published release  →  **v16.0.0** · candidate snapshot

## What ran

| Measure | v15.0.0 | v16.0.0 | Change |
| --- | ---: | ---: | ---: |
| Passing executions | 2,871 | 2,886 | +15 |
| Verification stages | 61 | 61 | 0 |
| Dashboard accessibility views | 508 | 508 | 0 |
| Offline accessibility views | 294 | 294 | 0 |

These are full-run counts. Quick tests overlap and are excluded.

| Test inventory | Before | After | Added | Retired |
| --- | ---: | ---: | ---: | ---: |
| Python | 2,156 | 2,168 | 19 | 7 |
| Java | 14 | 14 | 0 | 0 |
| Playwright API | 8 | 8 | 0 | 0 |
| Chromium | 231 | 232 | 1 | 0 |
| Firefox | 231 | 232 | 1 | 0 |
| WebKit | 231 | 232 | 1 | 0 |

An ID appearing or disappearing can reflect a renamed or reparameterized test. The JSON report lists every changed anonymous ID by suite and browser.

Versioned release instructions account for 7 added and 7 retired Python IDs. These checks reject stale commands, links and version strings.

Stages added · none

Stages retired · none

## Python coverage · selected modules

A separate local experiment measures `assurance/intake` and `assurance/rollout` with `tests/test_intake.py` and `tests/test_rollout*.py`. The results apply only to these modules. The experiment ran independently of GitHub Actions.

| Measure | v15.0.0 | v16.0.0 | Change |
| --- | ---: | ---: | ---: |
| Lines | 1,004 / 1,341 (74.87%) | 1,004 / 1,341 (74.87%) | 0.00 pp |
| Branches | 358 / 498 (71.89%) | 358 / 498 (71.89%) | 0.00 pp |

Both runs used coverage.py 7.12.0 and the same 148 tests. Changes are percentage points (pp).

The measured source files have identical contents in both releases.

The v15.0.0 coverage measurement was made retrospectively on the published source ZIP.

## Offline demo

| Measure | v15.0.0 | v16.0.0 | Change |
| --- | ---: | ---: | ---: |
| Offline demo (bytes) | 1,460,412 | 1,127,288 | -333,124 |
| Gzip (bytes) | 452,429 | 404,925 | -47,504 |
| Ready p75 (ms) | 104 | 108 | +4 |
| Interaction p95 (ms) | 35 | 34 | -1 |
| Retained heap (bytes) | 3,654,328 | 3,854,136 | +199,808 |
| Heap growth (bytes) | 192,580 | 194,436 | +1,856 |

The lab measures five loads and 36 interactions in Chromium. Timing and heap changes appear only for matching browser versions, platforms and viewports. These observations cannot predict production latency.

Shared profile · Chromium 161.0.8219.4 · darwin · 390 × 844

## Evidence

- v15.0.0 HTML SHA-256 · `6516c36323c60f5ee6fcfbe1c9dedb954663b0122e5fd6805f9e79c06394241f`
- v15.0.0 verification SHA-256 · `3fdd757fddf9555489abac0001f8181950d44e45f3f04455674b759821b8ea55`
- v15.0.0 performance SHA-256 · `52cf05acfd6098348e92a38ae41877054392a3c0aaa5fc457bd24d553dbcd868`
- v15.0.0 coverage SHA-256 · `d811b490771a1a19fcb96c7de773c1413263d6dd051dfa2262d9f23877be5574`
- v16.0.0 HTML SHA-256 · `a6a7fca67f3f1abf5b723009dbbef0652913916acdebe4fdbe1fc518ab0f4ade`
- v16.0.0 verification SHA-256 · `f97e4579b1d309413c573b2887ade3a912ba50a8c1f6548aa9641c0137fc2501`
- v16.0.0 performance SHA-256 · `74ac518bb1858bf794d36f6e12e931b784006ea6cefd4b862cc0f014863bc5a5`
- v16.0.0 coverage SHA-256 · `f8f19845ec5a3aa7e285ac7ce250c9f0ee4ec9c1db4e6dfa3e87feb12de596b4`

The v15.0.0 lab report was retained separately and matches the published HTML digest.

These checks establish consistency of local files. They cannot authenticate a publisher or confirm deployment.
