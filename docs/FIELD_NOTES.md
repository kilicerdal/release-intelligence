# What the checks caught during development

[Release register](V8.md) · [Technical review](TECHNICAL_REVIEW.md) · [Regression exercise](COMMANDS.md)

## When the test and the product agree for the wrong reason

A 2.75% fee plus 35 cents on $100.20 rounds to $3.11. A processor truncated it to $3.10. Changing the expected value made the edited test pass. The [four-way comparison](FORENSICS.md#v72--when-the-tests-change-with-the-code) exposes the inconsistent expectation. This is a seeded defect. A real specification change still requires an authorized reviewer.

## When a test passes without paying the customer

An early generated regression accepted two successful responses with no credits. Its only monetary assertion was a ceiling. The [review](TECHNICAL_REVIEW.md) identified that missing lower bound. The [generator](../assurance/rollout/selection.py) now requires each approved amount in order. The permanent case is compared byte for byte with a fresh generation, and a subprocess executes it on both implementations.

## When a generated test is red for the wrong reason

At $500.01 the faulty implementation lacked enough funds to debit a second time. A generated regression caught the rejection. At $500.00 the second debit can actually occur. The [judgment lab](ADVICE.md) now distinguishes these signatures before crediting a model with detecting the requested defect.

## When a build report disagrees with itself

One Surefire report counted two tests but contained three cases. The [JVM integration](INTEROP.md) kept strict totals and separated the Jupiter boundary case from jqwik properties. Both builders now normalize to the same three named outcomes. A skipped build cannot carry forward a passing packet.

## When copied evidence looks independent

Several assistants can agree because they received the same incomplete evidence. The [lineage check](../assurance/advice/audit.py) follows derived reports back to their sources. A shared source contributes one underlying execution. Independent replications still need the relevant assertion.

## When the browser tests passed and the page was hard to read

All three browser engines passed their functional checks. The separate accessibility audit found pale text on a white card in the light-theme dashboard. The offline file looked correct because it did not inherit the dashboard's generic section style. The incident header now sets its background explicitly. Both render paths get separate scans.

## When 84 alarms obscured useful findings

The older compatibility check raised alarms on changes that relaxed requests or narrowed responses safely for the fixtures. The [original replay](INDEPENDENT.md) retains the baseline and the [follow-up study](CONTRACT_STUDY.md) records separate cases. The corrected 102/102 result and zero alarms on 84 known compatible examples describe the measured corpus. Unknown schemas still require review.
