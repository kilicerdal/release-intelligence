# Contributing to Release Intelligence

Start with the [case study](docs/CASE_STUDY.md) and [demo](README.md#try-it-locally). Choose one behavior you want to change. A useful contribution shows what a reviewer would conclude before and after the change.

## Work locally

1. Install the [native development dependencies](README.md#native-setup) and run `sh verify.sh quick`.
2. Add a failing regression with a synthetic fixture. Keep examples independent of paid services, private credentials and real financial data.
3. Run the relevant focused tests. For UI changes, inspect the narrow layout and keyboard flow. For a changed verdict, explain exactly which observed assertion or policy input should change it.
4. Install the [full verification prerequisites](docs/VERIFY.md) and run `sh verify.sh full`. Record any skipped or unavailable checks explicitly. Do not report a local run as a hosted one.
5. Run `.venv/bin/python scripts/package_release.py --check` in the Git checkout. Review the staged diff, including generated material.

## What belongs in a pull request

Describe the problem, the change in behavior, evidence of the fix and any remaining risk. Use a cropped synthetic screenshot when layout changes. Do not attach raw traces, database dumps, access files or reviewer exports. For a sensitive report use [private reporting](SECURITY.md).

Prior study inputs, recorded choices and results are historical records. Add versioned fixtures for a new experiment. Explain selection, citation and credit rules independently. Any comparison using saved responses should identify the reuse and count new requests separately.

## Dependency changes

[Dependabot configuration](.github/dependabot.yml) requests weekly reviews for npm, Python, Maven, container images and Actions after repository publication. It does not enable automatic merging. Keep npm manifests and the lockfile together. Check both Python environments, Maven target compatibility, the PostgreSQL image in Compose and the Node version in Docker and CI. Reinstall the browser engines after changing Playwright and test a fresh container build after base image changes.

When a version change affects evaluation, include a comparison with the original controls. Report the decision and the reason for retaining or changing a pin.
