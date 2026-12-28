# Evidence intake and two-person review

Open **Evidence intake** in the command palette or visit `/intake` on the [local dashboard](../README.md). This workflow keeps its own review journal. It leaves the [Northstar collector](GITHUB_DEMO.md), its behavioral proofs and existing review decisions unchanged.

## Rehearse a decision

1. Select **Harbor checkout** and continue to mapping. Two changed files affect stock reservation and receipt printing. Expand both rules to compare expected test IDs with observed checks.
2. Choose **Check evidence**. Both critical checks passed. The pickup-window check was skipped. The inventory service still needs confirmation.
3. Continue and select **Save private review**. Bookmark the resulting address. The database keeps the map, paths, revision, normalized results, evidence fingerprints and subsequent decisions. Review IDs, notes and exported snapshots are private.
4. In **Record upstream status**, select **Available** for `inventory@2.4`. Use an engineering alias and cite the evidence in the reason. This is a manual attestation when no review ID is supplied.
5. Have QA accept the skipped advisory check for a named owner and a period of 1–72 hours. Enter a reason. Only this limited kind of gap can receive temporary acceptance.
6. Record one QA approval and one engineering approval using different aliases. A repeated alias, including one with different capitalization, is rejected. **Cleared** means both decisions apply at the displayed instant. No code is deployed or approved externally.
7. Record an upstream block or replace the report for the same revision. The approvals no longer apply. Use **Event position** to reconstruct the earlier clearance. **Choose an exact time** also accepts a past UTC instant between events, including after an acceptance expired. Historical views are read-only. Return to the latest view before acting.

An explicit hold clears both approvals. The role that issued the hold must sign off again. A new report resets the approvals, dependency observations and risk acceptances. A changed revision, policy or file list needs a new review. GitHub records require a fresh import for a new workflow attempt.

## Bring a report

Choose **Your JUnit XML**, select a local report, and load a trusted JSON map or fill in the form. Define the planned checks independently of the report. The editable map records a repository, a workflow path, exact upstream versions and named requirements. Use **Save map** to retain the configuration separately. A directory prefix ends with `/`. Other paths match exactly. Every mapped requirement touching a changed path is active.

The [Harbor packet](../evaluation/intake/harbor.json) shows the full input. Its `policy` object alone is the reusable map. Test IDs have the form `classname::name`. Rules use Critical, High or Advisory severity. Unknown files, missing tests, failures and errors block clearance. A non-passing check outside the active map also blocks. A local JUnit pass establishes the reported outcome only. The adapter cannot prove an assertion ran or verify a local file's origin.

The parser accepts one flat `testsuite` or a `testsuites` root with flat suites. Each suite needs its test count. Supplied totals must match individual outcomes. Use standard child elements for failure, error and skipped outcomes. The parser rejects duplicate IDs, ambiguous statuses, DTDs, entity declarations and unsupported dialects. The limit is 256,000 UTF-8 bytes, 500 cases, 50 requirements and 500 test links. The API rejects bodies over 800,000 bytes. Raw XML, output logs, properties and failure text stay out of the journal. Remove sensitive content before uploading, especially from names and paths.

## Independent application

The [second packet](../evaluation/intake/upstream.json) uses genuine pytest output from the installed [python-jsonschema distribution](https://github.com/python-jsonschema/jsonschema), pinned at 4.26.0. Its 41 outcomes come from the type-checker and equality test modules. The map groups them into five behaviors. The two changed paths and workflow name are illustrative inputs. This is a configuration-only onboarding exercise with an installed dependency. There was no upstream PR or hosted run.

The verifier executes only those two preselected modules from the installed distribution. It removes the machine-specific class prefix, host, timestamp and durations, then compares every test ID and outcome with the checked-in observation. No submitted project code is run.

```sh
.venv/bin/python -m assurance.intake verify
.venv/bin/python -m pytest -q tests/test_intake.py
```

With the local schema installed, the next command exercises real PostgreSQL using a temporary table and rollback. It checks stale decisions, a linked dependency, two distinct approvals, a later upstream hold, changed evidence, historical reconstruction and a modified journal entry.

```sh
.venv/bin/python -m assurance.intake exercise
```

## Bind an upstream review

For an automatic check, create a separate review with no dependencies for `example/inventory`, revision `2.4`. Complete both approvals and copy the review ID. In the Harbor review, supply that ID when confirming `inventory@2.4`. The server requires the same repository owner and access mode, the exact service name and revision, and a standalone upstream review. Links are one level deep.

On each read or decision, the server checks the linked review as of the requested time. A later upstream event or expired acceptance invalidates the clearance. Engineering must confirm the new upstream position and both reviewers must approve again. Once linked, the dependency cannot be detached by a subsequent manual attestation. A browser tab shows the last observed instant. Use **Refresh** after a change in another tab. Risk expiry schedules a fresh read while the view is open.

## Identity and persistence

The default loopback mode simulates the two roles using self-declared aliases. To enforce account identity, use the [local access mechanism](OPERATIONS.md) with separate reviewer accounts in the `intake` project. Grant one account `intake-qa` and the other `intake-engineering`. An `intake` reader can inspect saved reviews. These scopes apply to the shared intake workspace. All reviews there share the same project boundary.

```sh
.venv/bin/python operations.py user quality reviewer intake intake-qa
.venv/bin/python operations.py user engineering reviewer intake intake-engineering
```

Each command prints a private key for the new local account. Keep the keys and access file out of shared output. Start the service with the access file enabled as described in the operations guide. Use separate browser profiles for independent accounts. Switching access mode requires a fresh review for new actions.

PostgreSQL serializes review changes and rejects stale event positions. Each record includes a server time and a digest of its predecessor, contents, position and ticket. The application exposes append and read operations, with a maximum of 250 events per review. The digest chain can detect inconsistent edits. A database administrator can rewrite records and recompute digests. No independent signing authority is involved. Journal entries are retained with the local database and backups. The main artifact retirement command leaves this journal intact.

## Mapped GitHub import

The [mapped importer](../assurance/intake/github.py) reads an existing workflow through the GitHub CLI. Its tests simulate the GET responses and use a real ZIP. Hosted interoperability remains unverified. The default local path needs no GitHub account. No importer command triggers a workflow, checks out code, posts a comment or changes a repository.

A separately reviewed map defines the repository and workflow. Use an open, non-draft, same-repository pull request with 1–100 changed files and a completed pull-request run. Only added, modified, removed and renamed files are supported. Both paths of a rename are checked. The importer compares head, base and attempt before and after reading. A failed workflow can be inspected and blocks clearance.

The run must already provide one unexpired artifact named `ri-junit-ATTEMPT` with exactly `junit.xml` and `run.json` at its root. The importer verifies the archive digest from the listing and validates the following manifest values.

| Field | Required value |
| --- | --- |
| `repo`, `pr` | Lowercase owner/repository and integer PR number |
| `run`, `attempt` | Integer workflow run ID and attempt |
| `base`, `tested` | Full base and tested head commit IDs |
| `mapping_sha256` | Canonical map digest printed by the first command below |
| `report_sha256` | SHA-256 of the exact XML bytes |

```sh
.venv/bin/python -m assurance.intake digest requirements-map.json
.venv/bin/python -m assurance.intake github requirements-map.json PR_NUMBER RUN_ID
```

The second command reads GitHub and prints a private assessment. In loopback mode, add `--record` to save a local review and print its dashboard path. The workflow's own assertion about the tested checkout remains a trust boundary. An imported assessment captures one observed run and does not poll GitHub for later commits.
