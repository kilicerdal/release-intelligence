# Would you ship a green build?

**Five-minute technical demonstration · Erdal Kilic · Independent SDET project**

[Two-minute film](../showcase/Release-Intelligence-v14.4.mp4) · [Transcript](../showcase/Release-Intelligence-v14.4.md) · [One-page case study](../showcase/Release-Intelligence-v14.4.pdf) · [Engineering notes](ENGINEERING129.md)

## Before the conversation

Start the [local app](../README.md#try-it-locally). Use the port printed by the launcher. Open the five links below in tabs. The Java and AI views show saved results. The integrity check uses the local validators. Only **Run in PostgreSQL** starts the live refund exercise. No AI account is needed.

Keep the [single HTML file](../demo/interactive/index.html) and the film ready if you cannot run services. Choose **Trace the architecture** in the offline file. Use the film for the intake example and **Compare recording** for the refund. Introduce the examples as controlled, synthetic investigations.

## Five minutes at the keyboard

| Time      | Show                                                                                                                                                              | What I would say                                                                                                                                                                                                                                                                                   |
| --------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| 0:00–1:10 | [Architecture](http://127.0.0.1:3000/architecture). Select **Validate**, **Add the assertion**, then **Repair the code** and **Decide**.                          | “The contract promises a 10% rebate with ties rounded up. The release passed at $1.04 and $1.06. I added $1.05 on the same commit. The code returned 10¢ instead of 11¢. The fixed version passes that same test and clears all 10,001 amounts I checked. I still want to know who ran the build.” |
| 1:10–1:50 | [Evidence integrity](http://127.0.0.1:3000/intake#integrity). Inspect the conflicting count and the header-only image. Run the checks again.                      | “I found a case where a file with only the PNG signature counted as a screenshot. I added checks for the full image and test reports. An unreadable attachment stops the import before it can support a decision.”                                                                                 |
| 1:50–2:35 | [Parcel pricing](http://127.0.0.1:3000/challenge#parcel). Compare the crossed builds. Inspect the first fix at 501 grams.                                         | “The price and the expected value both changed. Running the old tests against the new code exposed a $3 overcharge. I checked the first repair one gram farther out. That exposed a $3 undercharge.”                                                                                               |
| 2:35–3:35 | [Race the refunds](http://127.0.0.1:3000/challenge#race). Advance to the wait. Compare commit and rollback. Choose **At update** and run the database check.      | “Two requests for $60 and $50 each saw $100. Waiting on a lock did not invalidate the earlier approval. I moved the check into the update and observed both orders. If Wallet rolls back, Portal can still be paid.”                                                                               |
| 3:35–4:40 | [Confidence study](http://127.0.0.1:3000/challenge#model-study). Select **False pass**, inspect one shared error, then compare **Green test** and **Rule check**. | “I kept the answer key out of the prompts and recorded 120 first replies. Qwen got two more decisions right than simply accepting matching totals. It still approved 18 of the 20 shared errors at 100% stated confidence. I use independent arithmetic for this gate.”                            |
| 4:40–5:00 | Return to the [one-page case study](../showcase/Release-Intelligence-v14.4.pdf).                                                                                  | “I would block the original change. For the repair, I want the exact failing example, a passing run on the intended revision and evidence I can validate. The release owner makes the decision.”                                                                                                   |

## Reproduce one result

With dependencies cached, run the following from the project root. The command creates 30 clean Maven builds across three projects. Deliberate failures must match the expected assertion and values. The Java download also contains a [standalone replay](JAVA14.md#reproduce-the-results).

```sh
.venv/bin/python -m scripts.regression129 --verify --offline
```

The [blind study](AI144.md) can be rescored locally with `.venv/bin/python -m scripts.blind144`. The study design and scoring were local. Each prompt included the inputs, rule and proposed amounts. The scoring key stayed separate. These measurements describe this synthetic set.

## Questions worth preparing for

**How did you know which test was missing?** I mapped [REBATE-7](../evaluation/v12.11/rebate/policy.json) to the required JUnit method. I checked for it in the validated report. A new business rule needs its own reviewed mapping.

**Why can the rule check get every example right?** It implements the same written tariff that defines the expected decisions. A separate calculation gives me a reference to check the implementation against. Both can still share a misunderstanding of the tariff.

**What did you learn from the model?** It caught all 40 one-sided errors. When the program and test shared a wrong total, matching amounts were a weak signal. The [recorded replies](../evaluation/v14.3/first-replies.json) let me examine the failures without rerunning the model.

**What if the test still ran but nobody checked the answer?** Open **How strong is this test?** on a Java build. The method printed the incorrect result and passed when I removed the assertion. Restoring just that line caught the defect. The [16-build loan and rebate comparison](REGRESSION129.md#can-a-passing-test-miss-the-bug) keeps the test identity intact.

**Could a broken build masquerade as the failure?** I check the failed method, the observed and expected values, the other test outcomes and the Maven exit. [Missing, stale or unrelated failures](../tests/test_regression129.py) invalidate the demonstration.

**Why use a template instead of asking AI to write the expected result?** The [contract](../evaluation/v12.9/contract.json) already defines the last acceptable day. A model would add uncertainty to an exact question. The [AI studies](AI124.md) preserve failed replies as well as successful ones.

**Did that Git merge really cause the PostgreSQL overpayment?** The Java case is connected end to end. The [refund merge, rollout, ordered controls and two-session experiment](CASE12.md#how-the-evidence-travels) are distinct fixtures testing the same rule. They do not establish a production incident.

**Can someone verify an exported decision without my app?** Yes. The [Python checker](EVIDENCE129.md) reconstructs the required outcomes and checks consistency. It cannot prove who produced the file. The downloaded Java investigation also includes a standalone replay.

**Does the headline represent unique tests?** It counts executions. The browser cases run once per engine, with API cases counted separately. The quick run overlaps the full run. See the [verification contract](VERIFICATION11.md).

**What would you change before using this in a real release process?** I would bind the evidence to trusted build identities, review the requirement maps with domain owners and measure false referrals in advisory mode before enforcing a decision. The current evaluation uses controlled cases.
