# Can a report hide a failing test?

A reader that only checks direct children can accept six passing cases while missing an error attached to their suite. Release Intelligence now checks the complete JUnit tree before it counts cases, strips metadata or exports results.

[Shared grammar](../assurance/intake/junit.py) · [Reader matrix](../tests/test_integrity14.py) · [Archive tests](../tests/test_artifacts.py) · [Demo upload checks](../tests/test_ci_evidence.py)

## Try a different repository

A visitor searches for **Café**. The catalog stores the last letter as one character, U+00E9. The query uses an ordinary e followed by a combining acute accent, U+0065 U+0301. The two spellings look alike. A case-insensitive string comparison alone misses this title. Stripping accents would also match **Cafe**, which the catalog must keep separate.

The [test file](../examples/catalog14/checks.txt) has three fixed expectations written separately from all three implementations. It imports only the catalog function. The [requirement map](../examples/catalog14/map.json) names each check before the run. This is an authored, synthetic repository. It demonstrates ordinary project intake without independent third-party validation.

| Revision | Case difference | Missing accent | Combining acute | Review |
| --- | --- | --- | --- | --- |
| [Original](../examples/catalog14/before.txt) | Pass | Pass | Pass | Baseline |
| [Changed](../examples/catalog14/candidate.txt) | Pass | Pass | Fail | BLOCK, exit 1 |
| [Repaired](../examples/catalog14/repair.txt) | Pass | Pass | Pass | MAPPED CHECKS PASSED, exit 3 |

In the [local investigation wizard](PROJECT10.md), choose **Open project JSON** and load the [saved snapshot](../examples/catalog14/project.json). Select `before` and `candidate`, map `TITLE-28` to `catalog.py` and select all checks. Inspect the failed assertion. Then compare `candidate` and `repair` with the same mapping. Compare the two decisions with the [recorded CLI results](../examples/catalog14/reviews.json).

To reproduce the exercise after [native setup](../README.md), run the following from the project root. Omit `--output` to print the review without keeping files. Use a new output directory each time.

```sh
.venv/bin/python -m scripts.independent14 --output .local/exhibition-review
```

The [runner](../scripts/independent14.py) creates a temporary Git repository. It commits the initial code and tests, changes only the implementation twice and runs pytest in a fresh process after each commit. Pytest writes the original JUnit files before any Release Intelligence reader runs. The test command uses the installed Python environment and no external plugins. It never checks out a supplied repository or executes downloaded code.

The runner invokes `ri onboard` on all three revisions and `ri analyze --enforce` on both comparisons. It verifies the exact commits, changed file, failed test and exit codes. Exit 3 keeps execution provenance unverified even after the mapped tests pass. The optional export contains the snapshot with six directional comparisons, the policy and the two reviews. Original XML and temporary Git history disappear with the workspace. The [reproduction test](../tests/test_independent14.py) also compares the saved and regenerated files byte for byte.

## What every reader checks

The [regression matrix](../tests/test_integrity14.py) now sends the same [40 malformed inputs](INTEGRITY144.md) through 18 entry points, including the actual parser extracted from the standalone Java ZIP. Each must report the same validation reason before applying its project-specific rules. The matrix checks native adapters, imports, test verification, diagnostic summaries and replay. The combinations are additional assertions within the test suite.

- The permitted structure is a single suite or a flat set of suites. A suite-level error, another suite inside a suite, a second inventory in properties or a failure inside log XML invalidates the report. Ordinary log text and CDATA stay text.
- A case can have one explicit failure, error or skip. Alternative result attributes, multiple terminal states and free text claiming an outcome are ambiguous. An unmarked case counts as passing only after the tree passes validation.
- Each suite declares its case count. Supplied outcome totals and root counters must agree with actual cases. Durations must be finite and nonnegative. Partial failure diagnostics may omit counts, but cannot establish a pass.
- Project readers keep their own identity rules. Portable intake accepts 500 cases by default and the project wizard accepts 3,000 per report, each within 256,000 bytes. The [verification reader](../scripts/verification_contract.py) preserves long native names, separate Playwright projects and its 32 MiB report limit.
- The [Northstar importer](../artifacts.py) also rejects duplicate JSON fields, contradictory exit records, malformed request inventories and reversed collection times. A plausible test count alone cannot clear those problems.

```sh
.venv/bin/python -m pytest -q tests/test_integrity14.py tests/test_independent14.py
```

The [full verification](VERIFY.md) additionally collects fresh browser bundles for the corruption and upload checks.

## When the optional demo can export evidence

The default remains [anonymous verification](VERIFICATION11.md#hosted-workflow). For the [opt-in pull request](GITHUB_DEMO.md#verify-the-hosted-evidence), the [workflow](../.github/workflows/evidence.yml) retrieves history for the selected head. The [publisher](../scripts/ci_evidence.py) confirms that the checkout is the exact head and the recorded base is its ancestor. It compares committed Git objects for the single expected change from [previous provider](../demo/settlement.before) to [candidate](../bank/settlement.py). Both must be regular, nonexecutable files. Additional changes, a rename, an unexpected provider, a changed mode or unavailable Git history suppress the optional export. Anonymous results can still be published after their own checks pass.
