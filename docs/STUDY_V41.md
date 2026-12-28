# Release Intelligence · v4.1 study notes

**The corrected fixture changed three case labels at the test level. The five discovery totals stayed the same.** This offline replay used the original 28 sets of choices and made zero new model requests.

[Original protocol](../evaluation/v4/protocol.json) · [Saved selections](../evaluation/v4/predictions.json) · [Replay and controls](../evaluation/v4.1/replay.json) · [Corrected MCP export](../evaluation/v4.1/bridge.json) · [Checksums](../evaluation/v4.1/manifest.json)

## What the original experiment measured

Each method had one test slot per synthetic change. Fourteen changes contained defects. Eleven could be detected using the offered tests. A discovery required an eligible selection that exposed a defect. A rejected answer or abstention still used the slot. Twenty inputs had already been inspected. These results describe this specific case set.

For the three direct methods, compare the outcome of the selected test with the credit it earned under the original eligibility rules.

| Method | Defects exposed | Credited discoveries | Exposed without credit |
| --- | ---: | ---: | --- |
| Rules | 9/14 | 9/14 | None |
| Qwen2.5 Coder 3B | 3/14 | 3/14 | None |
| Qwen3.5 27B | 4/14 | 3/14 | Case 14 |

The combined strategies reuse recorded responses. The following table lists the credit each strategy earned on both fixtures and the requests actually sent during the original study.

| Method | Original trials | Generation requests | Retries included | Saved replies reused by strategy | Credited on v4 | Credited on v4.1 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Rules | 28 | 0 | 0 | 0 | 9/14 | 9/14 |
| Qwen2.5 Coder 3B | 28 | 28 | 0 | 0 | 3/14 | 3/14 |
| Qwen3.5 27B | 28 | 29 | 1 | 0 | 3/14 | 3/14 |
| 27B with rules fallback | 28 | 0 | 0 | 28 | 9/14 | 9/14 |
| Selective second opinion | 28 | 0 | 0 | 8 | 9/14 | 9/14 |

Both Qwen models ran locally in the original study. The first 27B schema request returned HTTP 501. The runner retried in text mode and applied the same validator. Each generation attempt counts once, including this retry. Model inventory reads fall outside this count. A missing model digest stops the collector before generation and adds zero requests.

The historical metrics file used the field `calls` to count recorded timings. It included reused 27B timing samples for the two combined strategies. The v4.1 report separates trials, generation requests, retries and reuse. Only the two direct model runs have independent model timings.

ChatGPT, Codex, Claude and GitHub Copilot support manual imports. No hosted assistant participated in this experiment. Manual product labels are unverified.

## Why selection, citation and discovery are separate

The original rules could select by priority alone in cases 3, 4, 11 and 25. Models had to cite a related line in the supplied change. This difference affects the comparison. In the **AI study**, use **Inspect scoring for case** to see all three decisions for any case.

- In case 3 both the rules and the smaller model selected the exact-balance test. The rules qualified by priority. The model cited an unrelated line. The test passed.
- In case 14 the larger model proposed a completed-payment replay. That test exposed a balance mismatch during a separate local check. Its citation was rejected, so it received zero discovery credit.

To reproduce the first table, group the [original_grades entries](../evaluation/v4.1/replay.json) by method. Count cases with a nonempty `failed_fields` list for exposure and cases with `credited: true` for discovery credit. An empty list means the catalog test passed. A null value means the selection could not be evaluated within the offered inventory. Each case contributes at most one to each count, even if several assertions failed.

## Which fixture changed

The original overdraft variant credited a payment when the requested amount exceeded the remaining balance. That also affected retries after a lost confirmation. In cases 2, 16 and 27 a valid $1,000 debit on a $1,000 account could leave $1,000 after retry despite one recorded debit.

The v4.1 fixture admits an excessive payment exactly once, then reconciles the existing debit. The same API probes exercise both versions.

| Payment after a lost confirmation | Expected | Historical v4 | Isolated v4.1 |
| --- | --- | --- | --- |
| $1,000.00 | Settle once with $0 | Settled with $1,000 | Settled with $0 |
| $1,000.01 | Reject and retain $1,000 | Settled with $2,000.01 | Settled with −$0.01 |

The second row deliberately preserves the overdraft defect. The original case study and interactive trial replays use the historical fixture. The **v4.1 control** in the AI study and the versioned replay file show the isolated comparison.

## Corrected coverage export

The MCP server reads four synthetic examples from the v4.1 export. The `diagnostic` field names the requested probe, `gaps` lists only tests absent from that case’s inventory and `fields` lists failed assertions. Only case 4 lacks its requested test. Cases 5, 8 and 16 have the requested test available. The original v4 bridge file is retained as historical evidence.

## Reproduce locally

After [setup](../README.md), run the following from the repository root. The first command verifies the original outputs, exercises eight probes per case against each fixture and compares every generated supplement byte with the saved files. The second runs regression checks including repeated callbacks, missing-model accounting and changed exports.

```sh
.venv/bin/python -m assurance.lab.archive
.venv/bin/python -m pytest -q tests/test_study41.py
```

To save a separate copy, use `.venv/bin/python -m assurance.lab.archive --output .local/study-replay` with an unused directory. The scorer defaults to the v4.1 fixture for fresh study folders. Use `--fixture v4` to reproduce the historical scoring format in a copy. The archived folder itself is protected against score writes.

For the optional [MCP setup](V4.md#reproduce-locally), run `.local/bridge/bin/python scripts/check_bridge.py`. It checks nine scoped reads, including the fields for all four examples, and eleven denials through the actual stdio client.
