# Original v4.0 verification inputs

The [v4.0 verification snapshot](../v4/checks.json) recorded SHA-256 values for 29 files. Ten source files changed in the v4.1 review. The v4.2 tour also needed a new package lock, so this directory now holds the original [dependency snapshot](v4.0/package-lock.json.txt). Their original bytes are retained here as inert text under `v4.0/<original path>.txt`. Unchanged files, including the original recording, remain at their recorded paths.

Run `python3 scripts/package_release.py --check` from a Git checkout. It verifies all 29 entries using the archived copy where present. This preserves the original checks without treating newer code as part of the earlier run. These local checks detect accidental drift. They provide no independent custody of the data.

The [v4.1 study notes](../../docs/STUDY_V41.md) explain the correction. The original predictions, protocol, study data and manifest remain unchanged.
