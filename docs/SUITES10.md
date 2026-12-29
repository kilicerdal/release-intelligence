# What did the tests actually prove?

[Open Test quality](http://127.0.0.1:3000/investigate#tests) · [Recorded results](../evaluation/v10/suites/report.json) · [Native receipts and raw timings](../evaluation/v10/suites/observations.json) · [Regression tests](../tests/test_suites.py)

After a lost confirmation, the faulty and corrected payment services both returned HTTP 504 followed by 200. The customer started with $1,000 and paid $25. The faulty service left $950. The corrected service left $975. A status-only test passed on both services in all three frameworks.

## Run the checks

After [native setup](../README.md#native-setup), run these commands from the checkout root.

```sh
.venv/bin/python -m assurance.suites verify
.venv/bin/python -m pytest -q tests/test_suites.py
```

The [original Maven configuration](../evaluation/history/v10/examples/java/pom.xml.txt) preserves the exact input to the v10 study. Verification checks its SHA-256 against the original observation and a separate pinned digest. It also verifies the [live POM](../examples/java/pom.xml) against the [reviewed versions and digest](../evaluation/v16.0/suites-pom.json). Only compiler and Surefire version changes are permitted. Native runs use the live POM and must reproduce every recorded outcome.

Offline verification independently recomputes payment expectations and fault signatures, compares template and source fingerprints, checks the saved native result inventory, reruns the shard examples and validates all timing rows. Replaying a receipt cannot independently establish that its test process ran. To launch the actual tools, use [full verification](VERIFY.md). It populates the local Maven repository before running the workshop. With the toolchain and cache ready, repeat the components independently.

```sh
.venv/bin/python -m assurance.suites native
.venv/bin/python -m assurance.suites time
.venv/bin/python -m assurance.suites live
```

The first command runs all three frameworks. The second runs the change-selection experiment. The third does both. No AI service, external application or user database is involved. Run as an ordinary user with the PostgreSQL utilities on PATH. Measurement commands print fresh results and leave the saved release evidence untouched.

## v8.9 · Qualify generated tests in their native frameworks

The [runner](../assurance/suites/native.py) calls the [workshop generator](../assurance/lab/drafts.py) for each of its seven named cases. The independent [template validator](../assurance/blind/drafts.py) checks the static structure and financial literals. The [adapter](../assurance/suites/cases.py) rebinds test names, the known provider and a temporary loopback endpoint. There is no path for pasted code, repository code supplied by an importer, or model output to enter the native runners.

| Workshop scenario | Amount | Fault | Expected failing assertion |
| --- | ---: | --- | --- |
| timeout | $25.00 | A retry debits twice | Balance |
| high | $1,000.00 | Funds checked before finding the earlier posting | Status sequence |
| normal | $25.00 | An extra cent deducted | Balance |
| funds | $1,000.01 | An overdraft incorrectly allowed | Status sequence |
| exact | $1,000.00 | An exact-balance debit rejected | Status sequence |
| replay | $25.00 | Replaying a settled payment debits again | Balance |
| repeat | $25.00 | Two lost confirmations cause another debit | Balance |

Each framework executed one matched faulty and repaired pair per row on fresh accounts. The primary study had **42 executions**. All 21 faulty tests failed on the intended assertion and all 21 repairs passed. Twelve additional executions belong to the maintenance experiment below. These intentional failures are controlled subtests. They do not count as passing application tests.

- **pytest** executes generated Python against the in-process FastAPI client. Its dictionary assertion must show the expected and observed field values at the exact assertion line.
- **Playwright** runs generated TypeScript with its API request fixture against a loopback FastAPI server. The runner verifies the source line, matcher and both sides of the numeric or array difference. This exercises HTTP and TypeScript. Browser rendering is tested separately.
- **REST Assured** runs the generated Java through the [Maven build](../examples/java/pom.xml), JUnit Jupiter and Surefire. The assertion exception, expected and observed values and Java line must all match.

The expected runner exit alone cannot qualify a fault. Missing reports, unexpected tests, mismatched assertions, broken controls and duplicate cases fail the check. Diagnostics distinguish compilation issues, runner failures and timeouts. Temporary projects and accounts are discarded. Only normalized outcomes and source line numbers are recorded. Earlier [bounded source checks](BLIND84.md) cover more shapes than the seven named scenarios executed here.

## v9.0 · When is selecting fewer tests worth it?

```sh
.venv/bin/python -m assurance.suites plan bank/settlement.py
.venv/bin/python -m assurance.suites plan an-unmapped-change.py
```

The [measurement](../assurance/suites/timing.py) compares three plans for a controlled change to `bank/settlement.py`. The complete workload here is the [twelve-probe payment experiment](../assurance/research/suite.py), separate from the repository-wide suite. Each probe exercises a repaired control and ten seeded faults with debit identity enabled. Results are written to a private PostgreSQL table and read back before accepting a measurement.

| Plan | Probes | Escaped fault classes | Cold median | Warm median |
| --- | ---: | ---: | ---: | ---: |
| Full payment workload | 12 | 0 | 991.120 ms | 6.149 ms |
| Changed paths only | 3 | 6 | 979.511 ms | 5.243 ms |
| Changed paths plus five mandatory probes | 8 | 0 | 985.201 ms | 5.578 ms |

Each cell uses the median of three trials on Darwin arm64, 10 logical CPUs, Python 3.13.18. The plan order rotated each round. A cold trial includes private cluster creation and shutdown. Warm trials reuse a primed database service and create a fresh connection and table each time. Discovery, setup, execution, table removal and connection teardown all contribute to the interval. Cold refers to the database lifecycle only. The OS file cache and Python process are shared. These measurements describe this machine and workload only.

A smaller presubmit plan needs equal seeded detection and at least 10% lower median time in **both** arms. The threshold is a local design choice. The observed eight-probe plan kept all ten detections but missed the savings threshold. The full workload remains the recommendation. Unmapped or unmeasured changes also fall back to all probes. This command never disables tests or overrides the release gate.

## v9.2 · Can four green reports still be incomplete?

```sh
.venv/bin/python -m assurance.suites shards \
  --plan evaluation/v10/suites/plan.json \
  --reports evaluation/v10/suites/reports.json
```

Keep the [trusted plan](../evaluation/v10/suites/plan.json) separate from the [JUnit deliveries](../evaluation/v10/suites/reports.json). The example uses fictional revision and workflow metadata. The [checker](../assurance/suites/shards.py) verifies the full revision, workflow, environment, run number and attempt for each delivery. Each expected partition and each exact class and test name must appear once in the assigned partition. Every result must pass. Reordering complete reports preserves the same digest.

For a negative control, make a local copy of the delivery array and replace its final object with a copy of the first. All four suites now look green and contain twelve results. Only nine identities are unique. The checker reports a repeated shard and missing tests. The [recorded examples](../evaluation/v10/suites/report.json) include this case, a missing shard, copied test identities, mixed metadata and a skipped boundary check.

Exit 0 means the submitted inventory is complete relative to the plan. Exit 1 means a discrepancy blocked it. Exit 2 means the command or input was invalid. Completeness cannot authenticate a self-reported checkout or prove that an assertion was meaningful. Store plans independently and retain execution provenance.

## v9.4 · Which tests can be consolidated?

```sh
.venv/bin/python -m assurance.suites quality evaluation/v10/suites/maintenance.json
```

The [measurement rows](../evaluation/v10/suites/maintenance.json) pair each test with its repaired result, checked fields and observed fault detections. For each framework, the harness executed an additional status-only timeout check and a duplicate full timeout check against both services. These six extra pairs explain the twelve maintenance executions.

The [analyzer](../assurance/suites/quality.py) identified three status-only checks that missed the duplicate debit and three equivalent copies. The proposed selection keeps 21 of 27 pairs. It preserves the set of detected faults for each operation and language, covering all seven fault classes. Shared fields across frameworks are reported separately. Independent transport paths stay in the plan.

Use the same input format with locally measured observations. A weak test gets a warning when it detects none of the exercised faults. It can still be worth keeping if no stronger test covers its assertions. A duplicate needs the same operation, assertion set, fault panel and observed detections within one framework. The comparison depends on the supplied operation identifiers and measured outcomes. It cannot prove universal semantic equivalence or find every possible regression. No source files are removed or rewritten.
