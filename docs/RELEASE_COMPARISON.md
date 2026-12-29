# What changed between releases?

[Read the recorded comparison](../evaluation/v16.0/comparison.md) or reproduce it with Python 3.11 or newer from the project root. The comparison uses the standard library and works offline. No installation, account or Git history is required.

```sh
python3 -I -S scripts/release_comparison.py
python3 -I -S scripts/release_comparison.py --json
```

The default report compares the published v15.0.0 build (2,871 executions) with the current v16.0.0 candidate (2,886 executions). The current inventory has 19 added and 7 retired Python IDs. Seven additions and seven retirements correspond to version-specific arguments in the [release instruction tests](../tests/test_instructions150.py); the other 12 additions cover engineering failure records and privacy-safe diagnostics. Each browser engine adds one delayed-hydration input-readiness case. Changing the expected guide, command or version changes a parameterized test’s ID, so the total alone cannot explain the inventory changes.

## Compare two downloaded releases

Use one directory per release. Keep each release’s original file names. From the [official releases](https://github.com/kilicerdal/release-intelligence/releases), save the following files for each version.

- `SHA256SUMS`, `Archive-results.json` and `Cases.json`
- The versioned `Release-Intelligence-vX.Y.Z.html` demo and `Release-Intelligence-vX.Y.Z.zip` project source archive
- `Performance.json` and `Coverage.json` when listed in the manifest

Use the source archive from the attachments. GitHub’s automatically generated source archive has different contents. Replace the two example directory names with your own local paths.

```sh
python3 -I -S scripts/release_comparison.py --published ./earlier ./later
python3 -I -S scripts/release_comparison.py --published ./earlier ./later --json
```

The command reads manifests, checks the evidence files and HTML against their listed digests, and matches each source ZIP to its verified summary. It never executes files from either directory. It verifies the anonymous execution inventories, including the overlapping quick run, and compares only the full runs. A missing required attachment, duplicate manifest entry, changed demo or inconsistent report fails the command. Other attachments such as films are outside this check. Verify the origin of each manifest separately. Supplied directories can be local drafts, so this mode cannot establish publication status.

The initial v15.0.0 release had no performance attachment. Its [separately retained measurements](../evaluation/v15.0/performance.json) match the [published HTML digest](../evaluation/publication/assets.txt). The comparison requires the original v15.0.0 manifest before using that fallback on downloaded files. For any other release lacking a listed performance report, only the raw HTML size is available. The report leaves missing metrics unavailable.

The v15.0.0 downloads contained no `Coverage.json`. Download comparison mode leaves that side unavailable. The default comparison instead uses an explicitly identified retrospective measurement made from the published v15.0.0 source archive. Neither mode infers coverage from passed tests.

## Read the evidence

| Measure | Interpretation |
| --- | --- |
| Test inventory | Independent set differences for Python, Java, API and each browser. An ID absent from the second run is classified as retired for this comparison. A rename can produce one addition and one retirement. |
| Verification stages | The named checks attached to each full run. Setup and launch controls run separately. Their counts stay outside the main total. |
| Accessibility | Recorded dashboard and offline views. These counts cannot establish conformance or manual usability. |
| Python line and branch coverage | A separate, bounded run reports executed statements and branch destinations reached, each divided by the matching executable total. Differences use percentage points. |
| Offline performance | Local Chromium runs with a fixed viewport. The reader recalculates ready p75 from five observations, interaction p95 from 36 observations and heap growth from the before and after values. The level-nine gzip size comes from the [measurement script](../scripts/performance.cjs). |

The timing and heap deltas appear only when both browser versions, platforms and viewports agree. Matching profiles cannot guarantee identical hardware or background load. A small timing difference in either direction can reflect measurement noise. Fewer HTML bytes alone cannot establish faster interaction.

The [reader](../scripts/release_comparison.py) compares frozen records. A new measurement is a separate experiment. To update a candidate, rebuild the demo, run `node scripts/performance.cjs` and retain the resulting `.local/portable-performance.json` beside that candidate’s verification records after checking its HTML digest. Preserve the published baseline. Then regenerate the report and run the [comparison checks](../scripts/check_release_comparison.py) before packaging.

```sh
python3 -I -S scripts/check_release_comparison.py
```

## Reproduce the selected Python coverage experiment

The [v15.0.0 measurement](../evaluation/v15.0/coverage.json) uses the pinned published source ZIP. The [v16.0.0 measurement](../evaluation/v16.0/coverage.json) uses the candidate tree. The [measurement script](../scripts/measure_coverage.py) runs `tests/test_intake.py` and `tests/test_rollout*.py` with branch tracking enabled for `assurance/intake` and `assurance/rollout`. These are separate local measurements. They describe neither hosted results nor code coverage across the whole repository. Their test counts overlap the verification inventory.

The reader recomputes each total from the per-file numerators and denominators. The candidate’s code and test digests must match the checkout. When comparing two downloads, each available receipt must match the tag and every scoped Python source and test in its verified ZIP. The reader checks the ZIP without running its contents. It reports a change only when the instrument, version, selected source paths, test file bytes and passing test count match. Code differences within an unchanged set of module paths are permitted. Missing evidence yields an unavailable value in Markdown and `null` in JSON.

For a fresh experiment, start with [native setup](../README.md#native-setup) in the v16 checkout. Save the [published source ZIP](https://github.com/kilicerdal/release-intelligence/releases/download/v15.0.0/Release-Intelligence-v15.0.0.zip) in a separate folder called `earlier` under the project root or adjust the archive argument below. Install the optional coverage tool into a temporary directory. Only this installation needs package access. The experiment runs local tests and writes separate results without replacing retained evidence.

```sh
work="$(mktemp -d)"
.venv/bin/python -m pip install --no-deps --target "$work/tools" coverage==7.12.0
PYTHONPATH="$work/tools" .venv/bin/python -m scripts.measure_coverage --run \
  --archive earlier/Release-Intelligence-v15.0.0.zip --out "$work/v15.json"
PYTHONPATH="$work/tools" .venv/bin/python -m scripts.measure_coverage --run \
  --out "$work/v16.json"
diff -u evaluation/v15.0/coverage.json "$work/v15.json"
diff -u evaluation/v16.0/coverage.json "$work/v16.json"
```

Inspect differences before accepting any new record. Keep the published history intact. For a reviewed candidate update, save the new candidate report as `evaluation/v16.0/coverage.json`, then regenerate the comparison and check its exact bytes.

```sh
python3 -I -S scripts/release_comparison.py > "$work/comparison.md" &&
  cp "$work/comparison.md" evaluation/v16.0/comparison.md
python3 -I -S scripts/check_release_comparison.py
```
