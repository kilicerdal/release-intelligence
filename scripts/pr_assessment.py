"""Evaluate our own changes against retained checks, including the eight launch PRs."""

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path
from xml.etree import ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
if not __package__:
    sys.path.insert(0, str(ROOT))

from assurance.intake.evidence import Packet, assess
from assurance.rollout.policy import decision
from scripts import check_executions as records
from scripts import compose_review
from scripts.pr_context import Comparison, checkout
from scripts.verification_contract import CI

# Use the regular intake policy. A trailing slash denotes a directory. Several
# obligations can apply to one file. The check labels refer to observed jobs or
# to individual cases whose anonymous IDs we can derive independently.
BASELINE_RULES = [
    (
        "IMAGE-1",
        "Start the Compose stack and verify the seed survives a restart",
        [
            ".dockerignore",
            "Dockerfile",
            "compose.yaml",
            "scripts/docker-demo.sh",
            "scripts/start.sh",
            "scripts/dashboard.py",
            "scripts/demo.sh",
            "scripts/pr_assessment.py",
            "scripts/compose_review.py",
            "scripts/check_compose.py",
        ],
        ["case::launcher", "runtime::image"],
    ),
    (
        "JAVA-1",
        "Run the Java suites and mutation controls",
        [
            "examples/java/",
            "integrations/java/",
            "assurance/suites/",
            "tests/test_suites.py",
        ],
        [
            "stage::java",
            "stage::java-mutations",
            "stage::suites-live",
            "case::partition",
        ],
    ),
    (
        "MCP-1",
        "Exercise scoped and denied bridge calls",
        ["requirements-mcp.txt", "assurance/lab/bridge.py", "scripts/check_bridge.py"],
        ["stage::mcp"],
    ),
    (
        "WEB-1",
        "Build and run the packaged tour in all three engines",
        [
            "app/",
            "demo/",
            "e2e/",
            "package.json",
            "package-lock.json",
            "next.config.mjs",
            "tsconfig.json",
            "playwright.config.ts",
            "playwright.browsers.config.ts",
            "postcss.config.mjs",
        ],
        ["stage::build", "stage::portable", "case::tour"],
    ),
    (
        "CI-1",
        "Validate CI artifact boundaries and review the deployment contract",
        [
            ".github/",
            "action.yml",
            "verify.sh",
            "scripts/ci_evidence.py",
            "scripts/verify.py",
        ],
        ["case::uploads", "case::publish"],
    ),
    (
        "DOC-1",
        "Verify distribution inputs and historical evidence",
        [
            "README.md",
            "docs/",
            "evaluation/",
            "showcase/",
            "SECURITY.md",
            "LICENSE",
            "CHANGELOG.md",
            "CONTRIBUTING.md",
            "AGENTS.md",
            ".gitattributes",
            ".gitignore",
        ],
        ["case::links", "stage::history"],
    ),
    (
        "CORE-1",
        "Exercise the review engine, evidence collection and restore",
        [
            "assurance/",
            "bank/",
            "tests/",
            "scripts/",
            "examples/",
            "integrations/",
            "ri",
            "schema.sql",
            "db.sh",
            "requirements.txt",
            "server.py",
            "worker.py",
            "collect.py",
            "artifacts.py",
            "analysis_engine.py",
            "github_import.py",
            "intelligence.py",
            "access.py",
            "analyst.py",
            "benchmark.py",
            "holdout.py",
            "local_model.py",
            "observations.py",
            "onboarding.py",
            "operations.py",
        ],
        [
            "stage::dependencies",
            "stage::restore",
            "stage::production-smoke",
            "case::unmapped",
        ],
    ),
    (
        "DATA-1",
        "Verify storage and recovery paths",
        ["recover.py", "telemetry.py", "schema.sql", "db.sh"],
        ["stage::restore", "stage::postgres"],
    ),
]
PYTHON_CASES = {
    "launcher": (
        "docker_demo",
        "test_demo_keeps_private_random_password_across_restarts",
    ),
    "partition": ("suites", "test_duplicates_and_swapped_cases_fail_with_equal_totals"),
    "uploads": (
        "ci_evidence",
        "test_no_other_successful_upload_can_expand_the_allowed_files",
    ),
    "publish": (
        "launch",
        "test_pages_is_manual_public_main_only_and_defaults_to_artifact_only",
    ),
    "links": ("package", "test_check_links_and_content"),
    "unmapped": ("intake", "test_unknown_file_blocks_and_prefix_match_is_bounded"),
}
# The published comparison predates this rule. Preserve it when replaying the
# original observations, even as the checks required of a new merge evolve.
IMAGE_INPUTS = ["package.json", "package-lock.json", "requirements.txt"]
RULES = [
    (key, title, paths + IMAGE_INPUTS if key == "IMAGE-1" else paths, checks)
    for key, title, paths, checks in BASELINE_RULES
]
IMAGE_PATHS = next(set(paths) for key, _, paths, _ in RULES if key == "IMAGE-1")


