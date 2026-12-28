# Developer review commands

Use the [native project setup](../README.md#native-setup). Run from the project root. The executable [ri](../ri) uses the adjacent virtual environment. It never submits a review, pushes a commit or deploys a release.

## Reproduce a Java regression

[LOAN-14 and REBATE-7](REGRESSION129.md) run five clean Maven builds each. The command checks the recorded outcomes and exports both cases together. Choose a fresh output filename.

```sh
.venv/bin/python -m scripts.regression129 --verify --out LOAN-14-investigation.zip
```

## Check a downloaded review

The [same checker](EVIDENCE129.md) accepts a saved database report. Try `python3 -m scripts.check_review evaluation/v12.6/postgres.json`.

Run `python3 -m scripts.check_review evaluation/v12.4/review.json` with the standard library. Replace the last argument with your file path. Read [what the result proves](RECEIPTS124.md) before interpreting a blocked decision.

## Check local prerequisites

Run `./ri doctor` for a quick check or `./ri doctor --full` to include browser, database and integration tools. Use `--check` for only failures and the summary, or `--json` for a machine-readable report. Exit **0** means the prerequisites were found and **1** means a check needs attention. This command inspects local tools without installing anything. It also checks the native demo paths, selected ports and built API destination. Use `--isolated` for disposable verification while a demo is already running. See [startup checks and recovery](OPERATIONS.md#startup-checks-and-recovery).

## Compare an existing project

Use [the onboarding walkthrough](PROJECT10.md) to compare two to six explicit local revisions and bind JUnit inventories. Run the installed launcher's `onboard` command from that project. Open the generated file under **Release investigations → Your project**. The browser can export both a standalone HTML report and an analysis packet for the commands below.

## Review the built-in case

```sh
./ri analyze --base main --head candidate
./ri investigate PAYMENT-482
./ri explain --decision BLOCK
./ri reproduce FAILURE-104
./ri verify --repair PAYMENT-482
./ri analyze --base main --head repair
```

With no packet, `main`, `candidate` and `repair` are synthetic scenario labels. No Git history is required. PAYMENT-482 and FAILURE-104 identify the same refund race. The reproduction goes to `.local/ri-replay.zip`. It contains instructions and executable Python. Run it only from trusted sources.

The CLI emits JSON. By default, a successful analysis may report a block. Use enforcement when the process exit code should determine whether a subsequent step runs.

## Enforce the decision

```sh
./ri analyze --enforce
./ri analyze --base main --head repair --enforce
./ri annotate --packet evaluation/v8.0/certifi.json --enforce
```

Run those commands individually. The expected exits are 1, 0 and 3. Both commands retain their JSON output for completed reviews. An enforced annotation writes its findings before the process exits.

| Exit | Meaning |
| ---: | --- |
| 0 | The complete synthetic comparison cleared. |
| 1 | A discrepancy or blocking check was found. |
| 2 | Input, comparison or verification failed. Read the error on standard error. |
| 3 | Review is required or the imported execution identity remains unverified. |

Enforcement is local. A passing JUnit report and matching Git revision cannot authenticate who executed a suite. Treat every nonzero exit as a stop.

## Inspect your own change

```sh
./ri analyze --packet evaluation/v8.0/referencing.json
./ri analyze --packet evaluation/v8.0/certifi.json
./ri annotate
```

The first commands read installed-package case inventories through the existing [JUnit adapter](INTAKE.md). The last command writes the simulated block to `.local/ri-review.json`. Open it in [VS Code or IntelliJ IDEA](INTEROP.md#read-a-decision-in-vs-code).

For a repository with actual commits, prepare a trusted requirement map, the JUnit XML and the full tested commit ID in the [packet format](../evaluation/v8.0/certifi.json). From that repository run the installed checkout's launcher with your packet.

```sh
/path/to/ri annotate --base HEAD^ --head HEAD --packet .local/packet.json
```

Both `analyze` and `annotate` accept the [wizard export](PROJECT10.md#export-and-recheck). With `--base` and `--head`, the CLI requires the exact base commit, head commit and changed paths recorded in a `ri-review-2` packet. A mismatch exits **2** before any new annotation is written. Without refs it relies on the recorded comparison and reports `checkedAgainstGit: false`. Older unversioned packets retain their 500-check limit and head-only binding. For those packets the CLI substitutes the actual changed paths from Git.

Findings anchor to the first affected line, with line one as a fallback. Failure outside the active map remains a packet-level finding. Editor findings group up to 500 test IDs each. If a report exceeds the editor's 2 MB limit, rerun with `analyze` to retain all findings. The JSON stores no raw XML. Inspect changed files before using their locations. Neither a revision string nor a JUnit outcome authenticates an external execution. Preserve the requirement mapping separately from untrusted test inputs.

## Measure what a shorter suite missed

```sh
./ri shadow
./ri shadow --select receipt,individual,serial,concurrent,conservation
./ri shadow --version repair
./ri metrics
```

The [runner](../assurance/rollout/selection.py) alternates execution order and keeps three measured time samples per plan. The signed difference is full median minus selected median in nanoseconds. A negative value means the selected plan was slower. The report also lists failing checks omitted by the selection. A shorter run can miss all failures.

`./ri metrics` recomputes [order-level errors, release decisions and escaped defects](ORACLE.md#what-the-benchmark-measures) for stable, candidate and repair. It includes the observed and expected results for order 240, policy mutation witnesses and validation results for all eight generated tests. Timing samples stay in `shadow` so the metrics can be reproduced exactly.

## Retain a small regression

```sh
./ri promote --case 1
RI_RELEASE=candidate .venv/bin/python -m pytest -q .local/test_refund_1.py
RI_RELEASE=repair .venv/bin/python -m pytest -q .local/test_refund_1.py
```

The candidate is expected to fail. The repair must pass. The generated case matches the [permanent regression](../tests/test_refund_1.py) that runs in quick and full verification. Cases 2, 5 and 7 are valid controls on both versions. Promotion checks the chosen test against [independent expectations and deliberately faulty results](ORACLE.md#checking-the-checks) before writing a private file. It never changes tracked tests automatically.

## Replay all recorded package cases

```sh
.venv/bin/python -m assurance.intake verify
.venv/bin/python -m assurance.rollout verify
```

The adapters run 41 jsonschema, 110 referencing and 3 certifi checks from the pinned Python distributions. They compare the actual XML case identities and outcomes with the reviewed inventories. The changed paths and workflow names are illustrative. These runs do not inspect a live pull request.
