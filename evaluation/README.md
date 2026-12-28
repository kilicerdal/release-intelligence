# Evidence catalog

## v15.0 · Current review candidate

[Verification](v15.0/verification.json) · [Anonymous executions](v15.0/executions.json) · [Expanded rebate test](v15.0/rebate/RebateTest.java) · [Acceptance checks](../docs/V150.md)

## v14.4

[Verification](v14.4/verification.json) · [Anonymous executions](v14.4/executions.json) · [Acceptance checks](../docs/V144.md)

[Blind study protocol](../docs/AI144.md) · [Manifest](v14.3/manifest.json) · [Questions](v14.3/prompts.json) · [Scoring key](v14.3/answers.json) · [First replies](v14.3/first-replies.json) · [Run details](v14.3/run.json) · [Scores](v14.3/report.json)

## v14.0

[Suite totals](v14/verification.json) · [Anonymous executions](v14/executions.json) · [40 acceptance checks](../docs/V14.md)

| Question | Evidence |
| --- | --- |
| Can passing tests hide a price increase? | [Fourteen Java builds](v14/java/parcel.json) · [Requirements](v14/java/requirements.json) |
| Who wins a blocked refund? | [Recorded PostgreSQL schedules](v14/race.json) · [Reproduction](../docs/RACE14.md) |
| How stable are the model’s decisions? | [72 raw replies](v14/local-replies.json) · [Paired comparison](v14/calibration.json) · [Method](../docs/AI14.md) |
| Does the CLI catch an unrelated regression? | [Catalog snapshot](../examples/catalog14/project.json) · [Two decisions](../examples/catalog14/reviews.json) |

## v13.4

[Suite totals](v13.4/verification.json) · [Anonymous executions](v13.4/executions.json) · [Dependency review](v13.4/dependencies.json) · [Acceptance checks](../docs/V134.md)

## v13.3 · Test strength

[Observed Java results](v13.3/strength.json) · [Calendar probe](v13.3/LoanSweep.java) · [Rebate probe](v13.3/RebateSweep.java) · [Reproduction and limits](../docs/REGRESSION129.md)

## v13.0 · Earlier candidate

[Suite totals](v13.0/verification.json) · [Anonymous test records](v13.0/executions.json) · [Standalone recount](../docs/VERIFICATION11.md) · [Acceptance checks](../docs/V13.md)

## v12.11 · Java regressions

[LOAN-14 results and date controls](v12.11/regression.json) · [REBATE-7 results](v12.11/rebate.json) · [Rebate rule](v12.11/rebate/contract.json) · [Reproduction](../docs/REGRESSION129.md)

## v12.9 · Earlier review candidate

[Counts and inventory fingerprints](v12.9/verification.json) · [Four Java runs](v12.9/regression.json) · [Boundary contract](v12.9/contract.json) · [Original tests](v12.9/LoanTest.java) · [Earlier release](../docs/V129.md)

## v12.6 · Compare saved evidence

[Omitted assertion](v12.6/omitted.json) · [Failed assertion](v12.4/review.json) · [PostgreSQL report](v12.6/postgres.json) · [Verification and limits](../docs/EVIDENCE129.md)

## v12.4 · Earlier review candidate

[Test counts and inventory fingerprints](v12.4/verification.json) · [Example decision receipt](v12.4/review.json) · [Independent verification](../docs/RECEIPTS124.md) · [Acceptance checks](../docs/V124.md)

## v12.2 · Blind calculations

[Design and limits](../docs/AI124.md) · [Original pilot](v12.2/blind-first/report.json) · [Follow-up with explicit example](v12.2/template/report.json)

The pilot preserved all invalid replies. The follow-up used different inputs. Read each result separately. A distinguishing input can still have a wrong expected amount.

## v12.0 · Earlier review

[Experiment and limitations](../docs/AI12.md) · [Registered design](v12/challenge/registration.json) · [48 local replies](v12/challenge/replies.json) · [Recalculated outcomes](v12/challenge/report.json) · [Seal](v12/challenge/seal.json)

## v11.0 · Earlier panel