def observed(cases, stages, image):
    checks = {"stage::" + stage for stage in stages}
    for label, (module, name) in PYTHON_CASES.items():
        key = records.digest(
            records.canonical(["", "pytest", "tests.test_" + module, name])
        )
        if cases["pytest"].get(key) == "passed":
            checks.add("case::" + label)
    launch = "launch.spec.ts"
    key = records.digest(
        records.canonical(
            [
                "",
                launch,
                launch,
                "a nested Pages path serves the whole tour from one HTML document",
            ]
        )
    )
    if all(
        cases["playwright"][engine].get(key) == "passed"
        for engine in ("chromium", "firefox", "webkit")
    ):
        checks.add("case::tour")
    if image:
        checks.add("runtime::image")
    return checks


def evaluate(change, summary, cases, *, run_id, attempt, image=False, rules=RULES):
    result = records.verify(
        cases, summary, commit=change.tested, run_id=run_id, attempt=attempt
    )
    stages = records.parse(summary)["runs"]["ci"]["stages"]
    if change.tested != change.head and stages != sorted(CI):
        raise ValueError("Wrong stage inventory")
    signals = observed(records.parse(cases)["runs"]["ci"], stages, image)
    # This is an adapter for our existing intake engine. These signals are
    # never added to the execution count or represented as new test runs.
    root = ET.Element("testsuite", tests=str(len(signals)))
    for signal in sorted(signals):
        group, name = signal.split("::")
        ET.SubElement(root, "testcase", classname=group, name=name)
    packet = Packet(
        revision=change.tested,
        changed=change.changed,
        report=ET.tostring(root, encoding="unicode"),
        policy={
            "repo": "kilicerdal/release-intelligence",
            "workflow": ".github/workflows/evidence.yml",
            "dependencies": [],
            "requirements": [
                {
                    "key": key,
                    "title": title,
                    "severity": "Critical",
                    "paths": paths,
                    "tests": tests,
                }
                for key, title, paths, tests in rules
            ],
        },
    )
    assessment = assess(packet)
    status = decision(
        bool(assessment["hard"]), change.tested == change.head, simulated=False
    )
    return {
        "decision": status,
        "passed": result["ci"]["passed"],
        "rules": {r["key"]: r["status"] for r in assessment["rows"]},
        "unmapped": len(change.changed)
        - len({p for r in assessment["rows"] for p in r["affected"]}),
        "missing": sorted(
            {
                test
                for r in assessment["rows"]
                for test, state in r["states"].items()
                if state == "missing"
            }
        ),
    }


def archived():
    """Restore the original CI files from shared bytes, then verify each pair."""
    saved = records.parse((ROOT / "evaluation/self-review15.json").read_bytes())
    if saved["repository"] != "kilicerdal/release-intelligence" or [
        row["number"] for row in saved["proposals"]
    ] != list(range(1, 9)):
        raise ValueError("Unexpected archived proposal set")
    inventory = records.parse(
        (ROOT / "evaluation/launch/candidate-executions.json").read_bytes()
    )["runs"]["full"]
    for row in saved["proposals"]:
        change = Comparison(row["base"], row["head"], row["tested"], row["changed"])
        if change.head != change.tested or change.base == change.head:
            raise ValueError("Unexpected historical comparison")
        identity = records.workflow_identity(change.head, row["run_id"], row["attempt"])
        summary = records.canonical({**saved["summary"], **identity})
        cases = records.canonical(
            {
                "schema": records.SCHEMA,
                "summary_sha256": records.digest(summary),
                "runs": {"ci": inventory},
            }
        )
        if (
            records.digest(summary) != row["summary_sha256"]
            or records.digest(cases) != row["cases_sha256"]
        ):
            raise ValueError("Retained GitHub files differ")
        yield row, change, summary, cases


