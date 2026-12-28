# Release Intelligence · 4.2.0-rc.1

**579 passed · 0 failed · 0 errors · 0 skipped** in a local production build. The count includes each browser execution. Synthetic examples and locally recorded model results support this review. Hosted GitHub checks and independent validation remain open.

[Portable tour](../demo/interactive/index.html) · [Executive brief](../showcase/Northstar-release-brief.pdf) · [Machine-readable results](../evaluation/v4.2/verification.json) · [Reproduction guide](VERIFY.md)

## What a reviewer can reproduce

Start with the [tour](STUDIO.md). Nine green tests leave a gap in SET-104. The simulator compares debit keys, response status and balance. A $25 payment exposes the duplicated debit. A $500.01 payment exposes the partial repair’s rejection of a valid retry. The second failure is invisible if the reviewer checks only the balance.

![A $25 payment yields $950 in the candidate and $975 in both repairs](../showcase/simulator-v4.2.png)

## Verification record

| Suite | Executions | Scope |
| --- | ---: | --- |
| Python | 356 | Policy, evidence import, APIs, parity with the offline model, AI comparisons, theatre drills and other domain checks |
| Java | 14 | Four payment contract tests, eight receipt compatibility cases and two legacy cases |
| Playwright | 209 | 67 scenarios on each of Chromium, Firefox and WebKit, plus eight API-only checks |
| Total | **579** | No skips or retries counted toward this total |

The [runner](../scripts/verify.py) uses a separate source copy and temporary PostgreSQL and web servers. The machine-readable results report the local full run, including durations, selected hashes and separate checks. It does not count the 83-test quick subset again. Deliberate failures inside synthetic examples are assertions the suite checks, including the exact missing $25 diagnostic.

| Additional verification | Result |
| --- | --- |
| Offline tour | Single HTML file rebuilt byte for byte. Every browser opened the file with HTTP blocked, ran a retry and downloaded a one-page PDF. The TypeScript model matched all three Python providers in 312 combinations. |
| Accessibility | 108 automated checks across 27 application states, two viewport widths and two themes. Zero reported violations. The scanner left 28 contrast checks unresolved. Expanded rendered checks covered those 28, sampling 270 text backgrounds with a minimum ratio of 5.148 to 1. |
| Mutations | All six seeded Python changes and all nine Java PIT mutations detected. |
| Reliability | Private PostgreSQL restart, worker exit, eight competing buyers and delayed out-of-order events passed. Separate recovery covered crash, redelivery, migration, restore and three workloads. |
| Performance | 27 theatre traces and 1,440 timed attempts. All three intentional slowdowns detected. No alerts in ordinary comparisons in the recorded full run. |
| Integrations | MCP verified nine scoped reads and eleven denials. Redis delivered the worker wake-up. A restored database matched the original records checked by the runner. |
| Docker | A fresh local Colima profile built the stack. Both health checks passed. A stop and restart preserved the database identity and password. The application revision matched the native preview. The Linux build reproduced the portable file. |

The first integrated run passed its checks but failed cleanup. macOS applied a deletion restriction when Firefox created a Documents directory in its disposable home. The verifier now creates the standard directories first. The subsequent full run passed through cleanup. The separate rendered contrast check was then expanded to both themes, including SVG text. The [accessibility notes](ACCESSIBILITY.md) distinguish automated testing from the earlier screen-reader exercise.

## Twenty changes and where to inspect them

| Review area | What changed | Evidence |
| --- | --- | --- |
| 1–5 · Interface | Shared typography and controls, linked impact graph, animated payment replay, persistent themes and keyboard commands | [Tour](STUDIO.md) · [Workspace tests](../e2e/system.spec.ts) |
| 6–10 · Interactive review | Vote before the reveal, compare human and recorded AI picks, change the transfer and failure conditions, inspect three synchronized builds, open a self-contained HTML file | [Browser tests](../e2e/studio.spec.ts) · [Payment parity](../tests/test_studio.py) |
| 11–15 · AI evaluation | Manual comparison, disagreement analysis, a registered new draw, measured test budgets and reliability history | [Arena](ARENA.md) · [Protocol](../evaluation/arena/protocol.json) |
| 16–18 · Engineering | Database and worker fault injection, latency and throughput comparisons, and a theatre reservation scenario | [Engineering lab](ENGINEERING.md) · [Recorded observations](../evaluation/engineering/report.json) |
| 19–20 · Communication | Interactive architecture map and a downloadable decision brief with the selected scenario and recommendation | [Map](../showcase/architecture-v4.2.png) · [PDF](../showcase/Northstar-release-brief.pdf) |

## Evidence boundaries

The registered draw used known fault families, new synthetic cases and local Ollama inference. The ranked rules received three discovery credits out of six faults. Both Qwen models received one each. Manual ChatGPT, Claude and Copilot comparisons remain separate and cannot change the study. The reduced regression strategy exposed all six faulty changes with 24 executions but retained only six of eight failing probes. Keep the full release gate.

Short local timing samples cannot establish production latency or capacity. The recovery trials exercise controlled process and database failures. Physical device testing, an independent accessibility audit, externally held benchmark cases and hosted CI are outside this record. Earlier evidence remains available in the [4.1 review](V41_VERIFICATION.md).
