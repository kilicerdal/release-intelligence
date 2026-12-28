# Release Intelligence · Version roadmap

Historical document · [Current review candidate](../README.md) · [Original phases 11–20](V2.md) · [v2 evidence](V2_VERIFICATION.md)

**Proposed phases 11–20 · Local first · $0 in new service fees · Human release decisions**

[Original ten phases](ROADMAP.md) · [Recorded verification](VERIFICATION.md) · [Evaluation and limitations](EVALUATION.md) · [First sprint](#first-sprint) · [Scorecard](#scorecard)

The next demo should let a QA lead answer one more question after finding a critical gap. **What evidence would change my decision?** A reviewer should be able to trace a green build to a missing check, reproduce the harm, compare two proposed fixes, and decide whether to release the corrected revision.

Treat the current local implementation as the proposed v1.0.0 baseline. All version numbers, effort ranges and acceptance criteria below are planning recommendations. No version tag, hosted run or deployment is implied.

## Release sequence

| Phase | Version | What the reviewer gains | Engineering days |
| --- | --- | --- | ---: |
| Baseline | v1.0.0 | Reproduce the original demonstration and measurements | 1–2 |
| 11 | v1.1.0 | Compare a defect, a partial repair and a verified repair | 3–5 |
| 12 | v1.2.0 | See precisely which business outcomes a test checked | 4–6 |
| 13 | v1.3.0 | Identify the PR revision each result and decision belongs to | 4–7 |
| 14 | v1.4.0 | Trace changes across files, services and customer journeys | 5–8 |
| 15 | v1.5.0 | Choose the next test under a time limit | 4–6 |
| 16 | v1.6.0 | Investigate failures across revisions and reruns | 4–7 |
| 17 | v1.7.0 | Review changes since a hold and document the final decision | 3–5 |
| 18 | v1.8.0 | Onboard a Java test suite through configuration | 5–8 |
| 19 | v1.9.0 | See whether the local AI contributes measurable value | 4–7 |
| 20 | v2.0.0 | Reproduce the case study and evaluate the product independently | 4–6 |

Budget **41–67 focused engineering days** for one engineer, including tests and documentation. This is a rough sizing estimate. Outside reviewer availability, hosted validation and major redesigns would add time. Re-estimate after v1.2 using actual effort. The first portfolio milestone is v1.2, approximately 8–13 days including baseline preparation.

## Evidence behind the priorities

- In the [local verification report](VERIFICATION.md), all nine Northstar candidate checks pass. Four call the changed endpoint, three execute the changed line, and none tests a lost confirmation. The isolated probe observes $950 where the customer should have $975.
- In the [30-candidate executable exercise](../evaluation/holdout/metrics.json), CI detected 8 of 15 defective candidates. Release Intelligence requested review on 14 of 15. It also flagged 10 of 15 safe candidates with evidence gaps. A review request says something about the evidence. It does not establish a defect.
- In the [stored predictions](../evaluation/holdout/predictions.json), both the rules and local Qwen Coder chose the timeout test on **all 16 eligible candidates**. The [oracle](../evaluation/holdout/oracle.json) shows six had defects. Two involved timeouts, two involved exact balance, one involved replay and one involved insufficient funds. Each method exposed two defects in 16 opportunities, or two of six among defective candidates. The current catalog cannot select an exact-balance test.
- The [authored fixtures](EVALUATION.md) include 7 of 9 matching failure classifications. The two unknown results warrant investigation with additional evidence. Training on those same messages would weaken the next comparison.

These are related synthetic examples. They support the order of work. They cannot estimate performance on a team's production releases.

## v1.0.0 · Preserve the starting point

**Deliver.** Save the current nine-check candidate, separate failing diagnostic, Parcel example, test inventories, policy version, source fingerprints and benchmark labels as a reproducible local reference. Include a short recovery guide and a manifest of files suitable for sharing. Exclude local databases, credentials, traces with sensitive data, generated caches and private review records.

**Accept when** a clean installation following the README reproduces the original $950 failure and Parcel's Ready result. Verify the saved benchmark inputs and outputs remain unchanged. Record the source revision once local version control is established. Keep GitHub publication a separate step.

## Phase 11 · v1.1.0 · Prove the repair

**Reviewer experience.** Open the green candidate, select the missing behavior and compare the observed outcomes across three implementations. Highlight which failure was introduced by this change and which already existed.

A direct local check of the [candidate](../bank/settlement.py) and [previous implementation](../demo/settlement.before) used a fresh $1,000 account for each amount, a forced timeout after the first debit and a retry of the same transfer. The first two result columns were observed at function level. The last column defines the proposed acceptance criteria.

| Amount | Candidate with attempt-based key | Previous stable key alone | Required after repair |
| ---: | --- | --- | --- |
| $25.00 | $950, two debits, settled | $975, one debit, settled | $975, one debit, settled |
| $500.00 | $0, two debits, settled | $500, one debit, settled | $500, one debit, settled |
| $500.01 | $499.99, retry 409, unconfirmed | Same | $499.99, one debit, settled |
| $999.99 | $0.01, retry 409, unconfirmed | Same | $0.01, one debit, settled |
| $1,000.00 | $0, retry 409, unconfirmed | Same | $0, one debit, settled |
| $1,000.01 | Both attempts rejected, zero debits | Same | $1,000, zero debits, rejected requests |

The previous implementation checks available funds before recognizing a committed debit. After a payment consumes more than half the balance, the retry cannot pass that check. Restoring the previous key alone leaves this failure intact.

**Build**

1. Keep the original broken demo selectable. Add a separate corrected fixture that recognizes a committed payment before checking funds for a new debit. Scope payment identity to the account. Protect the check and debit together in the sandbox.
2. Extend SET-104 to require eventual confirmation after the timeout. Add SET-105 for a first payment exactly equal to available funds. The latter covers the separate strict-comparison defect missed in candidate 4 of the executable exercise.
3. Run the matrix through the API. Add repeated timeouts, successful replay, simultaneous retries, and two distinct payments with the same amount. Include a browser journey that checks the displayed balance and final state.
4. Show expected and actual debits, balance, state, response sequence and linked test artifacts side by side. A diagnostic remains read-only. A repaired revision receives a fresh candidate run with the new tests included.

**Accept when** the original nine checks still pass, the new checks expose both failure modes, the previous implementation fails the high-value retry, and the repaired candidate passes every new case. Replaying an existing result must leave the original assessment and decision history intact. A person still signs off.

## Phase 12 · v1.2.0 · Show what the test actually proved

**Reviewer experience.** Select SET-104 and see the difference between executing a line, exercising a retry, and verifying the customer's money.

**Build**

- Extend [observations](../observations.py) with structured assertion records from reviewed test helpers. Include scenario, test identity, payment identity, observed and expected values, comparison, result, source and artifact reference. Keep manually declared assertions distinguishable from captured results.
- Show the chain from requirement to request sequence to checked outcome. For SET-104 require the same payment, timeout then success, one debit, correct balance and settled state. Explain each missing link in everyday language.
- Run controlled mutations against the repaired sandbox. Reintroduce per-attempt keys, move the funds check ahead of duplicate recognition, change the balance boundary, and remove a balance assertion from an otherwise passing test. Separate product mutations from weakened-test controls.

**Accept when** every named product mutation fails a relevant test. A status-only test, wrong-payment retry, missing assertion or incidental setup call cannot establish full support. A corrupted artifact yields Insufficient evidence. Older snapshots retain their original interpretation and policy version.

**Portfolio checkpoint A.** Record a 90-second walkthrough of a passing test that checked the wrong thing and the exact assertion that catches the defect.

## Phase 13 · v1.3.0 · Bind evidence to the exact revision

**Reviewer experience.** Switch between two open PRs in the same repository. See exactly which commit was tested, which run supplied each result and whether a newer commit needs review.

**Build**

- Replace project-wide latest selection with a review keyed by project, repository, PR and head revision. Track base, tested commit, workflow run, attempt, artifact digest, collector version and time. Distinguish a tested merge revision from the PR head.
- Extend the [GitHub reader](../github_import.py) and [API](../server.py) with revision history, stable deep links, replay protection and explicit reasons for rejecting mismatched evidence. Preserve the existing narrow importer until each new path is tested.
- Use disposable local Git histories and recorded API responses first. Include a delayed old run, duplicate delivery, a changed base, force-push, fork, missing artifact and incomplete check suite. Never execute code supplied by an imported PR.

**Accept when** two concurrent PRs and out-of-order runs cannot borrow results, decisions or approvals. A stale result remains inspectable but cannot satisfy a new revision. Verify a real read-only import separately on an authorized repository with no paid usage before claiming hosted compatibility.

## Phase 14 · v1.4.0 · Map multi-file impact

**Reviewer experience.** Click a changed file and follow a specific path through a component, API, journey and requirement to its tests. See why unrelated checks are excluded.

**Build**

- Introduce a versioned map of owned components, paths, shared dependencies, API operations, journeys and requirements. Mark each relationship as reviewed, inferred or observed. Show its source.
- Exercise changes to the settlement provider, shared amount validator, portal, API response shape, configuration and tests. Include rename, delete, unknown path, documentation-only change and dependency cycle cases.
- Validate consumer and provider expectations around amounts, status codes and response fields. Introduce Pact only if two components evolve independently and a compatibility failure can be demonstrated.

**Accept when** a reviewed fixture matrix lists the expected affected and unaffected requirements for every change. All seeded critical dependencies must appear. Unmapped executable code stays visible and prevents an unsupported Ready verdict. Cycles terminate, duplicates count once, and documentation-only edits follow an explicit policy.

## Phase 15 · v1.5.0 · Choose the next test under a budget

**Reviewer experience.** Ask which test to run with one available slot or 60 seconds. See why it ranks first, what it would prove and which risks remain uncovered.

**Build**

- Expand the executable catalog to include exact-balance and high-value retry cases. Show when no available test addresses the gap. Separate unavailable tests from poor ranking.
- Rank by relevant changed behavior, criticality, missing assertions, overlap with completed tests and measured runtime. Show a short reason for each choice. Keep required checks visible if the time limit is too short.
- Compare fixed timeout, existing priority order, a seeded random order and the new deterministic selector on the same candidates. Give every method the same catalog for ranking comparisons. Measure catalog expansion separately. Repeat with reordered input to expose accidental tie-breaking.

**Accept when** selections are reproducible, skipped tests have reasons, and the interface accounts for untested critical behavior. Save choices before scoring. Promote the new default only if it finds more defects within the same budget on unseen change families without reducing critical-case detection. Keep the original method available if results are mixed.

**Portfolio checkpoint B.** Present one multi-file PR, the recommended test, the test outcome and a comparison against the simplest baseline. Include an example where the selector missed.

## Phase 16 · v1.6.0 · Investigate failures across runs

**Reviewer experience.** Open a failed check and compare the base revision, candidate, retries and most recent comparable pass. See a likely cause, conflicting observations and the next diagnostic.

**Build**

- Group failures by stable test ID, normalized signature and environment. Retain all attempts, timestamps, versions and links to sanitized logs, traces and screenshots. Pair runs only when the relevant configurations match.
- Add controlled examples of a repeatable product regression, stale test expectation, unavailable dependency, intermittent failure and missing log. Show competing explanations when evidence conflicts.
- Offer a bounded rerun of an allowlisted local diagnostic. Record who requested it, what ran, the time spent and whether it changed the evidence. Preserve the original failure.

**Accept when** a single green retry cannot erase a failed check or establish flakiness. A missing log or incompatible environment results in explicit uncertainty. Report classification results by category, including unknowns, on fresh scenarios. A reviewer can reach the supporting artifact from each explanation.

## Phase 17 · v1.7.0 · Review a release from hold to decision

**Reviewer experience.** Return after a developer submits a fix. See which concerns are resolved, which are still open, and which new risks were introduced.

**Build**

- Add a review queue grouped by project and PR, with filters for unresolved critical risks, stale evidence, owner and follow-up date. Show the most consequential item and one clear next action first.
- Connect a hold to a requirement, requested proof, reviewer and later revision. Compare added, resolved, reopened and unchanged findings. Require fresh human approval for new revisions.
- Extend the existing audit history with an export containing the exact revision, evidence references, policy version, rationale, accepted risks and follow-up owner. Make it keyboard accessible and readable without color.

**Accept when** two reviewers editing concurrently cannot overwrite each other. Unauthorized or stale decisions are rejected. The full hold → repair → re-review flow works by keyboard at desktop and narrow widths. An export reproduces the decision from its original evidence. No action deploys code.

## Phase 18 · v1.8.0 · Connect Java automation

**Reviewer experience.** A second engineer can bring a familiar test framework to Release Intelligence using a project configuration and a sample command.

**Build**

- Add a small Java, JUnit 5 and REST Assured suite against the local sandbox. Ingest JUnit XML and a companion file with structured assertions and request identities. Map parameterized tests without collisions.
- Include a configuration validator, example mappings, a preview of unmapped results and actionable errors for duplicate IDs, malformed XML, unsupported schema versions and missing artifacts.
- Demonstrate a separate Parcel change using configuration only. Compare equivalent Python and Java checks against the same scenarios. Record build tools and dependencies for repeatable local execution.

**Accept when** a fresh setup imports passing, failing, skipped and parameterized Java tests without editing the analysis engine. Equivalent assertions receive equivalent assessments. XML with only a passing status cannot prove a balance. Parcel and Northstar remain isolated.

**Portfolio checkpoint C.** Demonstrate the same requirement through Playwright, Python and Java. Explain what each layer contributes and why three observations may cover only one behavior.

## Phase 19 · v1.9.0 · Measure the local AI's contribution

**Reviewer experience.** Inspect the rule recommendation, optional model suggestion, source links, validation result, elapsed time and fallback reason together.

**Build**

- Keep Ollama local and optional. Compare the strongest deterministic selector from v1.5 with Qwen alone and Qwen with rules fallback. Freeze model digest, prompt, catalog, time limit and scoring criteria before each evaluation.
- Reserve unseen change families for a final test. Keep related variants together. Include multiple plausible lines, conflicting evidence, missing context, instructions embedded in logs, no suitable test, model timeout and unavailable model.
- Validate that each cited line exists, belongs to the tested revision and supports the stated behavior. Separate invalid output, justified abstention, model failure and valid recommendation. Record both coverage and correctness.

**Accept when** unsupported recommendations in the challenge set are rejected, the app works with Ollama stopped and the model cannot alter a verdict or decision. Report paired wins, losses, ties, runtime and rejected outputs. Promote AI ranking only if it beats the strongest rules on fresh families within the same budget while preserving critical-case detection. Otherwise retain rules as the default and report the result.

## Phase 20 · v2.0.0 · Deliver an independently testable case study

**Reviewer experience.** A visitor reproduces the investigation without coaching, inspects the evidence behind each claim and understands the limits of the study.

**Build**

- Package one guided path through the green build, missed behavior, diagnostic, incomplete fix, repaired revision and human review. Offer a second unguided case with unfamiliar data. Include a concise captioned walkthrough, transcript, architecture diagram and an offline evidence export.
- Test clean setup, startup with the model offline, interrupted jobs, duplicate delivery, backup and restore, and upgrade from the baseline. Add analysis timings across ingestion, mapping, inference and rendering. Verify optional Docker and Redis separately where available.
- Prepare a reviewer study. Ask two independent reviewers to label fresh cases before seeing the tool's answer. Use balanced sets with and without the dashboard, alternate order and avoid showing the same person the same case twice. Record decisions, missed risks, time, disagreements and reasons.
- Check keyboard navigation, focus, zoom, contrast, reduced motion, empty states, error recovery and evidence downloads. Inspect narrow and wide layouts. Distinguish browser emulation from physical device testing.

**Accept locally when** a clean environment replays the entire case, a restored copy preserves evidence and decisions, and the exported report contains no private records. A reviewer should be able to reach the decisive assertion within five minutes. Measure that target in the study.

**Independent validation milestone.** Publish study results only after reviewers actually participate and sharing is authorized. Until then, label the package a local release candidate and list the study as pending. Two reviewers constitute a usability pilot. Keep claims limited to observed cases.

## First sprint

| Order | Work item | Proof to retain |
| --- | --- | --- |
| 1 | Preserve the nine-check demo and reference metrics | Clean replay log and baseline manifest |
| 2 | Add the six payment amounts and retry sequences | Failing tests linked to the two distinct failure modes |
| 3 | Run the previous implementation against the same cases | Evidence that the stable key repairs only the double debit |
| 4 | Add the corrected implementation as a separate fixture | One debit and a settled state after every valid retry |
| 5 | Test repeated and concurrent calls plus separate payment identities | API results and a browser assertion on the final balance |
| 6 | Present the comparison and rerun the full verification suite | Original green snapshot, diagnostic, repaired run and review history |
| 7 | Remove a balance assertion in a controlled test copy | Proof that a passing test can lose direct support in v1.2 |

Keep the old and new suites distinguishable. Run verification against a disposable database because the complete verification script creates new demo runs. Use the [operations guide](OPERATIONS.md) for backup and recovery.

## Scorecard

Freeze the scoring plan before collecting new results. Use the known 28 fixtures and 30 executable candidates for regression checks. Keep separate unseen families for v1.5, v1.9 and the final reviewer exercise. Report raw counts, exclusions, missing observations and family counts alongside percentages.

| Question | Measurement |
| --- | --- |
| Which defects did we miss? | Defective candidates marked Ready divided by all defective candidates. Break down by severity and compare against CI alone. |
| Did we request unnecessary review? | Reviews requested on independently labeled sufficient, safe cases divided by all such cases. Report safe changes with real coverage gaps separately. |
| Did we recognize incomplete evidence? | Correct Insufficient evidence results divided by all cases with unusable evidence. Also report valid runs incorrectly blocked. |
| Was the right test available? | Eligible defective cases with a revealing test in the catalog divided by all eligible defective cases. |
| Did we pick the right test? | First-test discoveries over all eligible opportunities, over defective opportunities and over detectable defective opportunities. Count abstentions and timeouts. |
| Can a person verify the AI's claims? | Supported claims divided by all displayed substantive claims. Report rejected suggestions and cases with no advice separately. |
| Did the tool save time? | Median reviewer time and correct decisions with and without the tool. Report sample size, disagreements and missed critical risks together. |
| How much does it cost to run? | Median and 95th percentile analysis time, test runtime, model calls, hardware and service fees per PR. Track local compute separately from paid API fees. |

## Scope and release discipline

- **Every release** includes a repeatable example, regression tests, a documented limitation, updated screenshots for changed screens and a recovery path for changed data. Keep matching legacy reports readable.
- **Spend** stays at $0 in new services using the existing local stack. No paid model API, public hosting, AWS infrastructure or paid CI capacity is required. Local hardware and electricity still have costs.
- **GitHub** can follow baseline review as a separate publishing step. Inspect the file manifest and workflow behavior first. Record actual hosted results separately from local simulations.
- **Defer** external assistant access through read-only MCP until a reviewer has a specific query the dashboard cannot serve well. Defer cloud deployment until a real pilot requires remote access and its cost is approved.
- **Stop adding scope** after v2.0 until the pilot identifies the biggest remaining source of missed risk or wasted review time. Use that observation to choose v2.1.
