"""Recount anonymous test executions offline using Python 3.11+ and two JSON files."""

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path

LIMIT = 16 * 1024 * 1024
SUITES = ("pytest", "java", "playwright")
PROJECTS = ("chromium", "firefox", "webkit", "api")
SCHEMA = "ri-execution-cases-1"


class Mismatch(ValueError):
    """Only fixed diagnostic messages and trusted labels are safe to print."""


def require(ok, reason):
    if not ok:
        raise Mismatch(reason)


def unique(items):
    result = dict(items)
    require(len(result) == len(items), "Duplicate JSON field or execution ID.")
    return result


def parse(raw):
    require(0 < len(raw) <= LIMIT, "Unexpected report length.")
    data = json.loads(raw.decode("utf-8"), object_pairs_hook=unique)
    require(isinstance(data, dict), "Expected a JSON object.")
    return data


def canonical(data):
    return (json.dumps(data, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def read(path):
    require(path.is_file() and not path.is_symlink(), "Expected a regular file.")
    with path.open("rb") as stream:
        return stream.read(LIMIT + 1)


def exact_keys(obj, expected):
    require(isinstance(obj, dict) and set(obj) == set(expected), "Unexpected fields.")


def count(rows):
    require(isinstance(rows, dict) and rows, "Missing execution records.")
    for identity, outcome in rows.items():
        require(re.fullmatch("[a-f0-9]{64}", identity), "Invalid anonymous case ID.")
        require(outcome == "passed", "An execution did not pass.")
    return len(rows)


def matrix(projects):
    exact_keys(projects, PROJECTS)
    counts = {project: count(projects[project]) for project in PROJECTS}
    names = set(projects["chromium"])
    require(
        names == set(projects["firefox"]) == set(projects["webkit"]),
        "Browser projects ran different cases.",
    )
    require(names.isdisjoint(projects["api"]), "An API case also ran in a browser.")
    return counts


def recount(cases, claim, mode):
    suites = ("pytest",) if mode == "quick" else SUITES
    exact_keys(cases, suites)
    exact_keys(claim["suites"], suites)
    result = {"suites": {}, "passed": 0}
    for suite in suites:
        records = cases[suite]
        if suite == "playwright":
            result["projects"] = matrix(records)
            require(
                canonical(result["projects"]) == canonical(claim["projects"]),
                "Browser execution counts differ.",
            )
            n = sum(result["projects"].values())
        else:
            n = count(records)
        # The summary uses a fingerprint of the complete ID-to-outcome map.
        # A replacement case changes the fingerprint even at an identical count.
        inventory = {"inventory_sha256": digest(canonical(records)), "passed": n}
        require(
            canonical(inventory) == canonical(claim["suites"][suite]),
            f"{mode} {suite} count or inventory differs.",
        )
        result["suites"][suite] = inventory
        result["passed"] += n
    require(
        type(claim["passed"]) is int and result["passed"] == claim["passed"],
        "Total does not match the execution records.",
    )
    return result


def workflow_identity(commit, run_id, attempt):
    """Public GitHub identifiers. Keep numbers as strings across JSON runtimes."""
    require(
        isinstance(commit, str) and re.fullmatch("[a-f0-9]{40}", commit),
        "Invalid workflow commit.",
    )
    require(
        all(
            isinstance(v, str) and re.fullmatch("[1-9][0-9]{0,19}", v)
            for v in (run_id, attempt)
        ),
        "Invalid workflow run or attempt.",
    )
    return {"commit": commit, "run_id": run_id, "attempt": attempt}


def match_recovery(raw, identity):
    record = parse(raw)
    exact_keys(record, {"schema", "mode", "passed", "report_sha256", *identity})
    require(
        record["schema"] == "ri-recovery-1"
        and record["mode"] == "recovery"
        and record["passed"] is True,
        "Recovery did not pass.",
    )
    require(
        isinstance(record["report_sha256"], str)
        and re.fullmatch("[a-f0-9]{64}", record["report_sha256"]),
        "Invalid recovery report digest.",
    )
    require(
        all(record[k] == v for k, v in identity.items()),
        "Recovery belongs to a different commit, run or attempt.",
    )


def verify(
    cases_bytes,
    summary_bytes,
    *,
    archive=None,
    commit=None,
    run_id=None,
    attempt=None,
    recovery=None,
):
    """Recompute every inventory and keep the overlapping quick run separate."""
    cases = parse(cases_bytes)
    summary = parse(summary_bytes)
    exact_keys(cases, {"schema", "summary_sha256", "runs"})
    require(cases["schema"] == SCHEMA, "Unexpected case format.")
    require(
        cases["summary_sha256"] == digest(summary_bytes),
        "The execution records belong to a different summary.",
    )
    identity = None
    if "full" in summary:
        exact_keys(summary, {"scope", "version", "full"})
        claims = {"full": summary["full"]}
        modes = ("full",)
    else:
        key = "commit" if "commit" in summary else "archive_sha256"
        if key == "commit" and summary.get("schema") == "ri-verification-2":
            exact_keys(
                summary, {"schema", "scope", "runs", "commit", "run_id", "attempt"}
            )
            identity = workflow_identity(
                summary["commit"], summary["run_id"], summary["attempt"]
            )
        else:
            # Historical CI records have no workflow binding. They can only be recounted.
            exact_keys(summary, {"schema", "scope", "runs", key})
            require(
                summary["schema"] == "ri-verification-1", "Unexpected summary format."
            )
        modes = ("ci",) if key == "commit" else ("full", "quick")
        pattern = "[a-f0-9]{40}" if key == "commit" else "[a-f0-9]{64}"
        require(re.fullmatch(pattern, summary[key]), "Invalid source identifier.")
        claims = summary["runs"]
    if archive is not None:
        require(
            archive.is_file() and not archive.is_symlink(), "Expected a source ZIP."
        )
        # Keep the archive check usable on Macs whose system python3 predates
        # hashlib.file_digest. Never load the whole ZIP into memory.
        observed = hashlib.sha256()
        with archive.open("rb") as stream:
            while chunk := stream.read(1024 * 1024):
                observed.update(chunk)
        require(
            observed.hexdigest() == summary.get("archive_sha256"), "Source ZIP differs."
        )
    if commit is not None:
        require(commit == summary.get("commit"), "Git revision differs.")
    if run_id is not None or attempt is not None:
        require(
            identity is not None
            and run_id == identity["run_id"]
            and attempt == identity["attempt"],
            "Workflow run or attempt differs.",
        )
    if recovery is not None:
        require(identity is not None, "Recovery requires a workflow-bound CI summary.")
        match_recovery(recovery, identity)
    exact_keys(claims, modes)
    exact_keys(cases["runs"], modes)
    results = {mode: recount(cases["runs"][mode], claims[mode], mode) for mode in modes}
    if "quick" in results:
        require(
            cases["runs"]["quick"]["pytest"].keys()
            <= cases["runs"]["full"]["pytest"].keys(),
            "Quick cases are absent from the full run.",
        )
    return results


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cases", type=Path, help="Anonymous execution JSON")
    parser.add_argument("summary", type=Path, help="Corresponding verification JSON")
    source = parser.add_mutually_exclusive_group()
    source.add_argument("--archive", type=Path, help="Also compare the source ZIP")
    source.add_argument("--commit", help="Also compare a full CI revision")
    parser.add_argument(
        "--run-id", help="Expected workflow run ID, supplied with --attempt"
    )
    parser.add_argument(
        "--attempt", help="Expected workflow attempt, supplied with --run-id"
    )
    parser.add_argument(
        "--recovery",
        type=Path,
        help="Check the separate recovery receipt against the CI summary",
    )
    parser.add_argument(
        "--json", action="store_true", help="Print recounted totals as JSON"
    )
    args = parser.parse_args(argv)
    if (args.run_id is None) != (args.attempt is None):
        parser.error("Provide --run-id and --attempt together.")
    try:
        results = verify(
            read(args.cases),
            read(args.summary),
            archive=args.archive,
            commit=args.commit,
            run_id=args.run_id,
            attempt=args.attempt,
            recovery=read(args.recovery) if args.recovery else None,
        )
    except Mismatch as exc:
        print(f"INVALID · {exc}", file=sys.stderr)
        return 1
    except (OSError, ValueError, RecursionError, TypeError, KeyError):
        print("INVALID · Unreadable or malformed evidence.", file=sys.stderr)
        return 1
    if args.json:
        print(json.dumps(results, sort_keys=True))
    else:
        for mode, counts in results.items():
            details = ", ".join(
                f"{name} {suite['passed']:,}"
                for name, suite in counts["suites"].items()
            )
            unit = "execution" if counts["passed"] == 1 else "executions"
            print(f"VERIFIED · {mode} · {counts['passed']:,} {unit} · {details}")
            if "projects" in counts:
                print(" · ".join(f"{k} {v}" for k, v in counts["projects"].items()))
        if "quick" in results:
            print("Quick executions overlap the full run and are counted separately.")
        if args.archive:
            print("Source ZIP matches the recorded SHA-256.")
        if args.commit:
            print("CI revision matches the supplied commit.")
        if args.recovery:
            print("Recovery passed for the same commit, workflow run and attempt.")
        print("Checks consistency only. No proof of authorship or test execution.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
