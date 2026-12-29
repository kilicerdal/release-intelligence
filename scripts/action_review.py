"""Read a PR's base policy and local XML. Emit only typed, bounded outputs."""

import os
import re
import subprocess
import sys
from pathlib import Path

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from assurance.intake.evidence import (
    MAX_XML,
    Packet,
    assess,
    canonical,
)
from assurance.rollout.policy import decision
from scripts.action_session import claim, read_once
from scripts.action_suite import IncompleteBase, resolve
from scripts.pr_context import checkout


def relative(raw):
    if not re.fullmatch(r"[\w.-][\w ./@+-]{0,199}", raw) or any(
        part in ("", ".", "..") for part in raw.split("/")
    ):
        raise ValueError("Use a regular workspace-relative file")
    return raw


def review(env):
    change = checkout(env)
    with claim(env) as (path, created):
        outcome = env["RI_RUNNER_OUTCOME"]
        if outcome not in {"success", "failure", "cancelled", "skipped"}:
            raise ValueError("Expected the actual test step outcome")
        suite = resolve(change, relative(env["RI_POLICY"]), relative(env["RI_SUITE"]))
        policy, expected = suite.policy, suite.tests
        if (
            policy.repo != env["GITHUB_REPOSITORY"]
            or env["GITHUB_WORKFLOW_REF"].split("@", 1)[0]
            != policy.repo + "/" + policy.workflow
        ):
            raise ValueError("Unexpected repository or workflow")
        identity = {
            "base": change.base,
            "head": change.head,
            "tested": change.tested,
            "run": env["GITHUB_RUN_ID"],
            "attempt": env["GITHUB_RUN_ATTEMPT"],
            "runner": outcome,
            "policy_sha256": canonical(policy.model_dump()),
            "suite_sha256": canonical(sorted(expected)),
            "expected": len(expected),
            "transition": suite.transition,
            "plan_sha256": suite.plan_sha256,
        }
        try:
            xml, _ = read_once(path, MAX_XML, created)
            packet = Packet(
                policy=policy,
                changed=change.changed,
                revision=change.tested,
                report=xml.decode("utf-8"),
            )
            result = assess(packet)
        except (ValueError, OSError):
            return {
                **identity,
                "decision": "BLOCK",
                "blockers": 1 + int(outcome != "success"),
                "report": "unavailable",
            }
    missing = set(expected) - result["tests"].keys()
    unexpected = result["tests"].keys() - set(expected)
    incomplete = bool(missing or unexpected)
    blockers = len(result["hard"]) + incomplete + (outcome != "success")
    status = decision(
        bool(blockers),
        bool(result["risks"] or policy.dependencies),
        simulated=False,
    )
    return {
        **identity,
        "decision": status,
        "report": "incomplete" if incomplete else "complete",
        "absent_from_suite": len(missing),
        "unexpected": len(unexpected),
        "changed": len(change.changed),
        "mapped": len(result["rows"]),
        "checks": len(result["tests"]),
        "blockers": blockers,
        "unmapped": len(change.changed)
        - len({path for row in result["rows"] for path in row["affected"]}),
        "missing": len(
            {
                name
                for row in result["rows"]
                for name, state in row["states"].items()
                if state == "missing"
            }
        ),
        "report_sha256": result["reportDigest"],
    }


def main():
    try:
        result = review(os.environ)
        with Path(os.environ["GITHUB_OUTPUT"]).open("a") as stream:
            for key, value in result.items():
                print(f"{key}={value}", file=stream)
        with Path(os.environ["GITHUB_STEP_SUMMARY"]).open("a") as stream:
            print("## Release Intelligence · " + result["decision"], file=stream)
            print(
                "\nImported JUnit cannot authenticate execution or authorize deployment.\n",
                file=stream,
            )
            for key, value in result.items():
                print(f"- {key} · `{value}`", file=stream)
    except IncompleteBase:
        raise SystemExit(
            "Base inventory omits a mapped test. Reconcile the trusted policy and suite before retrying."
        ) from None
    except (KeyError, TypeError, OSError, ValueError, subprocess.SubprocessError):
        raise SystemExit(
            "Cannot validate the merge, base policy, suite transition, runner outcome or report session."
        ) from None
    if result["decision"] != "MAPPED CHECKS PASSED":
        raise SystemExit("Mapped evidence is blocked or requires review.")


if __name__ == "__main__":
    main()
