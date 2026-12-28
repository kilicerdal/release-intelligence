# Release Intelligence · 5.1.0-rc.1

**939 tests passed locally. Zero failures, errors or skips.** [Verification record](../evaluation/v5.1/verification.json) · [Run the suite](VERIFY.md) · [Publication audit](PUBLICATION.md)

[![At $500.01 all three account balances agree, but only one payment is confirmed.](../showcase/briefing-v51.png)](INTERVIEW.md)

## What changed

| Improvement | Evidence |
| --- | --- |
| 1. Enforce CI evidence delivery | [Check the exact candidate](../scripts/ci_evidence.py) before upload. [Negative tests](../tests/test_ci_evidence.py) reject missing, stale and damaged artifacts. The [workflow](../.github/workflows/evidence.yml) requires successful upload. |
| 2. Challenge the compatibility repair | [Dispatch](CONTRACT_STUDY.md) caught 24/24 breaks, cleared 24/24 compatible changes and retained all eight separate review controls. The checker stayed frozen. |
| 3. Evaluate bad advice | [Two local models](ADVERSARIAL.md) answered six matched pairs. Qwen Coder 3B supported eight unsupported cases. The 27B follow-up supported none. |
| 4. Improve the first impression | The [README](../README.md) opens with the missed payment retry, offline tour and direct evidence. |
| 5. Explain engineering decisions | The [case study](CASE_STUDY.md) explains the failed first repair, the conflicting AI recommendations and how a release can pass without enough evidence. |
| 6. Separate current and historical materials | The [engineering guide](README.md), [evidence catalog](../evaluation/README.md) and [media index](../showcase/README.md) preserve earlier references. The package checks 29 original inputs and 22 recorded v5.0 fingerprints. |
| 7. Present in five minutes | The [timed script](INTERVIEW.md) follows the [interactive chapters](http://127.0.0.1:3000/briefing). [Browser tests](../e2e/briefing.spec.ts) check deep links, keyboard navigation, the one-cent boundary, narrow layouts and all six paired responses. |
| 8. Audit the candidate | The [file review](PUBLICATION.md) covers credentials, attribution, generated material, historical records and [dependency findings](../evaluation/v5.1/dependencies.json). |

## Test results

| Suite | Passed |
| --- | ---: |
| Python | 641 |
| Java | 14 |
| Chromium | 92 |
| Firefox | 92 |
| WebKit | 92 |
| HTTP contracts | 8 |
| **Total** | **939** |

All 35 verification steps passed. The 237 quick tests are part of the Python total. The same 92 scenarios ran in each browser. Counts reflect executions. Quick checks and repeated runs do not increase the total. The archived studies run offline. The separate live AI trial used local Ollama. No hosted API calls were needed.

Additional checks included 196 automated accessibility scans, 60 standalone layout checks, six Python mutations, nine Java mutations, 1,728 verified queue reads, MCP authorization checks, Redis delivery and crash recovery. The separate Docker exercise checked 11 endpoints and replayed both new studies before and after restarting the containers with the same volume.

## Interpreting the results

- The old [186-case regression](INDEPENDENT.md) still records 102 direct breaks, 84 compatible changes and zero false alarms. Dispatch is a separate synthetic study with the key sealed before comparison. Neither has an external evaluator.
- The original 27B structured-output request returned HTTP 501 before answering. Its score is unavailable. The prompt-only follow-up has its own registration. The output modes differ, and six pairs do not establish a provider ranking.
- The CI handoff ran locally with synthetic workflow identifiers. The retained and upload-ready ZIPs matched byte for byte. No hosted job, artifact upload or deployment is claimed.
- The screenshots and demo describe a fictional payment service. The [accessibility notes](ACCESSIBILITY.md) explain limits of automation and provide text alternatives to untagged PDFs.

[Rehearse a PR](GITHUB_DEMO.md) · [Review the publication steps](LAUNCH.md) · [Previous release](V5_RC2_VERIFICATION.md)
