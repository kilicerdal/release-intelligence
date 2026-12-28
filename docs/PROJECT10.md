# Review a local Git change

Can a passing report hide a requirement that no longer runs? Open `/investigate#project` and select **Your project**. The [library example](../evaluation/v10/library.json) lets you compare three commits, trace a boundary failure and try the same review with missing evidence. It works without GitHub credentials or a model.

## Try three outcomes

1. **Compare revisions.** Keep `baseline` as the base and `defective` as the head. Expand `src/main/java/library/Loan.java` and inspect the change to the due-date comparison.
2. **Map a requirement.** Keep `LOAN-14`, select the changed Java file and choose **Select all checks**. A return on the due date must still count as on time.
3. **Review evidence.** The decision is **BLOCK**. The early return and first late day pass. Only `library.LoanTest::dueDayIsInclusive` fails. Use **Edit map** and deselect the failing test. It still blocks under **Outside requirement**.

Use **Reset to example** between comparisons and repeat the mapping. With `defective` as base and `repair` as head, all three tests pass. Reverse to `baseline` as head to see three missing results. The test list comes from every revision in the snapshot. Only the selected head supplies outcomes.

To regenerate the example after [native setup](../README.md#native-setup) and the Java checks in [full verification](VERIFY.md), run this from the Release Intelligence root.

```sh
.venv/bin/python -m assurance.field library
```

The [example builder](../scripts/library.py) runs Maven in a disposable Git repository. The [importer](../assurance/field/project.py) checks the three revisions and six directional comparisons against the saved example, normalizing commit IDs for different Git object formats. These example commits belong to that temporary repository.

## Prepare your own snapshot

Use an authorized local checkout with the required commits already present. Generate JUnit XML using your project's normal test command. Keep a separate report for each tested revision. In the following example, set `RI` to the absolute path of the [launcher](../ri) in the configured Release Intelligence checkout, then run the commands from your project's root. Replace the example repository, branch and report path with your own.

```sh
RI="/path/to/Release Intelligence/ri"
"$RI" onboard --name example/library \
  --ref main --ref HEAD \
  --junit HEAD target/surefire-reports/TEST-library.LoanTest.xml
```

The command prints the path to a new `.local/project-*.json` file in the current repository. Choose **Open project JSON** and select that file. The [wizard](../app/investigate/Project.tsx) reads the snapshot in the browser. The importer compares committed trees without switching branches, running the project's tests or including uncommitted edits.

| Input | Limits and behavior |
| --- | --- |
| Revisions | Supply 2–6 local refs resolving to distinct commits. If `main` and `HEAD` coincide, choose another commit. The snapshot includes both directions for every pair. |
| Changes | Up to 200 paths per comparison. Identical trees have nothing to map. Renames appear as a removal and an addition. Binary changes have no text patch. |
| JUnit | Use at most one regular, non-symlink XML file per selected ref, at most 256,000 bytes and 3,000 unique `classname::name` results. Repeat `--junit REF FILE` using the exact ref names. A snapshot without any results supports browsing only. |
| Source | Patches are omitted by default. Optional `--include-patch` allows up to 300,000 bytes of text diff per comparison. The entire snapshot must fit within 4,000,000 bytes. Reduce the ref count or omit patches if necessary. |
| Mapping | Enter one requirement ID such as `LOAN-14`, a title and a workflow path such as `.github/workflows/tests.yml`. Map 1–25 changed paths and at least one check. Up to 18,000 unique checks can appear across six reports. Changing revisions clears the selections. |

The list shows 100 checks per page. Search by class or test name and use **Missing only** to see checks that ran on another revision but have no head result. **Add matching** adds every match across pages to your selection. **Select all checks** includes the entire inventory even when a filter is active. The counters show how many missing checks are required and how many are outside your map.

Every changed path needs coverage. A missing, skipped, failed or errored required check blocks the review. Any reported non-passing check outside the selection also blocks it. One wizard map cannot clear a comparison with more than 25 changed paths. The [packet format](INTAKE.md) supports multiple requirements for larger maps.

## Export and recheck

**Download report** creates `investigation.html` with both commit IDs, the mapping, verdict, head outcomes, any included patches for that pair and a repeat command. **Export CLI packet** creates `review.json` when the head has reported outcomes. The `ri-review-2` packet contains both commits, every changed path, a single Critical requirement, an empty dependency list and JUnit XML reconstructed from all recorded head test names and states. It omits patches, original logs and failure messages. Keep the original reports for diagnosis.

Both exports show the same SHA-256 digest of the format version, repository label, base, head and sorted path list. This catches accidental changes to the comparison. Anyone with the packet can recompute the digest. It cannot authenticate the project, mapping or test run. If the reconstructed XML exceeds 256,000 bytes or the packet exceeds 6,000,000 bytes, the wizard offers the complete HTML review and explains the limit. It never drops checks to fit.

Run the following from the same project, using the saved packet's actual location. For a repeatable review, substitute the full base and head IDs shown in the HTML report for moving refs.

```sh
"$RI" analyze --packet review.json --base main --head HEAD --enforce
```

The [CLI](../assurance/rollout/cli.py) resolves both commits and recomputes the changed paths from Git. A different base, head or set of paths stops the command with exit **2** before it writes any annotation. If a branch moved, use the recorded IDs to replay the original comparison or generate a new snapshot. Providing only one ref is invalid.

For the bundled example, use `"$RI" analyze --packet review.json --enforce` because the temporary commits are absent from your project. Without refs, the CLI checks the recorded comparison for consistency and reports `comparison.checkedAgainstGit: false`. A successful Git comparison sets this field to `true`.

With [enforcement](COMMANDS.md#enforce-the-decision), a block exits **1**, invalid input exits **2**, and even **MAPPED CHECKS PASSED** exits **3** for unverified execution. Matching IDs cannot prove who ran the tests or which code they exercised. Reviewing an imported packet never grants automatic release clearance.

## Keep the evidence private

The wizard does not upload the project file or pass its contents to the [case assistant](AI10.md). Resetting the example or leaving the tab clears the working selection. Files written by the launcher and browser remain on disk. Check that the destination project's Git rules exclude private output. Even without patches, repository names, refs, test IDs and paths may disclose sensitive information. Optional diffs can expose deleted secrets as well as new code. Inspect every file before sharing it.
