# How two green builds hid a regression

**Java 17 target · JUnit Jupiter · Git and Maven · Synthetic cases**

[Open the due-date case](http://127.0.0.1:3000/regression#candidate) · [Open the rebate case](http://127.0.0.1:3000/regression#rebate-candidate) · [Loan results](../evaluation/v12.11/regression.json) · [Rebate results](../evaluation/v12.11/rebate.json) · [Mutation and sweep results](../evaluation/v13.3/strength.json)

Both changes pass their original two tests. Each misses an exact boundary. A reviewer can see what changed by running one additional assertion on the original, changed and repaired implementations. The new test passes on the original, fails on the change and passes again on the repair.

## Inspect the change

[Start the dashboard](../README.md#try-it-locally) and open **Java regression**. **Green build** shows the missing test. **See the generated test** opens the positive control against the original revision. **Test the changed revision** shows the failure with the same test bytes. **Inspect the repair** shows what restored the expected result. Switch between **Due date** and **Rebate rounding** to compare the same stage of both investigations.

| Build | Loan revision | Rebate revision | JUnit for each case | Maven exit | Release Intelligence |
| --- | --- | --- | --- | ---: | --- |
| Baseline | `0503b7f` | `193322c` | 2 passed | 0 | Reference only |
| Green build | `649d191` | `4fa02f0` | 2 passed | 0 | Block for missing evidence · exit 1 |
| Control | `0503b7f` | `193322c` | 3 passed | 0 | Verify the new test on the original code |
| Failing test | `649d191` | `4fa02f0` | 2 passed, 1 failed | 1 | Block for failed evidence · exit 1 |
| Repair | `0f083f2` | `61c4994` | 3 passed | 0 | Mapped checks passed · human review · exit 3 |

These are commits in two temporary repositories. **Inspect revisions and rerun locally** shows full Git IDs and a separate fingerprint for the test source. The last three builds of each case share one test fingerprint. The control reuses the baseline commit. The failing build reuses the green commit. The repair changes only the application implementation.

### LOAN-14 · On time or overdue?

A library member can return a book through its due date. The [original two tests](../evaluation/v12.9/LoanTest.java) pass on February 28 and March 1. The [change on line 7](../examples/library/versions/defective.java.txt) incorrectly includes February 29 among the overdue dates.

```diff
-        return today.compareTo(dueDate) > 0;
+        return !today.isBefore(dueDate);
```

The [policy](../examples/library/policy.json) requires `library.LoanTest::dueDayIsInclusive`. The [contract](../evaluation/v12.9/contract.json) identifies the last acceptable day. The generated check compares the overdue flag with `false`. On the changed implementation the flag is `true`. The [repair](../examples/library/src/main/java/library/Loan.java) uses `today.isAfter(dueDate)`.

The [calendar probe](../evaluation/v12.11/CalendarProbe.java) separately runs against Maven's compiled classes. It tries the day before, on and after four dates in 2028 across three revisions. These **36 observations** are separate from the JUnit counts.

| Due date | Why this date | Original | Changed | Repaired |
| --- | --- | --- | --- | --- |
| June 14 | Ordinary day | On time | Late | On time |
| April 30 | Month end | On time | Late | On time |
| December 31 | Year end | On time | Late | On time |
| February 29 | Leap day | On time | Late | On time |

All three implementations accept the day before each deadline and mark the following day overdue. The defect is about equality, so an ordinary due date catches it too.

### REBATE-7 · A lost cent

The [policy](../evaluation/v12.11/rebate/policy.json) awards 10% on nonnegative purchases and rounds half a cent up. The [existing tests](../evaluation/v12.11/rebate/RebateTest.java) cover 104 and 106 cents. The [changed implementation](../evaluation/v12.11/rebate/candidate/Rebate.java) rounds to the nearest even cent at a tie.

| Purchase | Exact rebate | Half-even | Required half-up |
| ---: | ---: | ---: | ---: |
| 104¢ | 10.4¢ | 10¢ | 10¢ |
| 105¢ | 10.5¢ | **10¢** | **11¢** |
| 106¢ | 10.6¢ | 11¢ | 11¢ |

The [contract](../evaluation/v12.11/rebate/contract.json) supplies 105 cents and the rate. The generator uses integer division of 1,050 by 100. The quotient is 10 and the remainder is 50, so the expected result rounds up to 11. The [repair](../evaluation/v12.11/rebate/repair/Rebate.java) changes `HALF_EVEN` to `HALF_UP`.

## Can a passing test miss the bug?

Removing a single line makes both defective programs appear to pass. The [mutation experiment](../scripts/regression_strength.py) removes the assertion from each generated test. It keeps the JUnit name, setup, method call and observation print. Each weakened suite runs in a fresh Maven directory with the original POM and production source for that revision.

| Deliberate defect | Value observed by both tests | Without assertion | With assertion |
| --- | --- | --- | --- |
| Include the due date among late returns | `true` instead of `false` | 3 passed · survived | 2 passed, 1 failed · detected |
| Round a 10.5¢ rebate to the even cent | 10¢ instead of 11¢ | 3 passed · survived | 2 passed, 1 failed · detected |

In both cases the original and repair pass all three tests with or without the assertion. The experiment counts a detection only when the controls pass and the expected assertion fails on the changed code. A different test failing, a skipped case, an unexpected value or a compilation error invalidates the comparison. The runner checks the observed value independently of JUnit, so a reviewer can see the incorrect result even when JUnit reports three passes.

These are two hand-selected mutants. They demonstrate the difference between executing a method and checking its result. They do not measure mutation coverage across an entire codebase.

### Which inputs actually fail?

The full run also probes the classes compiled for the three expanded builds. Each row counts **mismatches** against a separate Python expectation over the stated inputs. The probes run outside JUnit.

| Probe | Inputs per revision | Original | Changed | Repair |
| --- | ---: | ---: | ---: | ---: |
| [Return deadlines](../evaluation/v13.3/LoanSweep.java) | 1,098 | 0 | 366 | 0 |
| [Rebate amounts](../evaluation/v13.3/RebateSweep.java) | 10,001 | 0 | 500 | 0 |

- **Loan.** All 366 due dates in 2028 are checked one day before, on and one day after the due date. Python compares the calendar dates directly. Every error occurs on the due date. The earlier four-date probe overlaps this sweep.
- **Rebate.** Every whole-cent purchase from 0 through 10,000¢ is checked against a Python decimal calculation with half-up rounding. The candidate underpays by one cent at 5¢, 25¢, 45¢ and every subsequent 20¢ interval through 9,985¢.

The runner checks each input and the exact positions of the errors. The [record](../evaluation/v13.3/strength.json) includes hashes of the complete observation streams, the test sources and the probes. Each stream uses the order emitted by its Java probe with one newline per observation.

### Why test 115 cents too?

A purchase of 105¢ reveals an underpayment, but two different rounding modes give the same wrong answer. The experiment compiles one additional Java variant in a separate folder by replacing `HALF_EVEN` with `HALF_DOWN`. Both round 10.5¢ down. At 11.5¢ the even neighbor is above the tie.

| Purchase | Required half-up | Candidate half-even | Additional half-down control |
| ---: | ---: | ---: | ---: |
| 104¢ | 10¢ | 10¢ | 10¢ |
| 105¢ | 11¢ | 10¢ | 10¢ |
| 106¢ | 11¢ | 11¢ | 11¢ |
| 115¢ | 12¢ | 12¢ | 11¢ |

The half-down control underpays on all 1,000 ties in the same 10,001 purchases. This is a separate compiled probe, outside the two JUnit mutation comparisons.

## Generate the missing assertion

The [runner](../scripts/regression129.py) invokes the [CLI](../assurance/rollout/cli.py) on the submitted change. The missing test ID must match the reviewed contract before the [generator](../scripts/regression_replay.py) inserts a test into a temporary build copy. Two explicit templates cover these rules. No model, remote service or inference from the candidate's output is involved.

Each generated test emits its observed boolean or integer. The runner checks that observation against the expected JUnit result. On a failed assertion the test ID, exception type, expected value and actual value must all match. Compiler failures, unrelated test failures, skipped cases and missing reports invalidate the experiment.

The [shared JUnit parser](../assurance/intake/junit.py) validates the raw XML before any logs or properties are removed. The importer, project replay and downloadable replay all reject contradictory status attributes, suite-level errors, results hidden in logs and totals that disagree with the test cases. The replay additionally requires one fresh Surefire suite with explicit counts and a matching Maven exit. [Regression tests](../tests/test_regression129.py) run the same malformed reports against all three paths.

The `assertion` entry includes only the test ID, expected value and observed value. Failed JUnit entries also retain both values. Machine properties, raw logs and stack traces stay outside the archive. The editor groups missing tests, failed assertions, skipped tests and execution errors with the affected identities. A passing requirement map still needs a human to confirm the origin of the results.

## Run the connected experiment

Use the [native setup](../README.md#native-setup), Git 2.38+, JDK 17+ and Maven 3.9. Run the following from the Release Intelligence root. The first build may fetch public Maven dependencies.

```sh
.venv/bin/python -m scripts.regression129 --verify
```

This runs **30 isolated Maven builds** and six enforced CLI assessments. Ten builds reproduce the two five-stage investigations. The assertion study reuses the six expanded builds and adds six builds with the assertions removed. The same command checks the calendar, rebate and rounding probes and the [14 parcel builds](JAVA14.md). It succeeds only when observations match the saved evidence, including the deliberate failures and all controls.

After populating the cache, create the investigation ZIP at a fresh path.

```sh
.venv/bin/python -m scripts.regression129 --verify --offline --out .local/LOAN-14-investigation.zip
```

For a quick comparison of saved records against source inputs, run `.venv/bin/python -m scripts.regression129 --check`. This mode starts no builds.

## Check the download

**Download investigation** exports all three projects in `LOAN-14-investigation.zip`. The loan files live at the root and the second case under `rebate/`. The [parcel case](JAVA14.md) covers the third project. The dashboard only shows recorded evidence. Downloading it starts no builds.

Extract the ZIP into an empty directory. Inspect the code, then run the following from that folder using Python 3.11+, Git, the JDK and Maven. Replace the quoted path with the absolute path to your populated cache.

```sh
shasum -a 256 -c SHA256SUMS
python3 replay.py --offline --maven-repo "/path/to/Release Intelligence/.local/tools/m2"
```

Alternatively, `python3 replay.py` uses the default Maven cache and may download missing dependencies. The standalone ZIP reproduces all 30 builds, the calendar and purchase sweeps and the rounding control. Use the full project command for CLI decisions. Checksums establish consistency only.

The [earlier library integration](../examples/library/README.md) starts with all three tests. The [v12.9 record](../evaluation/v12.9/regression.json) preserves the earlier four-build loan experiment. The two current cases are independent of the [refund studies](CASE12.md).
