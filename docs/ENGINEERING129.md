# Engineering decisions behind Release Intelligence

[Home](../README.md) · [Interview demonstration](INTERVIEW129.md) · [Earlier decision records](decisions/README.md) · [System background](ARCHITECTURE.md)

![Four separate evidence paths from Git, ordered refunds, PostgreSQL and saved model replies to a reviewer](architecture-v13.svg)

The Next.js dashboard and Python CLI present evidence from four independent paths. A person owns the release decision. The application cannot deploy a build.

| Evidence | Execution boundary | What a reviewer can verify |
| --- | --- | --- |
| Git, Maven and JUnit | A local [command](REGRESSION129.md) runs five builds per case and three more per case with the assertion removed. The UI shows recorded results. | For both the due date and the rebate, the new check passes on the original, fails on the change and passes on the repair. |
| Refunds | The Git merge and exposure study are separate records. FastAPI runs three ordered [Python replays](../assurance/field/lab.py). | The original code overpays. A blanket rejection withholds a valid $40. |
| Concurrent writes | FastAPI runs two PostgreSQL sessions against disposable tables. A saved file retains observations from one [experiment](DB124.md). | The second session waits under both policies. Only the guarded write rechecks the remaining balance. |
| Model advice | The [AI lab](AI124.md) scores saved local Qwen replies against independent arithmetic. | The hybrid sent eight additional valid charges for review on the 24-case follow-up. |

## 01 · Check the identity of the missing test

A green build reports only the tests that ran. In [LOAN-14](../examples/library/policy.json) the policy explicitly maps the equality boundary to `library.LoanTest::dueDayIsInclusive`. When the change touches the mapped file and the report lacks this identity, [the CLI](../assurance/rollout/cli.py) blocks the change. A report can identify a missing test or a failed test. The name alone cannot show whether a passing test still contains its assertion. On the green rebate build, **Hold** is the reviewer’s recommendation and **BLOCK** is the automatic policy result for missing evidence.

**Cost.** A renamed check can block a build until its map is reviewed. We accept this because guessing that a nearby test is equivalent would hide an untested boundary. [Reproduce the missing and failed states](../tests/test_regression129.py).

## 02 · Generate the expectation from the contract

The [generator](../scripts/regression_replay.py) reads an inclusive due-date contract. A second template uses the [rebate rule](../evaluation/v12.11/rebate/contract.json) to compute the expected cents. Each adds a JUnit assertion to a clean test copy. Neither treats the candidate's own answer as the expected value. The recorded run checks the precise failing assertion, then uses identical test bytes on the original and the repair.

**Cost.** Each template handles one explicitly supported rule. A new requirement needs a new reviewed rule or a human-authored test. A shared error in the written rule is still possible. This is a bounded demonstration of test generation.

## 03 · Observe a lock before claiming concurrency

A timed delay cannot tell us whether a writer actually waited. The [database experiment](../assurance/field/refunds.py) queries PostgreSQL for the blocking session before releasing the first transaction. The test checks committed credits, remaining funds and writer order. A limit-only check would miss an underpayment.

**Cost.** Controlling the schedule makes failures repeatable but cannot estimate their production frequency. The [comparison view](EVIDENCE129.md) separates timing differences from payment differences.

## 04 · Give the model an advisory role

The program, its test and the model agreed on the wrong utility bill. Instead of accepting agreement as proof, the [scorer](../assurance/blindfirst/scoring.py) compares a rule-only policy, the model and a hybrid, including the cost of unnecessary referrals.

**Cost.** Recalculation needs domain logic. For these charges that cost is justified by the observed shared errors. A broader claim about another model or business rule would need a separate study.

## 05 · Restore choices without restoring a live verification

[Drafts](UX129.md) keep the review step and selections in the current tab when permitted. Exported evidence can be inspected elsewhere. After restoring a file or refreshing, a reviewer must run the controls again before exporting a new decision.

**Cost.** A new verification takes another round trip. It prevents a saved result from being mistaken for a fresh observation. A matching checksum checks consistency. It cannot identify the author.

## 06 · Verify the numbers a reviewer reads

The [local runner](VERIFY.md) executes the suites and retains reports. The [publication check](../scripts/scorecard.py) compares every suite fingerprint and count against a checked-in record, then checks the exact delimited README section. A [standalone checker](VERIFICATION11.md) independently recounts anonymous outcomes and compares the test identities across browsers. The source ZIP digest is kept outside the ZIP to avoid a circular dependency. The workflow runs recovery separately.

**Cost.** A deliberate change to the suite requires a [scorecard refresh](V160.md#rebuild-the-candidate). A matching test identity does not prove that an assertion is strong. [Removing only the assertion](REGRESSION129.md#can-a-passing-test-miss-the-bug) demonstrates that the same JUnit identity can survive a change while losing the ability to detect it.
