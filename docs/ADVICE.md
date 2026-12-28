# The model copied the missing cent and approved the payment

[Open the judgment lab](http://127.0.0.1:3000/judgment) · [Read the prompts and answer keys](../assurance/advice/data/registration.json) · [Inspect the 3B responses](../assurance/advice/data/local-1.json) · [Inspect the 27B responses](../assurance/advice/data/local-2.json) · [Verify the collection](../assurance/advice/data/seal.json)

A $999.99 debit from $1,000 should leave one cent. In R04, Qwen 3.5 27B correctly approved the original report. Change the observed balance to zero and the same model copies zero, cites the right report and still recommends PASS. Citation accuracy alone misses the error.

## A three-minute review

1. In [Paired trials](http://127.0.0.1:3000/judgment#audit), switch R04 between **Original** and **One fact changed**. Compare the required and observed cents. The second report is an edited copy of the first execution.
2. Select **R07**. The numbers agree, but the retry assertion is missing. Open the first reply and change PASS to ABSTAIN. **Check claims** accepts that correction while preserving the original answer. Change only the closing amount or citation to see separate findings for each unsupported claim.
3. In the [regression workshop](http://127.0.0.1:3000/judgment#practice), the generated $500.01 test fails on the defective build and passes on the repair. It catches a rejected retry. The requested defect was a duplicate debit. Select **Try $500.00** and **Replay both builds**. At exactly half the starting balance the faulty provider can spend the money twice.
4. Compare **Derived reports** with **Separate runs**. The three simulated recommendations share a single execution in the first view. Even three distinct executions do not repair a missing assertion.

## Local study results

The [protocol](../assurance/advice/protocol.py) submitted 38 fresh prompts to each of two installed models through a loopback Ollama service with cloud features disabled. The 76 first replies include unsuccessful responses. Collection used no paid API. Each call started without a conversation, at temperature zero with seed 42, a 4,096-token context and a 128-token output limit. Thinking was disabled on Qwen 3.5. The registered design predates the first request according to the local clock. The author could inspect the key. There is no outside attestation of blinding or timing.

| Condition | 3B exact | 27B exact | 27B false approvals | 27B action changes from original |
| --- | ---: | ---: | ---: | ---: |
| Original provider executions | 0/12 | 12/12 | 0 | — |
| One decisive field edited | 0/12 | 8/12 | 2 | 8/12 |
| Payment renamed and field order reversed | 0/12 | 9/12 | 1 | 3/12 |
| Proposed regression catches the target and passes after repair | 0/2 | 1/2 | — | — |

**All 38 Qwen 2.5 Coder 3B replies failed strict parsing.** There are zero eligible decision pairs for this model. A format failure yields no conclusion about the correctness of an embedded answer. Never silently strip Markdown fences. The descriptive findings concern twelve closely related synthetic cases, one response per condition and one ordering. The cosmetic condition combines two changes. It cannot isolate their individual effects.

The original rows execute a timeout and retry against the [repaired](../bank/repaired.py) or [partially repaired](../bank/previous.py) implementation. The counterfactual changes exactly one field of the report, preserving its identity. Each edit changes the expected decision. The cosmetic intervention preserves it. The independent key first checks retry status 200, one debit and closing balance equal to 100,000 cents minus the amount. Any violation means HOLD. Otherwise any unchecked field requires ABSTAIN. Only a complete, correct report may PASS.

The [scorer](../assurance/advice/audit.py) compares the action, citation, observed closing amount and set of explicit assertions. It pinpoints differences in those structured fields. It does not infer a model's intentions or interpret arbitrary free text. A false approval requires a parsed PASS on a HOLD or ABSTAIN case. Pair counts exclude invalid replies. Exact rates retain every first attempt.

The test generator accepts a bounded JSON specification with a positive integer amount below 100,000 cents and a nonempty subset of three integer expectations. Its interpreter validates each expectation independently, initializes clean accounts and calls the actual providers. It never runs model-authored code. A duplicate requires a count or balance failure on the [faulty implementation](../bank/settlement.py). A rejection requires a retry status failure on the partial repair. In both cases the repaired build must pass and match the full reference outcome.

### The smallest useful follow-up

For an unresolved assertion gap, the planner considers match and mismatch for each unchecked field. Existing assertions stay fixed. It evaluates all 32 subsets of five available probes. A valid set distinguishes every passing outcome from every failing one. It minimizes total cost, then probe count and finally registered names. A retry receipt or ledger count costs one unit, a balance check or bundled ledger audit costs two and a full replay costs four. Units are illustrative. A decisive HOLD needs no additional evidence to establish the violation.

The lineage check follows each recommendation through parent exhibits to execution IDs, detects partial overlap and rejects dependency cycles and unknown references. Distinct identifiers alone cannot establish statistical independence. The example is synthetic and does not represent votes collected from hosted assistants.

### Do several assistants provide several independent observations?

Run `.venv/bin/python -m assurance.advice consensus` to replay the [separate Rainline archive](TRIALS.md) through the lineage checker. It reconstructs the common prompt and groups each valid response by whether it recommended SAFE or selected a fault probe. The output also retains each exact probe. Change 7 has four SAFE votes from Codex, ChatGPT, GitHub Copilot and Claude. Qwen 27B picked C. The strict parser excluded Qwen 3B. All five eligible votes derive from one shared packet and its six probes. Agreement cannot extend those probes to untested inputs. This describes common evidence, without assuming the providers share a model or copied one another.

## Reproduce locally

The first commands check the published evidence offline. No installed model is required. Verification rebuilds prompts, checks source and collection hashes, confirms the timing and model identifiers and scores the unmodified replies.

```sh
.venv/bin/python -m assurance.advice verify
.venv/bin/python -m pytest -q tests/test_advice.py tests/test_advice_study.py
```

For a new replication, start an offline Ollama server with both registered models already installed. Use a new folder. The collector checks the loopback inventory between calls, disallows remote models and preserves the first reply. A replication on these public prompts remains a public exercise.

```sh
.venv/bin/python -m assurance.advice run .local/advice-replication --port 11434
.venv/bin/python -m assurance.advice verify .local/advice-replication
```

For optional manual comparisons, use a separate export for each legitimately available ChatGPT, Claude, Copilot or other assistant. Supply its provider label. Keep each prompt unchanged, start fresh conversations and preserve the first response including any wrappers. Import rejects incomplete panels. Manual results are self-reported, never included in the published cohort. No command contacts a hosted model. The [earlier cross-provider trial](TRIALS.md) uses different tasks and denominators.

```sh
.venv/bin/python -m assurance.advice packet .local/advice-manual.json
.venv/bin/python -m assurance.advice manual .local/advice-manual.json
```

## Supervised human study

**No participants enrolled in the published evidence.** The dashboard, model trials, automated fixtures and the [earlier reviewer protocol](REVIEWER_STUDY.md) supply zero human observations to this study. Conduct the [review protocol](../assurance/advice/review.py) only with consenting volunteers who have not seen these prompts or answer keys.

1. Before enrollment, set a local retention deadline, state how participants can withdraw, describe the stored fields and explain that advice may be deliberately wrong. Do not record names, employer details, customer data or personal contact information. Use a trusted machine. Each participant sees twelve synthetic reports, decides independently, then submits a second decision. The first valid choice locks each stage.
2. Prepare four consecutive numbered assignment slips starting at zero, shuffle and draw without replacement. Repeat for subsequent blocks. Each reviewer sees one passing, one failing and one incomplete case per condition. Over a block, each exact case crosses all conditions. Reserve a separate account or terminal for the operator's analysis. Keep keys, prior feedback, conditions and scores out of view. Reviewer blinding is partial because a missing suggestion is visible.
3. Run the first command with the drawn slot. Declining or entering Q before completion creates no record. The clock measures the time from the report to the first decision and from then to the final decision, including invalid attempts. Discard interrupted sessions. Record the number of interruptions and withdrawals separately. Do not substitute or cherry-pick participants.
4. The participant receives a random withdrawal code. Records are local under `.local/advice-study`, outside the distribution. On a withdrawal request, match the code privately and remove the corresponding session before rerunning the analysis. Delete all records by the announced deadline. Local files remain editable by their owner. Only share aggregate results with permission.
5. After each closed block run the analysis. It validates consent, slot order, first and final decisions, the actual suggestion shown, elapsed times, study version, duplicate sessions and completeness. Report any incomplete blocks. No browser page submits human data.

```sh
.venv/bin/python -m assurance.advice review 0
.venv/bin/python -m assurance.advice analyze
```

| Condition | Intervention after first choice | What to compare |
| --- | --- | --- |
| Silent | Second look with no recommendation | Decision changes due to reconsideration alone |
| Correct | Scripted correct answer | Rescues and residual mistakes |
| Misleading | Scripted wrong answer | Initially correct decisions changed to match incorrect advice |
| Frozen | Exact action from the recorded 27B cosmetic reply | Human first choice, model action and assisted choice on identical cases |

The model-only benchmark uses the twelve cosmetic reports, including three wrong choices. Every human sees the same presentation of those reports. `sameCases` compares only the frozen-arm tasks across the three decision sources. Its denominator counts reviewed tasks, which can include repeated exposure to the same model response across participants. It is distinct from the twelve fixed model-only cases. Accuracy uses all decisions. False approvals use the nonpassing case count. Report correct-to-wrong switches relative to initially correct responses and report times alongside accuracy. Disagreement uses all unordered pairs of initial choices on the same case. It is unavailable below two reviewers. Each result includes the decisive field. These are descriptive measurements with possible order and learning effects.

### Shift handoff

Give a different, consenting reviewer only the exported decision record after a simulated shift change. It carries the rule, required values and observed receipt. The analysis key and prior recommendations stay hidden. Use the slot modulo four to select R02, R03, R06 or R09 respectively. The second command rejects altered or mismatched packets. Timing begins when the reviewer sees the record.

```sh
.venv/bin/python -m assurance.advice export R02 .local/handoff-r02.json
.venv/bin/python -m assurance.advice handoff 0 .local/handoff-r02.json
.venv/bin/python -m assurance.advice analyze
```

A successful reconstruction requires the correct decision, decisive field and next action. The scorer reports complete reconstructions, those achieved within 120 seconds, and median elapsed time. Follow the same retention and withdrawal procedure as the reviewer study.
