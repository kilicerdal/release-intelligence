"""Replay Dispatch offline and inspect one pair of OpenAPI documents."""

import argparse
from datetime import datetime
from pathlib import Path

from .study import ARCHIVE, document, encoded, predict, read, score, source_identity

# This final record fingerprints the report and prediction receipt. The latter
# fingerprints both the raw verdicts and the seal made before any comparison.
SCORED = "3a4dc7a45b39a03a2fe526cac448077bc67db65824013d814b2fe70efcdff9cf"


def verify(folder=ARCHIVE):
    scored = read(folder / "scored.json", SCORED)
    predicted = read(folder / "predicted.json", scored["predicted_sha256"])
    seal = read(folder / "seal.json", predicted["seal_sha256"])
    if not (
        datetime.fromisoformat(seal["sealed_utc"])
        < datetime.fromisoformat(predicted["predicted_utc"])
        < datetime.fromisoformat(scored["scored_utc"])
    ):
        raise ValueError("Expected the seal, predictions and score in that order")
    if source_identity() != seal["source"]:
        raise ValueError(
            "The frozen checker, generator, scorer or validator has changed"
        )
    files = seal["files"]
    read(folder / "protocol.json", files["protocol.json"])
    cases = read(folder / "cases.json", files["cases.json"])

    from assurance.signals.contracts import compare

    actual = predict(cases, compare)
    saved = read(folder / "predictions.json", predicted["predictions_sha256"])
    if actual != saved:
        raise ValueError("Replay verdicts differ from the original run")

    # Keep answers and business predicates outside the prediction step.
    from .fixtures import records

    answers = read(folder / "answers.json", files["answers.json"])
    if encoded(records()) != encoded((cases, answers)):
        raise ValueError(
            "The business predicates no longer reconstruct the sealed study"
        )
    report = score(cases, actual, answers)
    previous = read(folder / "report.json", scored["report_sha256"])
    if encoded(report) != encoded(previous) or not report["passed"]:
        raise ValueError("The recorded acceptance criteria failed")
    return cases, answers, actual, report


def main(argv=None):
    cli = argparse.ArgumentParser(description=__doc__)
    commands = cli.add_subparsers(dest="command", required=True)
    commands.add_parser(
        "verify", help="Check every fingerprint and recompute the verdicts and report"
    )
    show = commands.add_parser(
        "show", help="Inspect one example after a successful replay"
    )
    show.add_argument("code", help="12-character ID from cases.json")
    show.add_argument(
        "--out", type=Path, help="Save before.json and after.json in a new directory"
    )
    args = cli.parse_args(argv)
    try:
        cases, answers, actual, report = verify()
        if args.command == "verify":
            results = list(report["comparisons"].values())
            direct = sum(r["direct_breaks"] + r["direct_clears"] for r in results)
            controls = report["policy_controls"]
            print(
                f"Dispatch · {direct}/48 direct matches · {controls['exact_reviews']}/{controls['total']} policy reviews"
            )
            return
        code = args.code
        if code not in cases:
            cli.error(
                "Unknown case ID. Choose one from evaluation/contract-study/cases.json."
            )
        case = cases[code]
        if args.out:
            args.out.mkdir()
            for revision in ("before", "after"):
                with (args.out / f"{revision}.json").open("xb") as stream:
                    stream.write(encoded(document(case, revision)))
        print(
            encoded(
                {
                    "id": code,
                    "comparison": case,
                    "answer": answers[code],
                    "verdicts": actual[code],
                }
            ).decode(),
            end="",
        )
    except (OSError, ValueError) as exc:
        cli.exit(1, f"Dispatch verification failed · {exc}\n")


if __name__ == "__main__":
    main()
