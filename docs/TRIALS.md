# Rainline AI trial

[Open the dashboard](http://127.0.0.1:3000/trials) · [Download the prompt](../evaluation/trials/packet.txt) · [Read the registered rules](../evaluation/trials/registration.json) · [Inspect the executed results](../evaluation/trials/report.json)

Can an assistant choose a single test that exposes a fault, and can it recognize a change that preserves the tested behavior? Rainline is a fictional rainfall aggregator. Its domain, cases and scoring rule are separate from the [payments arena](ARENA.md).

## What happened

Each participant received one prompt with eight independent edits, a requirement, baseline pseudocode and six probes. It requested one JSON object with eight choices. The answer key and expected outputs were withheld from the prompt. Each edit starts from the baseline. Each probe starts with a fresh total and an empty set of recorded events.

| Participant | Correct choices | Fault credits | Correct controls | Time for one batch | Hosted API charge |
| --- | ---: | ---: | ---: | ---: | ---: |
| [Qwen 2.5 Coder 3B](../evaluation/trials/local-1.json) | 0/8 | 0/5 | 0/3 | 2.776 s | $0 |
| [Qwen 3.5 27B](../evaluation/trials/local-2.json) | 7/8 | 5/5 | 2/3 | 16.628 s | $0 |
| [Codex in the current session](../evaluation/trials/external.json) | 8/8 | 5/5 | 3/3 | Unknown | Unknown |
| [ChatGPT Instant, follow-up](../evaluation/trials/extension.json) | 8/8 | 5/5 | 3/3 | Unknown | Unknown |
| [GitHub Copilot Fusion, follow-up](../evaluation/trials/extension.json) | 8/8 | 5/5 | 3/3 | Unknown | Unknown |
| [Claude Sonnet 5.6, Medium, desktop follow-up](../evaluation/trials/desktop.json) | 8/8 | 5/5 | 3/3 | Unknown | Unknown |

**The 3B result measures a format failure.** It wrapped JSON in a Markdown block. The registered rule rejects the full batch, so the score cannot tell us how many individual picks would have been correct with a different parser.

[Change 7](http://127.0.0.1:3000/trials#cases/7) shows the 27B model’s false alarm. Adding 1 to every event ID preserves equality, and moving the increment ahead of the total leaves the final pair unchanged. Probe C passes because the two readings have different gauges. The model received credit for all five faulty changes.

The browser follow-up captured replies from ChatGPT Instant and GitHub Copilot Fusion. A later, separately sealed desktop run used Claude Desktop Free in incognito mode, with Sonnet 5.6 and Medium selected. The exact 2,160-character packet included its final newline. The first reply was extracted from the “Claude responded” accessibility heading, which preserved the ASCII JSON quotation marks. The rendered message body used typographic quotes.

The three product labels come from the observed interfaces and have no independent model attestation. No charge or timing was inferred for a hosted product or the session. A [practice import](http://127.0.0.1:3000/trials#import/Claude) can compare additional replies without changing the recorded results.

## How to interpret the numbers

For each change, the [runner](../assurance/trials/score.py) compares both total and accepted count with the six registered [expected pairs](../assurance/trials/contract.py). A pick earns one point if its probe fails. SAFE earns one point only if all offered probes pass. A passing control establishes agreement on these six probes. It does not prove equivalence for arbitrary inputs.

One response covers eight choices, with one attempt per participant. The two local measurements use monotonic elapsed time around the loopback generation call. Each includes model loading, token generation and response transport. The input token counts differ because the models tokenize the packet separately. A zero API charge excludes local equipment and electricity. This small trial cannot establish stable cross-product rankings, throughput or relative cost.

One Codex agent prepared the domain, fixtures and scoring rule before the reviewing Codex session saw the packet. They shared a project workspace. The project team controlled collection and evaluation. No outside reviewer held the key. The new cases were withheld during the exercise and are now visible in the repository. Later responses are practice data.

## Provenance

| Event | UTC on 27 December 2026 | Record |
| --- | --- | --- |
| Requirement, fixtures, options and packet fixed | 05:01:38 | [Registration](../evaluation/trials/registration.json) |
| Session reply saved | 05:01:54 | [Response](../evaluation/trials/external.json) |
| Two local requests | 05:02:16–05:02:35 | [3B](../evaluation/trials/local-1.json) and [27B](../evaluation/trials/local-2.json) |
| Original collection closed before scoring | 05:07:32 | [Input seal](../evaluation/trials/seal.json) and [original report](../evaluation/trials/primary.json) |
| Browser records archived separately | 05:08:10 | [Captured text](../evaluation/trials/extension.json) |
| Browser follow-up closed | 05:08:35 | [Browser seal](../evaluation/trials/extension-seal.json) and [five-participant report](../evaluation/trials/browser.json) |
| Desktop record archived separately | 05:17:19 | [Captured text](../evaluation/trials/desktop.json) |
| Desktop follow-up closed | 05:17:54 | [Desktop seal](../evaluation/trials/desktop-seal.json) and [six-participant report](../evaluation/trials/report.json) |

Follow-up timestamps record when the response text was saved locally. They cannot establish response latency or independent pre-registration. The follow-up records use the same prompt and scoring rule and preserve both previous reports byte for byte. The primary results were already known to the project team by the desktop run. The prompt supplied no answer key. Local hashes detect drift within this archive. They provide no independent timestamp or external custody.

## Reproduce and compare

After [native installation](../README.md#native-setup), verify the frozen inputs and score all 48 candidate-probe combinations offline.

```sh
.venv/bin/python -m scripts.trials verify
.venv/bin/python -m pytest tests/test_trials.py -q
```

The [browser suite](../e2e/trials.spec.ts) compares the dashboard to the recorded data and checks manual grading against the saved responses. Downloading the results excludes all practice submissions.

For a separate response, use the same plain-text prompt with a fresh conversation. Preserve the first answer as UTF-8. The response must contain only `trial` and `answers`. Enter trial ID `rainline-5A` and eight ordered strings drawn from A through F or SAFE. Extra fields, duplicate keys, Markdown wrappers and incomplete lists invalidate the batch. The input limit is 4 KiB.

Use **Add a response** in the dashboard, or score a saved reply locally.

```sh
.venv/bin/python -m scripts.trials grade .local/reply.txt --label Claude
```

The form keeps one practice comparison per label in tab memory. It sends no submissions to a server. Optional elapsed seconds and USD amounts are self-reported. Blank entries remain unknown. A malformed reply fails validation and stays out of the results. Clear practice results or reload to remove them.

For a new local practice run, use an already running loopback Ollama instance with both recorded models installed. The [collector](../scripts/trials_collect.py) checks model identity and creates a new output directory. The example uses the default port. It never pulls models or writes to the reference archive.

```sh
.venv/bin/python -m scripts.trials_collect --port 11434 --output .local/rainline-next
```
