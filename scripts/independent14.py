"""Run an unrelated local catalog through ordinary pytest, Git and the public CLI."""

import argparse
import json
import os
import subprocess
import sys
import tempfile
from itertools import pairwise
from pathlib import Path

from assurance.intake.evidence import canonical, decode

ROOT = Path(__file__).resolve().parents[1]
FIXTURES = ROOT / "examples/catalog14"
BOUNDARY = "test_catalog::test_combining_acute"
LABELS = ("before", "candidate", "repair")


def require(ok, message):
    if not ok:
        raise ValueError(message)


def run():
    with tempfile.TemporaryDirectory(prefix="ri-exhibition-") as workspace:
        return _collect(Path(workspace))


def _collect(repo):
    # Use only a new, empty directory. Ignore inherited indexes, pytest options,
    # external plugins and user Git identities. No change reaches the caller's Git.
    require(
        not any(repo.iterdir()) and repo.resolve() != ROOT,
        "Expected an empty fixture directory",
    )
    env = {
        "PATH": os.environ.get("PATH", os.defpath),
        "HOME": str(repo),
        "GIT_CONFIG_NOSYSTEM": "1",
        "GIT_CONFIG_GLOBAL": os.devnull,
        "GIT_ALLOW_PROTOCOL": "",
        "GIT_AUTHOR_NAME": "Exhibition catalog",
        "GIT_COMMITTER_NAME": "Exhibition catalog",
        "GIT_AUTHOR_EMAIL": "exhibit@example.invalid",
        "GIT_COMMITTER_EMAIL": "exhibit@example.invalid",
        "GIT_AUTHOR_DATE": "2025-02-01T00:00:00Z",
        "GIT_COMMITTER_DATE": "2025-02-01T00:00:00Z",
        "PYTEST_DISABLE_PLUGIN_AUTOLOAD": "1",
        "PYTHONDONTWRITEBYTECODE": "1",
    }

    def execute(*command, expected=0):
        process = subprocess.run(
            command, cwd=repo, env=env, timeout=35, capture_output=True, check=False
        )
        require(
            process.returncode == expected,
            f"Unexpected exit {process.returncode} from {Path(command[0]).name}, expected {expected}",
        )
        return process.stdout

    def git(*args):
        return (
            execute("git", "-c", f"core.hooksPath={os.devnull}", *args).decode().strip()
        )

    def cli(*args, expected=0):
        return decode(execute("sh", str(ROOT / "ri"), *args, expected=expected))

    policy = decode((FIXTURES / "map.json").read_bytes())
    checks = policy["requirements"][0]["tests"]
    source = "catalog.py"
    suite = "test_catalog.py"
    git("init", "--quiet", "--template=", "--object-format=sha1")
    (repo / suite).write_bytes((FIXTURES / "checks.txt").read_bytes())
    commits, reports = {}, {}
    args = ["onboard", "--name", policy["repo"], "--include-patch"]
    for label in LABELS:
        (repo / source).write_bytes((FIXTURES / f"{label}.txt").read_bytes())
        git("add", "--", source, suite)
        git("commit", "--quiet", "-m", label)
        git("tag", label)
        commits[label] = git("rev-parse", "HEAD")
        # Generate each report in its own process. The same three assertions run
        # unchanged on all revisions before any review code sees the reports.
        report = repo / f"{label}.xml"
        execute(
            sys.executable,
            "-I",
            "-B",
            "-m",
            "pytest",
            "-q",
            "-p",
            "no:cacheprovider",
            "--rootdir=.",
            "--confcutdir=.",
            "--junitxml=" + report.name,
            suite,
            expected=int(label == "candidate"),
        )
        require(
            git("diff", "--name-only", "HEAD", "--") == "",
            "Uncommitted catalog changes",
        )
        reports[label] = report.read_text(encoding="utf-8")
        args.extend(["--ref", label, "--junit", label, report.name])
    require(
        git("diff", "--name-only", "before", "candidate", "--") == source
        and git("diff", "--name-only", "candidate", "repair", "--") == source,
        "The test suite or comparison changed",
    )
    snapshot = decode((repo / cli(*args)["output"]).read_bytes())
    require(len(snapshot["pairs"]) == 6, "Incomplete directional comparisons")
    actual = {r["name"]: r["tests"] for r in snapshot["revisions"]}
    expected = {
        label: {
            case: "failure" if case == BOUNDARY and label == "candidate" else "passed"
            for case in checks
        }
        for label in LABELS
    }
    require(actual == expected, "Unexpected test identity or catalog result")
    decisions = {}
    for left, right in pairwise(LABELS):
        base, head = commits[left], commits[right]
        version = "ri-review-2"
        packet = {
            "schema": version,
            "comparison": {
                "base": base,
                "head": head,
                "digest": canonical([version, policy["repo"], base, head, [source]]),
            },
            "revision": head,
            "changed": [source],
            "policy": policy,
            "report": reports[right],
        }
        path = repo / f"{right}.json"
        path.write_text(json.dumps(packet), encoding="utf-8")
        code = 1 if right == "candidate" else 3
        result = cli(
            "analyze",
            "--packet",
            path.name,
            "--base",
            base,
            "--head",
            head,
            "--enforce",
            expected=code,
        )
        require(
            result["comparison"]["checkedAgainstGit"]
            and result["exitCode"] == code
            and result["decision"]
            == ("BLOCK" if code == 1 else "MAPPED CHECKS PASSED"),
            "The imported review is inconsistent with the catalog comparison",
        )
        blamed = [name for finding in result["findings"] for name in finding["tests"]]
        require(
            blamed == ([BOUNDARY] if code == 1 else []), "Unexpected affected checks"
        )
        decisions[right] = {
            k: result[k]
            for k in ("decision", "exitCode", "comparison", "findings", "evidence")
        }
    return {"project": snapshot, "reviews": decisions, "policy": policy}


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument(
        "--output",
        type=Path,
        help="New directory for a browser snapshot, results and map",
    )
    args = cli.parse_args()
    data = run()
    if args.output:
        args.output.mkdir(mode=0o700, parents=True, exist_ok=False)
        for label, payload in data.items():
            with (args.output / f"{label}.json").open("x", encoding="utf-8") as stream:
                json.dump(payload, stream, sort_keys=True, indent=2)
                stream.write("\n")
    print(json.dumps(data["reviews"], indent=2))


if __name__ == "__main__":
    main()
