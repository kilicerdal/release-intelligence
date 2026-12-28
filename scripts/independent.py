"""Reproduce the frozen OpenAPI study and the corrected regression offline."""

import argparse
import json
from importlib.metadata import version
from pathlib import Path

from assurance.independent import (
    BLOBS_HASH,
    DATA,
    MODES,
    PROTOCOL_HASH,
    baseline_comparator,
    digest,
    predict,
    project,
    protocol,
    read_locked,
    score,
)
from assurance.signals import contracts

INPUTS = "5c1cb4e6a322b77d5b11cdd2e717882c60df1bbbd591bc211f21ad071e7bb116"
PREDICTIONS = "ec4726fa2bb2248ac45391d2f215c4dd14c2ebe866a5c015e71c57fb18dc7d86"
LABELS = "11a5de85cd52ea9b30861fe9800acc87de25fd1a386b41aad0750151465444b6"
LICENSE = "837402bd25fad9b704265801ca3f92566a98157c1f9a7acd6f446299ba1c305a"


def encoded(result):
    return (json.dumps(result, indent=2, allow_nan=False) + "\n").encode()


def check_snapshot(name, result):
    if encoded(result) != (DATA / name).read_bytes():
        raise ValueError(f"Replay differs from {name}")


def manifest():
    from assurance.signals import finite

    return {
        "scope": "Post-disclosure regression on the original examples and labels.",
        "protocol_sha256": PROTOCOL_HASH,
        "inputs_sha256": INPUTS,
        "labels_sha256": LABELS,
        "comparator_sha256": {
            "assurance/signals/contracts.py": digest(
                Path(contracts.__file__).read_bytes()
            ),
            "assurance/signals/finite.py": digest(Path(finite.__file__).read_bytes()),
        },
        "jsonschema": version("jsonschema"),
    }


def require_exact_result(result):
    # The original strict score counts review-only flags as hits. A corrected
    # result must identify the breaks directly, under both source descriptions.
    expected = {"tp": 102, "tn": 84, "fp": 0, "fn": 0, "errors": 0, "review_only": 0}
    for mode in MODES:
        if dict(result[mode]) != expected:
            raise ValueError(
                f"Unexpected regression outcome for {mode}: {dict(result[mode])}"
            )


def verify(source=None, *, out=None):
    spec = protocol(DATA)
    baseline = baseline_comparator(spec, DATA)
    read_locked(DATA / "blobs.json", BLOBS_HASH)
    if digest((DATA / "UPSTREAM-LICENSE").read_bytes()) != LICENSE:
        raise ValueError("Upstream license differs")
    inputs = read_locked(DATA / "inputs.json", INPUTS)
    if list(inputs) != spec["files"]:
        raise ValueError("Unexpected study selection")
    sources = manifest()
    if (
        out is None
        and encoded(sources) != (DATA / "current/manifest.json").read_bytes()
    ):
        raise ValueError(
            "Current comparator or validator differs from current/manifest.json"
        )
    original = predict(inputs, baseline=baseline)
    current = predict(inputs)
    read_locked(DATA / "predictions.json", PREDICTIONS)
    check_snapshot("predictions.json", original)
    if out is None:
        check_snapshot("current/predictions.json", current)
    # Only now may we join the same answer key to both runs.
    labels = read_locked(DATA / "labels.json", LABELS)
    check_snapshot("report.json", score(original, labels))
    result = score(current, labels)
    require_exact_result(result)
    if source is not None:
        upstream, answers = project(lambda name: (source / name).read_bytes())
        check_snapshot("inputs.json", upstream)
        check_snapshot("labels.json", answers)
    if out is None:
        check_snapshot("current/report.json", result)
    else:
        out.mkdir(parents=True, exist_ok=False)
        (out / "manifest.json").write_bytes(encoded(sources))
        (out / "predictions.json").write_bytes(encoded(current))
        (out / "report.json").write_bytes(encoded(result))
    return result


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    actions = parser.add_subparsers(dest="action", required=True)
    verify_cmd = actions.add_parser("verify", help="Verify both recorded runs")
    verify_cmd.add_argument(
        "--source", type=Path, help="Optional local upstream checkout"
    )
    fresh = actions.add_parser("regenerate", help="Replay into a new directory")
    fresh.add_argument("--out", type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        if args.action == "regenerate":
            result = verify(out=args.out)
        else:
            result = verify(args.source)
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
    primary = result["primary"]
    print(
        f"Reproduced baseline and corrected check on {result['cases']} examples. "
        f"Both encodings detected {primary['tp']}/{result['defects']} breaks, "
        f"cleared {primary['tn']}/{result['cases'] - result['defects']} compatible changes, "
        f"with {primary['fp']} false alarms and {primary['fn']} misses."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
