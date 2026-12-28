# Release Intelligence · 5.0.0-rc.2

**The strict contract check detects all 102 breaking changes and clears all 84 compatible changes in the original exercise.** The first candidate flagged all 186. The fix keeps the original inputs, labels and strict exit policy intact.

[Review the comparison](INDEPENDENT.md) · [Open the dashboard locally](http://127.0.0.1:3000/signals#contract/R3/R4) · [The updated film · archive](MEDIA.md#release-intelligence-v5-rc2) · [Inspect verification data](../evaluation/v5.0/verification-rc2.json)

![Breaks detected, false alarms and example verdicts in the corrected dashboard](../showcase/contract-v5.png)

## Acceptance criteria

| Criterion | Original strict check | Corrected strict check |
| --- | ---: | ---: |
| Breaking changes flagged | 102 / 102 | 102 / 102 |
| Breaking changes identified directly | 91 / 102 | 102 / 102 |
| Compatible changes cleared | 0 / 84 | 84 / 84 |
| False alarms | 84 | 0 |
| Missed breaking changes | 0 | 0 |
| Review-only verdicts | 37 | 0 |
| Comparison errors | 0 | 0 |

These counts use the primary encoding. Review-only verdicts are part of the flagged cases. The [paired encoding](../evaluation/independent/current/report.json) uses the same inputs with redundant type and bound declarations. It yields the same corrected counts. The [original implementation](../evaluation/independent/baseline.py) and [original report](../evaluation/independent/report.json) remain reproducible.

The fix checks values allowed by an OpenAPI 3.1 sender against all supported constraints in the receiving schema. A value rejected by the receiver identifies a concrete break. A new request limit that accepts every possible old value can clear. Responses use the opposite direction. Other changes in the operation retain their own findings. Unsupported constructs still require review.

## Local test results

**836 passed · 0 failed · 0 errors · 0 skipped**

| Suite | Executions |
| --- | ---: |
| Python | 550 |
| Java | 14 |
| Chromium, Firefox and WebKit | 88 each |
| HTTP-only Playwright contracts | 8 |

The quick suite runs 188 Python checks including all 86 [signal](../tests/test_signals.py), [contract boundary](../tests/test_contract_boundary.py) and [study replay](../tests/test_independent.py) tests. These executions are already included in the full suite. Additional checks cover unsupported dialects, mixed types, Unicode, nested arrays and objects, lossy numeric inputs, unrelated route removal and rejection of edited evidence.

A separate local check wrote the examples as OpenAPI files and invoked the strict CLI entry point in both request and response directions. Each direction used both source descriptions. All 744 results agreed with the labels. These are repeated checks of the same 186 examples and are excluded from the test total.

## Limits

The team saw the original outcomes before developing the fix. This is a regression on independently sourced public examples. It does not establish perfect compatibility detection for new contracts. The [supported scope](INDEPENDENT.md#how-the-comparison-works) explains the remaining manual reviews. Hosted GitHub verification and publication remain pending.

[Reproduce the full suite](VERIFY.md) · [All twenty features and the original results](V5_VERIFICATION.md) · [Launch plan](LAUNCH.md)
