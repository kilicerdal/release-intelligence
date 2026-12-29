# Would a checkout change undercharge tax?

A store charges 10% tax and rounds half cents up. Python’s `round` still charges 10¢ on $1.04. On $1.05 it charges 10¢ instead of 11¢. Test the defect, repair it and then change the suite without letting a pull request approve its own evidence.

**Breaking change for v16.0.0.** The v16 Action requires two calls and an expected inventory. Existing callers pinned to the [published v15.0.0 Action](../../docs/WORKFLOWS15.md#published-v1500-action) keep the original interface. [Migration steps](#adapt-the-workflow) are below.

## Run the example offline

After [native setup](../../README.md#native-setup), run this from the Release Intelligence root. The example uses Git, Bash and Python 3.13 on macOS or Linux. It needs no database, GitHub account, model or network after setup.

```sh
.venv/bin/python examples/consumer/run.py
```

Expected output

```text
defect · runner failure · 2 checks · BLOCK
repair · runner success · 2 checks · MAPPED CHECKS PASSED
plan-add · runner success · 2 checks · MAPPED CHECKS PASSED
apply-add · runner success · 3 checks · MAPPED CHECKS PASSED
plan-rename · runner success · 3 checks · MAPPED CHECKS PASSED
apply-rename · runner success · 3 checks · MAPPED CHECKS PASSED
plan-retire · runner success · 3 checks · MAPPED CHECKS PASSED
apply-retire · runner success · 2 checks · MAPPED CHECKS PASSED
```

The [driver](run.py) creates one temporary Git repository and tests eight actual two-parent merges. The defective revision stays out of the base. Each accepted merge becomes the next base. The example runs [the test command](checks.py) and both Bash phases of the [Action](../../action.yml). It checks the commit identities, outcomes, case counts and matching plan digests. It supplies synthetic GitHub event fields and builds temporary wheels from five installed packages. The temporary repository and reports are removed afterward. This exercises the consumer locally. It cannot attest to a hosted run or a human review.

## Adapt the workflow

| Step | v15.0.0 | v16.0.0 |
| --- | --- | --- |
| Base files | Policy | Policy and complete suite |
| Before testing | Caller chooses a report path | Call `phase: prepare` with `policy` and `suite` |
| Test command | Writes a workspace file | Write to `steps.prepare.outputs.junit` and preserve the original exit status |
| After testing | One Action call on success | Call `phase: review` with both base paths, the exact JUnit output path and `runner-outcome: ${{ steps.tests.outcome }}` even if tests failed |

1. **Set up a disposable consumer.** Copy [basket.py](basket.py), [checks.py](checks.py), [policy.json](policy.json) and [suite.json](suite.json) into its root. Set `repo` to the exact owner and repository name. For a real suite, list every runner ID as `classname::name`, including checks outside the current change. Map the test source, both JSON files and the workflow as well as the code they cover. Keep both JSON files regular and non-executable.
2. **Establish a reviewed base.** Put the policy and inventory on the base branch before switching the workflow. An existing v15 caller must account for metadata paths under its current rules first. If the old map cannot cover the migration, rehearse on a separate sample branch and arrange an explicitly reviewed policy migration. Keep the prior check in force until that review. The new Action rejects arbitrary edits to its own policy.
3. **Pin the Action.** Set the repository variable `RELEASE_INTELLIGENCE_COMMIT` to the full 40-character SHA of a reviewed v16 commit containing both phases. A v15.0.0 pin cannot run the new calls. Copy [workflow.yml](workflow.yml) to `.github/workflows/tests.yml`. Keep the merge checkout, depth of two, read-only permissions and a disposable runner without secrets. Protect the workflow, inventory and map through base-branch review.
4. **Check both outcomes.** In the sample project, follow the three revisions below. Keep the failed attempt visible. A skipped or cancelled job without a review receipt cannot count as passing. Require the check only after validating the workflow in your own repository.

For a rollback, keep the current checks and restore the [pinned v15 workflow](../../docs/WORKFLOWS15.md#published-v1500-action) in a separately reviewed change. Cancel an unused plan first. The earlier interface lacks the suite and outcome checks.

### Reproduce the failure and repair on a pull request

The [local driver](run.py) starts with the exact same [basket.py](basket.py) as a fresh copy. Leave the reviewed base unchanged while you test both revisions on one proposal branch.

| Revision | Return statement in `tax` | Expected result |
| --- | --- | --- |
| Base | `return cents // 10 + int(cents % 10 >= 5)` | Both examples charge the correct tax. |
| First proposal commit | `return round(cents / 10)` | The $1.05 test reports 10¢ instead of 11¢. Expect a failed runner and BLOCK. |
| Next commit on the same branch | `return (cents + 5) // 10` | Both tests pass. Expect MAPPED CHECKS PASSED. |

Open the PR after the first edit and wait for its result before making the second edit. Keep the failed revision out of the base. The repair and baseline compute identical tax for nonnegative whole cents using different expressions. Restoring the base file verbatim would leave an empty diff. The Action requires at least one changed path.

### Check the base inventory and recover from a mismatch

Before enabling the Action, confirm every test ID referenced anywhere in the policy appears in the base inventory. This includes rules unrelated to the current change. An inventory may also include additional tests the runner executes. The following optional check uses Python’s standard library from the sample project root and prints discrepancies only to your terminal.

```sh
python3 - <<'PYTHON'
import json
from pathlib import Path

policy = json.loads(Path("policy.json").read_text())
suite = json.loads(Path("suite.json").read_text())
tests = suite["tests"] if isinstance(suite, dict) else suite
required = {test for rule in policy["requirements"] for test in rule["tests"]}
missing = required.difference(tests)
if missing:
    raise SystemExit("Missing from inventory — " + ", ".join(sorted(missing)))
print("Every mapped ID is in the inventory.")
PYTHON
```

If review stops with **Base inventory omits a mapped test**, the Action produces no passing receipt. Compare the trusted base policy, suite and runner output. A proposal cannot clear that error by changing its own inventory or adding a plan. Use the repository’s separately reviewed configuration recovery process to restore a known consistent base or correct the trusted files together. Keep all required tests covered. Run the inventory check and full consumer test command again, update the proposal to the corrected base and rerun the workflow against a fresh merge.

## Change the suite safely

Use two pull requests for each edit. The [approval logic](../../scripts/action_suite.py) reads committed Git objects from the exact base and tested merge. The first PR still has to pass the old suite. Only a plan already present in the base can authorize an inventory change.

### 1. Propose a third check

Change **only** `suite.json` from the array into the object below. Keep the previous array in its original order. Have the base maintainer review the test ID, purpose, source and mapping before accepting this change.

```json
{
  "tests": ["basket.Price::ordinary", "basket.Price::tie"],
  "plan": {
    "operation": "add",
    "test": "basket.Price::zero",
    "source": "checks.py",
    "requirement": "TAX-1",
    "reason": "Check zero tax on an empty order."
  }
}
```

The old two checks must still run. A third ID at this stage blocks the review. A passing plan check means the plan is valid for review. It cannot approve its own application.

### 2. Apply the reviewed addition

Start from the base containing the accepted plan. Change exactly these three files.

- In `checks.py`, append `("zero", 0, 0)` to `cases`.
- Replace the entire `suite.json` object with `["basket.Price::ordinary", "basket.Price::tie", "basket.Price::zero"]`.
- Append `"basket.Price::zero"` to the `TAX-1` test list in `policy.json`. Keep every other field unchanged.

The Action independently derives the expected map and test IDs from the base plan. It checks the new files against that result and requires all three IDs in JUnit. The plan disappears when this PR merges. Require a current merge result after the base moves so a parallel PR cannot rely on stale approval.

### Rename, retire or cancel

Repeat the same two-PR process using the current array, a nonempty `reason` and one mapped `source` for each plan. The [worked example](run.py) exercises these steps in sequence.

| Operation | Plan fields beyond source and reason | Application |
| --- | --- | --- |
| `add` | `test` names a new ID and `requirement` names one existing rule | Append the ID to the suite and that rule. |
| `rename` | `test` names the existing ID and `replacement` names an unused ID | Replace the ID in place in the suite and every affected rule. The example changes `basket.Price::tie` to `basket.Price::half_cent`. |
| `retire` | `test` names an existing ID | Remove that ID from the suite and every affected rule. Every rule must retain at least one test. The example retires the temporary zero probe. |

An application must change the named test source and replace the plan with the exact derived array. Change the policy only when the mapping changes. Unrelated code, policy changes and a second operation must stay out of that PR. To cancel an unused plan, change only the suite file back to the previous array. A later edit requires a fresh plan.

## Interpret the evidence

Preparation allocates an unused absolute JUnit path in the runner’s temporary directory. The path belongs to the checkout, merge, workflow, job, run and attempt. Review consumes it once. Reports must contain 1–500 unique test IDs in at most 256,000 bytes of UTF-8 JUnit XML.

| Observation | Decision |
| --- | --- |
| Runner failed, was skipped or was cancelled, even with a complete green report | BLOCK if review runs |
| Missing, empty, malformed, linked or backdated report | BLOCK |
| Omitted, substituted or unexpected ID, even when all reported tests passed | BLOCK |
| A required test failed or a changed path is unmapped | BLOCK |
| An advisory case was skipped or an upstream dependency remains unresolved | REVIEW unless a blocker already applies |
| Runner succeeded, the inventory matches and every required check passed | MAPPED CHECKS PASSED |

Invalid metadata, an unapproved transition, a reused path or a different checkout or attempt fails the step before issuing a decision. Treat missing outputs as a failed review. A normal review returns `transition=stable`. Plan, application and cancellation reviews include the operation and `plan_sha256`. The effective policy and sorted suite have separate digests.

These checks catch accidental reuse and incomplete reports. Base review controls who may authorize a plan. The Action cannot verify who approved a merge, authenticate a fabricated test report or authorize deployment.
