# The $3 difference at 500 grams

[Open Parcel pricing](https://kilicerdal.github.io/release-intelligence/#parcel) · [Local dashboard](http://127.0.0.1:3000/challenge#parcel) · [Recorded builds](../evaluation/v14/java/parcel.json) · [Pricing rules](../evaluation/v14/java/requirements.json) · [Runner](../scripts/parcel14.py)

**Synthetic Java project · JUnit Jupiter · 14 temporary Git commits · 14 isolated Maven builds**

A domestic parcel weighing 1 through 500 grams should cost $5. A parcel weighing 501 through 1,000 grams should cost $8. A change to the comparison moves 500 grams into the expensive band. The submitted tests still pass. The customer pays $3 too much.

## Cross the builds

The [original method](../evaluation/v14/java/Postage.java) includes 500 grams. The candidate uses a strict comparison. In the [parameterized suite](../evaluation/v14/java/PostageTest.java), someone also changes the expected price at 500 grams from 500 cents to 800 cents.

| Program | Original tests | Changed tests |
| --- | --- | --- |
| Original, `grams <= 500` | `original` · 3/3 pass | `expectation` · 2/3 pass |
| Changed, `grams < 500` | `changed` · 2/3 pass | `masked` · 3/3 pass |

Read the diagonal first. Both submitted combinations look healthy. Now hold the tests constant and switch the program. Both crossed combinations fail at exactly 500 grams. The runner compares the two program fingerprints and the two suite fingerprints to keep the axes independent. It checks the failing assertion's identity, exception type, expected amount and observed charge.

**Recommendation — block the proposed change.** The new price needs a requirement decision. The active rule still says $5 at 500 grams.

## Inspect the evidence

The next four commits run identical production code. Each build starts in a new directory. JUnit emits the weight and two amounts, which the runner checks against the test source and report. The receipt retains only reviewed values, identities and outcomes.

| Commit | JUnit | What a green result can hide |
| --- | --- | --- |
| `weak` | 3/3 pass | The test still has its name, setup and observed $8 charge. It has lost its assertion. |
| `circular` | 3/3 pass | The expected amount comes from the same `Postage.cents(grams)` call as the actual charge. Both produce $8. |
| `missing` | 2/2 pass | The suite skips the 500-gram input. JUnit reuses the second index for 502 grams. |
| `restored` | 2/3 pass | The independent $5 expectation exposes the $8 charge again. |

A passing JUnit report alone cannot establish that an assertion was effective. The experiment checks each input weight and its expected price independently of the display index. The source inspection recognizes the explicit parameter, direct call and assertion forms in this fixture. It rejects unsupported forms during replay. It is not a general Java program analyzer.

## Check the fix

The first fix accepts weights through 501 grams at $5. The old checks cover 499, 500 and 502 grams and all pass. Add the parameter **501 grams → 800 cents** to the same code. The new test observes 500 cents, exposing a $3 undercharge.

| Commit | Comparison | Passed | Recommendation |
| --- | --- | ---: | --- |
| `wide` | `grams <= 501` | 3/3 | Review the remaining risk |
| `extra` | `grams <= 501` | 3/4 | Block |
| `repair` | `grams < 501` | 4/4 | Human review |

The first two program hashes match. The last two test hashes match. The added parameter isolates the evidence that changed the recommendation. A review result never approves a deployment.

## Review the rule

Four scenarios reuse the observed code and test results with different requirement records. The approval flags are synthetic inputs. Changing the scenario leaves the recorded source files and Git history untouched.

| Scenario | Lower price through | Expected at 500 g | Observed | Finding |
| --- | --- | ---: | ---: | --- |
| Earlier rule remains in force | 500 g | $5 | $8 | Accidental change |
| Draft proposes 499 g | 500 g remains active | $8 | $8 | Unapproved change |
| Revision 2 is approved | 499 g | $8 | $8 | Intentional change |
| Earlier test with approved revision 2 | 499 g | $5 | $8 | Outdated test |

## Trace the history

Select a commit to inspect its Git ID, parent comparison, code and test source. The complete repair branch goes from `original` through `changed`, `weak`, `missing`, `restored`, `wide`, `extra`, `repair`, `renamed`, `split` and `merged`. The other three commits are comparison branches.

The runner compares the set of weights, expected prices and independent checks before and after a method edit. A likely rename from `postage` to `chargeByWeight` keeps the earlier mapping until the reviewer confirms the proposed method. The confirmation is local to this comparison. Splitting the method into two price bands and merging it again preserves all four pairs. Losing a parameter or changing its expected value prevents this classification.

The retired `PARCEL-2` mapping needs a maintenance review. The former flat rate was replaced by `PARCEL-3` and the old method has disappeared. Check the replacement coverage before retiring the mapping. The tool deletes nothing.

## Reproduce the results

Use Python 3.11+, Git 2.38+, a JDK supporting Java 17 and Maven 3.9. The first build may download public dependencies. Omit `--offline` until the Maven cache is populated.

From a [configured checkout](../README.md#native-setup), check the saved inputs, run the parcel history, or inspect a specific commit.

```sh
.venv/bin/python -m scripts.parcel14 --check
.venv/bin/python -m scripts.parcel14 --verify --offline
.venv/bin/python -m scripts.parcel14 --review masked
.venv/bin/python -m scripts.parcel14 --review extra
.venv/bin/python -m scripts.parcel14 --review renamed --confirm-rename parcel.PostageTest::chargeByWeight
```

The review commands print evidence. A successful command means the record was read and checked. Read the decision field for the recommendation. Use the following command at a fresh output path to verify all projects and prepare the download.

```sh
.venv/bin/python -m scripts.regression129 --verify --offline --out .local/LOAN-14-investigation.zip
```

The ZIP keeps its original filename. It now includes **30 Maven builds** across three projects. Ten reproduce the [loan and rebate investigations](REGRESSION129.md), six remove their assertions, and fourteen reproduce the parcel history. The calendar sweep checks 1,098 inputs per revision, and the rebate sweep checks all 10,001 whole-cent amounts from 0 to 10,000 cents per revision. The separately compiled half-down control distinguishes the two incorrect rounding rules at 115 cents.

After extracting the download into an empty folder, inspect the sources and run the following there. Replace the example cache path.

```sh
shasum -a 256 -c SHA256SUMS
python3 -I -S replay.py --offline --maven-repo "/absolute/path/to/.local/tools/m2"
```

The standalone replay uses standard-library Python, Git, Maven and the JDK. It verifies the checked inputs, recreates temporary Git histories and compares fresh outcomes with saved records. The checkout also executes the original six release CLI assessments. The intentional failures are required. The Maven builds and independent probes sit outside the normal JUnit suite count. Local checksums establish consistency, without certifying authorship.
