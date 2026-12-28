# Earlier investigations

[Release decision](V11.md) · [Current model study](AI11.md) · [Engineering guide](README.md)

These experiments use separate fixtures and scoring rules. The linked reports identify the evidence for each finding.

## What if the reference is wrong too?

I removed the second approved credit from both implementations in a controlled replay. The previous gate cleared the repair while **4,990 synthetic orders were short by $253,274.10**. The new gate reconstructs the expected credits independently. It stopped on order 2.

Run `.venv/bin/python -m scripts.replay_gap` after [native setup](../README.md#native-setup) to compare the archived and current gates on identical orders. [Results for five scenarios](../evaluation/v8.4/gate-comparison.json) · [How the oracle works](ORACLE.md) · [Decision-specific reports](INCIDENT84.md)

## What would change your decision?

| Evidence | Finding |
| --- | --- |
| [10,000 paired orders](DECISIONS_V8.md) | 99.9% matched the reference. All ten concurrent orders diverged. Rollback alone left $100 in excess credits. |
| [Four-way test comparison](FORENSICS.md) | A changed fee test agreed with the defective code. The independent calculation exposed a missing cent. |
| [108 new local model replies](BLIND84.md) | The larger model correctly calculated 881 cents and approved a receipt for 880. Both models approved three faulty receipts each. |
| [76 earlier local model replies](ADVICE.md) | Qwen 27B scored 12/12 on original cases, 8/12 after one decisive edit and 9/12 after cosmetic changes. All 38 3B replies failed strict parsing. |
| [Java → PostgreSQL → Chromium](INTEROP.md) | Two adjacent payment IDs collapsed to one JavaScript number. Strings preserved both identities. |

[Inspect the failure log](FIELD_NOTES.md) · [Use the CLI](COMMANDS.md) · [Try the VS Code integration](INTEROP.md#read-a-decision-in-vs-code) · [Review the original ten-check case](V7.md)

## A correct closing balance can hide a declined payment

One $25 debit temporarily posted twice. During the six-minute gap a customer's $960 purchase was declined. The reversal restored the closing balance to $975. [Investigate the three releases](LEDGER.md) and find the first moment the available balance was wrong.

[![A timeline shows the $950 balance below the $960 authorization threshold before a refund restores $975.](../showcase/ledger-v70.png)](LEDGER.md)

## Why one cent matters

Start with $1,000. A $25 retry leaves the candidate with **$950** and both repairs with **$975**. Every response says the payment settled. The balance exposes the duplicate debit.

Now retry **$500.01**. The balances agree, but the partial repair checks the remaining funds before recognizing the first debit. Only the complete repair confirms the original payment. A receipt assertion catches the second failure.

[![All balances show $499.99. Only the complete repair returns a settled receipt.](../showcase/briefing-v51.png)](INTERVIEW.md)

[Candidate](../bank/settlement.py) · [Partial repair](../bank/previous.py) · [Full repair](../bank/repaired.py) · [Executable diagnostic](../tests/probe_timeout.py) · [Browser-to-provider parity](../tests/test_studio.py)

## What the evidence supports

| Question | Observed result |
| --- | --- |
| [Can the runner redefine coverage?](V7.md) | The independent registry blocks both a 7/7 run missing three cases and a 10/10 run that substituted a $25 retry. |
| [What happens after commit?](LEDGER.md) | A new worker recovered a single debit after the first worker exited. Four concurrent processes also produced just one posting with a stable key. |
| [How reliable is a confident AI answer?](RESEARCH.md) | In a matched eight-case study Qwen 27B averaged 99.375% confidence and was exactly correct four times. The smaller model failed the strict reply format. |
| [How small can a regression suite be?](RESEARCH.md) | Five probes preserved nine detectable faults. Checking debit identity exposed a tenth. |
| [Can a green job prove a release is ready?](PUBLIC_REVIEW.md) | Two jobs passed on a real PR in another repository. Missing checkout and assertion evidence kept the assessment at **Insufficient evidence**. |
| [Did the compatibility fix hold up?](CONTRACT_STUDY.md) | After [removing 84 false alarms on known cases](INDEPENDENT.md), the unchanged checker matched **48/48** new synthetic request and response comparisons. All **8/8** review controls stayed in review. |
| [Can we trust an AI recommendation?](ADVERSARIAL.md) | On six paired cases, Qwen Coder 3B endorsed all eight unsupported packets. A separate 27B run endorsed none. The modes differed. A human owns the decision. |
| [What did the original suite miss?](BENCHMARKS.md) | Five of six seeded faults survived the baseline. Seven targeted probes caught all six. |

The [earlier AI trial](TRIALS.md) includes recorded replies from ChatGPT, Claude, GitHub Copilot, Codex and two local Qwen models. The later paired trial uses local models only. Both studies replay offline without API credentials. These small exercises support specific observations about the tested cases. They cannot establish a provider ranking.
