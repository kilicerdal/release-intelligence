# AI evaluation arena

Start the [local application](../README.md) and open **AI arena** from the interactive tour or command palette. The comparisons use recorded local runs. They need no hosted service, key or model download.

## Three cases worth opening

- **Different picks** at `/arena#compare/v4/8`. The rules and Qwen 3.5 27B chose a completed replay. Its assertions passed. Qwen 2.5 Coder 3B chose two lost responses and exposed the incorrect balance.
- **A failure without credit** at `/arena#compare/v4/14`. The 27B proposal would expose a balance error, but the cited line supplied no matching term. A correct guess can still fail the citation check.
- **A shared miss** at `/arena#compare/4.2-A/8`. All three first picks checked the exact boundary. A replay exposed the balance error. The two-test selector included both tests.

The cards show the recorded test, cited line, matching terms and assertion results. These observations do not reveal a model’s internal reasoning. **Next disagreement** moves to a difference in test, line or validation state. Expand the inventory to see failed fields and tests that were unavailable. The v4 tab preserves original scores. Cases 2, 16 and 27 link to the separate [fixture replay](../evaluation/v4.1/replay.json).

## Compare a manual reply

Open **Add a manual AI response**, review the synthetic prompt and choose a product label. ChatGPT, Claude, GitHub Copilot, Codex and another local model are supported. This application never sends the prompt to a provider. If you use a separate product, its access terms and usage limits apply.

Paste only a JSON object with `test`, integer `line` and the exact `revision` from that prompt. To try validation without an AI service, use `abstain` with line `0` and the displayed revision. The validator rejects stale revisions, duplicate keys, extra fields, malformed answers, unavailable tests and unsupported citations. A valid reply is matched to the archived assertion results. This does not execute pasted text.

The browser sends the reply only to the local API. Both endpoints require Northstar access when project authentication is enabled. The app stores no raw manual reply and clears the temporary comparisons on case or view changes. Manual labels are unverified and excluded from every historical score. The download contains the public synthetic comparison data only.

## The registered 4.2-A draw

**Question** — How often does a single first test expose a seeded fault, and what does a two-test budget retain?

The [protocol](../evaluation/arena/protocol.json) fixed the generator, ranking, scoring, model options and source fingerprints before the draw. Its canonical JSON SHA-256 is `7c3d16700e677c1dbd6399cb8565d75cb6260089bffeab8859d5855624e437eb`. The recorded sequence uses the local UTC clock.

| Step | UTC on 27 December 2026 | Evidence |
| --- | --- | --- |
| Freeze protocol | 04:28:30 | [Registration](../evaluation/arena/protocol.json) |
| Draw seed and record model digests | 04:28:44 | [Draw](../evaluation/arena/draw.json) |
| Seal predictions | 04:30:37.288 | [Answers](../evaluation/arena/answers.json) and [seal](../evaluation/arena/seal.json) |
| Begin assertion replay and timing | 04:30:37.696 | [Result](../evaluation/arena/result.json) |

Six matched pairs cover timeout identity, repeated loss, settled replay, exact balance, overdraft and reconciliation order. Each pair contains one directed fault and one control. A local random draw selected payment amounts, safe distractors and order. The model packets supplied requirements, numbered changes and available tests without failure labels. Each model received one opportunity per case. The larger model's first schema request returned HTTP 501, triggering the registered plain JSON fallback. The 24 final model answers required 25 local requests. No hosted model was evaluated.

A discovery requires both an eligible pick and a failed assertion. Models must cite a related changed line. Rules can fall back to priority. Every slot counts, even when a method abstains or the validation step rejects a proposal. An offered test with a weak citation is also checked for exposure, with zero discovery credit. Each test checks response statuses, balance, debit count, final state and transfer identity against a separate expectation.

| 4.2-A method | Accepted / slots | Weak citations | Exposed / faults | Credited / faults | Missed |
| --- | ---: | ---: | ---: | ---: | ---: |
| Ranked rules | 12/12 | 0 | 3/6 | 3/6 | 3 |
| Qwen 2.5 Coder 3B | 6/12 | 6 | 1/6 | 1/6 | 5 |
| Qwen 3.5 27B | 7/12 | 5 | 1/6 | 1/6 | 5 |

**Scope** — These synthetic cases were new at collection time. The experiment reused known risk families and an existing test catalog. The same team authored the changes and held the records. Local hashes and timestamps help check consistency but provide no independent evidence of custody. All cases are now public. The small sample does not establish general model performance.

## Regression budget

At `/arena#budget`, compare both executed suites. Ranking considers matching change terms, criticality, requirement coverage and equal test costs. It uses neither model outputs nor failure labels. Every probe starts with a fresh account. Five repeated passes alternate the order of the two suites within each case. Each duration covers the entire 12-case batch, including ranking for the reduced suite and in-process FastAPI requests. Test client setup and model inference are excluded.

| Strategy | Executions per pass | Faulty changes found | Failing probes retained | Median time |
| --- | ---: | ---: | ---: | ---: |
| Full catalog | 84 | 6/6 | 8/8 | 376.224 ms |
| First two ranked tests | 24 | 6/6 | 6/8 | 110.285 ms |

The reduced run used **71.4% fewer executions**. The observed median time was 70.7% lower on this machine. Both strategies exposed all six seeded defects. In case 12 the reduced suite missed two additional failing probes, high-value retry and repeated response loss. This is a reason to keep the full gate. Timings are local observations and should vary across environments.

## Reliability history

At `/arena#history` filter by method. The denominator for discoveries includes every faulty change, including gaps in the offered inventory. Eligibility counts include controls. The v2, v4 and 4.2-A studies had 10, 14 and 6 faulty changes respectively.

| First-pick discoveries | v2 | v4 original | 4.2-A |
| --- | ---: | ---: | ---: |
| Ranked rules | 7/10 | 9/14 | 3/6 |
| Qwen 2.5 Coder 3B | 1/10 | 3/14 | 1/6 |
| Qwen 3.5 27B | Absent | 3/14 | 1/6 |

The history uses the v2 ranked baseline. It splits the v2 rejection bucket by revalidating recorded answers and checking that the accepted choices agree with the archive. A weak citation lacks a matching line or term. An unavailable test was absent from the offered list. Request counts include failed format attempts when the study recorded them. The first two studies overlap, and the new draw changes the inputs. Do not pool the samples or infer a trend.

## Reproduce offline

From the project root after setup, run the following commands.

```sh
.venv/bin/python -m scripts.arena_study verify
.venv/bin/python -m pytest -q tests/test_arena.py
```

Verification checks source fingerprints, draw, model attribution, sealed outputs, prompt hashes and grades. It re-executes both suites once without model calls and checks the recorded timing summaries against the stored samples. The [API](../assurance/arena_api.py) independently checks a pinned [manifest](../evaluation/arena/manifest.json) over archive files before serving comparisons. The [browser tests](../e2e/arena.spec.ts) exercise keyboard navigation, dark mobile layouts and manual imports in the normal verification matrix.

For a **new optional trial** use a fresh directory. Collection requires both named models already available on a local Ollama loopback server. No download step is included. Scoring uses the previously sealed answers. The published archive remains unchanged.

```sh
.venv/bin/python -m scripts.arena_study register --folder .local/arena-next
.venv/bin/python -m scripts.arena_study collect --folder .local/arena-next --port 11434
.venv/bin/python -m scripts.arena_study score --folder .local/arena-next
.venv/bin/python -m scripts.arena_study verify --folder .local/arena-next
```
