# Final review for Release Intelligence v15.0.0

Open the [offline copy](PORTABLE124.md) to review the proposed demo. The published URL can still serve an earlier build. The [download guide](RELEASE15.md) uses the same release name as the source, case study, film and verification record.

## Integration and accuracy

| # | Check | What a passing result means |
| --- | --- | --- |
| 1 | [Saved challenge](../scripts/pages_smoke.cjs) | After a correction and a reload, the exported report preserves five original and current decisions, their evidence links and the note. The simulator report survives its own reload. |
| 2 | [Reusable Action](../scripts/verification15_checks.py) | Four temporary projects run the actual shell step with five pinned local dependencies. Check passing, blocked, advisory review and invalid reports plus cleanup. |
| 3 | [Compose restart](../scripts/compose_review.py) | Start the application and PostgreSQL in an isolated project, check the dashboard and API, recreate the services and retrieve the original assessment. |
| 4 | [Payment outcomes](../app/proof/PaymentStory.tsx) | A retry can attempt a debit without posting it. The corrected input produces three debits and a rejected fourth request. |
| 5 | [Release instructions](RELEASE15.md) | Compare four attempts in total. The first request is followed by three retries. |
| 6 | [Numerical claims](../scripts/claims.test.cjs) | Recount the rounding differences, check the model results, compare the published amounts and reject intentionally altered examples. |

## Presentation

| # | Check | What to look for |
| --- | --- | --- |
| 7 | [Measured impact](../README.md) | The opening reports 500 affected prices out of 10,001 whole-cent prices checked. The same sweep finds zero mismatches after the repair. |
| 8 | [Direct links](LAUNCH.md) | Each featured address opens the correct exercise from a fresh page. The deployment test also follows all four links from the home screen. |
| 9 | [Safe payment](FOCUS15.md) | Step through all four requests. On the last request compare $900.00, $0.01 and the protected $666.67 balance, with debit counts and response codes. |
| 10 | [Portfolio entry](PORTFOLIO15.md) | Reach the engineering portfolio on the first screen of the demo, next to the short tour. The five-minute challenge remains the first action. |
| 11 | [AI comparison](AI153.md) | Compare the six recorded batches and the rejected format. Keep the separate 120-receipt billing study and its limits visible. |
| 12 | [Release identity](../CHANGELOG.md) | The public name is v15.0.0. The development labels live in the changelog. Historical records retain the identifiers they originally measured. |

## Reproduce the review

After [setup](VERIFY.md), run the following from the project root.

```sh
sh scripts/verify_launch.sh
.venv/bin/python -m scripts.compose_review
```

The first command uses installed tools, temporary Git repositories and intercepted Pages responses. It includes the offline Compose checks. The second runs the real stack with a local Docker engine and Compose. An uncached image build may download public dependencies. See [container operations](OPERATIONS.md#container-option) for isolation details.

The [archive rehearsal](LAUNCH15.md#verify-before-publication) runs both the full and quick suites on the extracted source. The launch checks run before the full suite. The real Docker exercise runs separately and on pull requests affecting container startup. The [hosted browser check](WORKFLOWS15.md#check-the-deployed-site) runs only after an approved Pages deployment.