def replay(*, strict=False):
    """Replay the v15.0.0 policy by default for the original evidence center."""
    return {
        row["number"]: evaluate(
            change,
            summary,
            cases,
            run_id=row["run_id"],
            attempt=row["attempt"],
            rules=RULES if strict else BASELINE_RULES,
        )
        for row, change, summary, cases in archived()
    }


def comparison():
    """Apply both policies to identical evidence. Never infer an image failure."""
    proposals = []
    for row, change, summary, cases in archived():
        proposal = {
            "number": row["number"],
            "runId": row["run_id"],
            "head": change.head,
            "changed": change.changed,
        }
        for label, rules in (("before", BASELINE_RULES), ("after", RULES)):
            result = evaluate(
                change,
                summary,
                cases,
                run_id=row["run_id"],
                attempt=row["attempt"],
                rules=rules,
            )
            proposal[label] = {key: result[key] for key in ("decision", "missing")}
        proposals.append(proposal)
    return {
        "repository": "kilicerdal/release-intelligence",
        "baseline": "v15.0.0",
        "candidate": "dependency-aware",
        "imageInputs": IMAGE_INPUTS,
        "proposals": proposals,
    }


def merged(env):
    change = checkout(env)
    image = False
    runtime = None
    if IMAGE_PATHS.intersection(change.changed):
        try:
            compose_review.run()
        except compose_review.ComposeFailure as exc:
            runtime = f"Compose failed during {exc}."
        else:
            image = True
            runtime = "Compose passed startup, dashboard health and assessment persistence after restart."
    local = ROOT / ".local"
    result = evaluate(
        change,
        records.read(local / "public-summary.json"),
        records.read(local / "public-cases.json"),
        run_id=env["GITHUB_RUN_ID"],
        attempt=env["GITHUB_RUN_ATTEMPT"],
        image=image,
    )
    with Path(env["GITHUB_STEP_SUMMARY"]).open("a") as out:
        print("## Merge review · " + result["decision"] + "\n", file=out)
        print(
            f"Run {env['GITHUB_RUN_ID']} · attempt {env['GITHUB_RUN_ATTEMPT']}\n",
            file=out,
        )
        for label in ("base", "head", "tested"):
            print(f"- {label} · `{getattr(change, label)}`", file=out)
        print(
            f"\n{result['passed']:,} executions · {len(change.changed)} changes · {result['unmapped']} unmapped\n",
            file=out,
        )
        for key, status in result["rules"].items():
            print(f"- {key} · {status}", file=out)
        if runtime:
            print(f"- {runtime}", file=out)
        for signal in result["missing"]:
            print(f"- Missing · `{signal}`", file=out)
        print(
            "\nThis result covers the recorded merge commit only. It cannot approve deployment.",
            file=out,
        )
    if result["decision"] != "MAPPED CHECKS PASSED":
        raise ValueError("Incomplete merge evidence")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("merged", "replay", "strict", "compare"))
    mode = parser.parse_args().mode
    if mode == "compare":
        print(json.dumps(comparison(), indent=2))
    elif mode in ("replay", "strict"):
        for number, row in replay(strict=mode == "strict").items():
            print(
                f"#{number} · {row['decision']} · {row['passed']:,} head checks · {', '.join(row['rules'])} · missing {', '.join(row['missing']) or 'merge run'}"
            )
    else:
        try:
            merged(os.environ)
        except (ValueError, KeyError, TypeError, OSError, subprocess.SubprocessError):
            raise SystemExit(
                "Unable to confirm the exact merge result and mapped checks."
            ) from None


if __name__ == "__main__":
    main()