[Full 400-case inventory](v11/benchmark-cases.json) · [Frozen study design](v11/adjudication/registration.json) · [108 first replies](v11/adjudication/replies.json) · [Per-receipt decisions](v11/adjudication/report.json) · [Collection seal](v11/adjudication/seal.json)

See [methods and limits](../docs/AI11.md) for the earlier and fresh receipt sets. [Regenerate the public review summary](../docs/VERIFICATION11.md) from a checked archive and retained reports.

## v10.0 · Earlier candidate

[Five-domain benchmark](v10/benchmark.json) · [Git history](v10/history/report.json) · [Systems](v10/systems/report.json) · [Native runners and timing](v10/suites/report.json) · [288 model replies](v10/counsel/report.json) · [Library snapshot](v10/library.json)

Read the [methods and limits](../docs/V10.md) before interpreting counts. Model and timing comparisons reuse cases. The receipt for the current source ZIP stays outside this directory.

## v8.4 · Earlier candidate

[Policy and regression results](v8.4/rollout-metrics.json) · [Paired gate comparison](v8.4/gate-comparison.json) · [Blind study](v8.4/blind/report.json) · [Study protocol](v8.4/blind/registration.json) · [Historical media](v8.4/media.json) · [Recreate the receipt](../docs/V84.md)

## v8.0 · Earlier candidate

[Verification](v8.0/verification.json) · [Rollout](v8.0/rollout.json) · [Probes](v8.0/probes.json) · [Preserved inputs](history/v8.0/README.md)

## v7.0 · Earlier candidate

[Local verification](v7.0/verification.json) · [Seven verdicts](v7.0/verdicts.json) · [Payment drills](ledger/report.json) · [Model registration](research/registration.json) · [Model and suite results](research/report.json) · [Independent package](intake/upstream.json) · [Preserved inputs](history/v5.1/README.md)

Human decisions stay outside version control. The [study protocol](../docs/REVIEWER_STUDY.md) distinguishes simulated sessions from participant observations.

## v5.1 · Earlier candidate

| Question | Start with | Inspect the inputs |
| --- | --- | --- |
| Did the release pass locally? | [Verification record](v5.1/verification.json) | [Commands and limits](../docs/V51_VERIFICATION.md) |
| Did the contract repair hold on new messages? | [Dispatch results](contract-study/report.json) | [Scoring plan](contract-study/protocol.json) · [Cases](contract-study/cases.json) · [Sealed inputs](contract-study/seal.json) · [Predictions](contract-study/predictions.json) |
| Can incorrect advice change a model's answer? | [Paired AI results](adversarial/report.json) | [Registration](adversarial/registration.json) · [First responses](adversarial/local-1.json) · [Interrupted run](adversarial/interruption.json) · [Follow-up plan](adversarial/followup.json) · [Follow-up responses](adversarial/local-2.json) |
| What dependencies were checked? | [Pinned input fingerprints and scan scope](v5.1/dependencies.json) | [Publication review](../docs/PUBLICATION.md) |

Each study has its own unit of analysis. A prompt, a comparison, a mutation and a test execution measure different things. The local suite replays archived answers without contacting an AI service. Replays use disclosed inputs.

## Data still used by the application

- [Northstar signals](signals/report.json) and [mutation experiments](benchmarks/report.json) come from synthetic implementations.
- The [public pull request](public/pr41.json) is a historical record from a separate repository. Its evidence is insufficient for a release decision.
- Compare the [original 186 examples](independent/report.json) with the [corrected result](independent/current/report.json). The same examples informed the repair.
- [Rainline](trials/report.json) and the [payment arena](../docs/ARENA.md) score test selection. The new paired study evaluates judgment on supplied evidence.

## Historical records

[Original baseline](baseline.json) · [Preserved v4.0 sources](history/README.md) · [v4.1](v4.1/verification.json) · [v4.2](v4.2/verification.json) · [v5.0 RC1](v5.0/verification.json) · [v5.0 RC2](v5.0/verification-rc2.json)

Use the [archive guide](../docs/ARCHIVE.md) to find the original questions and limitations. Older snapshots remain in place so each report can refer to its inputs.
