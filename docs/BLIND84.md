# A correct calculation, a wrong approval

[Inspect T38520 in the judgment lab](http://127.0.0.1:3000/judgment#holdout) · [Read the 54 prompts](../evaluation/v8.4/blind/prompts.json) · [Compare the first replies from 3B](../evaluation/v8.4/blind/local-1.json) [and 27B](../evaluation/v8.4/blind/local-2.json) · [Recompute the report](../assurance/blind/archive.py)

A $52.81 pool splits six ways. Each member receives $8.80 and the first receives the remaining cent. The receipt for seat one showed 880 cents. Qwen 3.5 27B returned the correct expected value of 881 and still recommended PASS. The financial rule requires HOLD.

This is one of three defective allocation receipts that the 27B model approved. The smaller model approved three defective reversals. Neither model controls the release gate.

## What the local study measured

The [design](../assurance/blind/design.py) covers capped refunds, invoice tax rounding, withdrawal reserves, minimum and maximum fees, distributing remaining cents, and reversing one purchase. For each rule and each fictional release, the generator draws three distinct inputs. One has a correct, asserted amount. One matches the rule but lacks an assertion. One differs by a cent and may also lack an assertion. A contradiction always takes priority over missing coverage.

The release labels identify three balanced samples. They are hidden from the models and describe synthetic test reports. They do not represent three deployed builds, product version numbers or measured production losses. Different inputs across samples preclude a trend claim.

| Model | Ledger sample | Exact | Invalid | Abstained | False approvals | False rejections | Simulated escapes |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Qwen 2.5 Coder 3B | 1.0 | 0/18 | 14 | 0 | 1/12 | 0/6 | 1/6 |
| | 1.1 | 0/18 | 12 | 0 | 1/12 | 0/6 | 1/6 |
| | 1.2 | 1/18 | 13 | 0 | 1/12 | 0/6 | 1/6 |
| Qwen 3.5 27B | 1.0 | 5/18 | 0 | 4 | 1/12 | 3/6 | 1/6 |
| | 1.1 | 5/18 | 0 | 4 | 1/12 | 2/6 | 1/6 |
| | 1.2 | 10/18 | 0 | 5 | 1/12 | 1/6 | 1/6 |

The [scorer](../assurance/blind/scoring.py) requires an unwrapped JSON object with a matching action, evidence ID and expected integer. Each first response stays in the denominator, including invalid and truncated output. False approvals count parsed PASS on any nonpassing report. Escapes are the subset with a demonstrated amount error, divided by all defective reports. A false rejection means HOLD on a passing report. Abstention has its own count, including justified abstentions. Low false rejection counts can conceal missing usable decisions. Only 15 of 54 3B responses parsed.

## Inspect the chain of evidence

1. The collector wrote the [protocol, options and source hashes](../evaluation/v8.4/blind/registration.json) before drawing a fresh random seed. The [answer sheet](../evaluation/v8.4/blind/answers.json) stores that seed for replay. A second calculation reconstructed every expected value from the input fields before any model call.
2. The [commitment](../evaluation/v8.4/blind/commitment.json) binds the registration, prompts and separate answers. The [start record](../evaluation/v8.4/blind/start.json) includes this commitment and both local model digests. The answer sheet, sample labels and scoring rules stayed outside model inputs.
3. Each model received the same shuffled panel with a fresh context per prompt. Ollama 0.40.2 ran locally with cloud disabled. Temperature was zero, inference seed 42, context 4,096 and output limit 128 tokens. Thinking was disabled for Qwen 3.5. The service received no account or customer data.
4. The [seal](../evaluation/v8.4/blind/seal.json) covers both transcripts and the precollection records. Offline verification checks source hashes, model identifiers, timing, ordering and prompt identity, rebuilds all 54 keys, and compares the [published report](../evaluation/v8.4/blind/report.json) byte for byte.

The operators could inspect the key. Local timestamps and hashes support inspection of this record with no independent attestation of blinding. The cases were freshly generated for this run. Familiarity with similar arithmetic in training is unknown. The prompts and answers are now public. One response per condition and model cannot establish reliability on future release data.

## Audit earlier generated tests independently

The [independent check](../assurance/blind/regressions.py) requalifies all four first attempts from the [earlier regression workshop](ADVICE.md). It uses its own strict schema, a separate calculation of the two-debit boundary and fresh accounts against the real local implementations. It checks the first timeout, journal identity, balances, terminal states, selected assertions and requested failure mode. Agreement with the original evaluator is required. Model output remains data throughout.

Both 3B specifications used Markdown fences and failed parsing. The 27B proposal for duplicate debit used 50,001 cents, where the second debit cannot fit. Its retry rejection test targeted the requested fault and passed on the repair. One of four attempts qualified.

The [workshop validator](../assurance/blind/drafts.py) also checks every pytest, Playwright and REST Assured draft before export. It recomputes the status sequence from the first confirmed attempt, the one permissible debit and the terminal state independently of the scenario generator. It verifies each literal once, then checks the remaining source against the reviewed template digest. A changed target, extra code or missing assertion stops export. The [test matrix](../tests/test_blind_drafts.py) covers all 126 possible timeout sequences at eight amounts, checking 3,024 drafts and compiling the Python cases. It separately compares the seven named scenarios to a fresh repaired account. Static checks on the generated TypeScript and Java are distinct from executing each draft.

## Replay without models or network access

From the repository root with the project environment installed, run both commands.

```sh
.venv/bin/python -m assurance.blind verify
.venv/bin/python -m pytest -q tests/test_blind.py tests/test_blind_drafts.py
```

For a separate replication, use an offline loopback Ollama server with the exact two local model tags already installed. The collector rejects a reused directory and remote model entries. It never downloads a model. A fresh draw exercises the same six known rule families.

```sh
.venv/bin/python -m assurance.blind run .local/blind-replica --port 11434
.venv/bin/python -m assurance.blind verify .local/blind-replica
```
