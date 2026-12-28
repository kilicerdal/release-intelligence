"""Read a PR's base policy and local XML. Emit only typed, bounded outputs."""

import os
import re
import subprocess
import sys
from pathlib import Path

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from assurance.intake.evidence import MAX_XML, Packet, assess, decode
from assurance.rollout.policy import decision
from scripts.pr_context import checkout, git


def relative(raw):
    if not re.fullmatch(r"[\w.-][\w ./@+-]{0,199}", raw) or any(
        part in ("", ".", "..") for part in raw.split("/")
    ):
        raise ValueError("Use a regular workspace-relative file")
    return raw


def review(env):
    change = checkout(env)
    at_base = change.base + ":" + relative(env["RI_POLICY"])
    if not 0 < int(git("cat-file", "-s", at_base)) <= 128_000:
        raise ValueError("Unexpected policy length")
    policy = decode(git("cat-file", "blob", at_base))
    xml = Path.cwd() / relative(env["RI_JUNIT"])
    if xml.resolve() != xml or not xml.is_file():
        raise ValueError("Expected a regular report in the checkout")
    with xml.open("rb") as stream:
        report = stream.read(MAX_XML + 1)
    if len(report) > MAX_XML:
        raise ValueError("Unexpected report length")
    packet = Packet(
        policy=policy,
        changed=change.changed,
        revision=change.tested,
        report=report.decode("utf-8"),
    )
    if (
        packet.policy.repo != env["GITHUB_REPOSITORY"]
        or env["GITHUB_WORKFLOW_REF"].split("@", 1)[0]
        != packet.policy.repo + "/" + packet.policy.workflow
    ):
        raise ValueError("Unexpected repository or workflow")
    result = assess(packet)
    status = decision(
        bool(result["hard"]),
        bool(result["risks"] or packet.policy.dependencies),
        simulated=False,
    )
    return {
        "decision": status,
        "base": change.base,
        "head": change.head,
        "tested": change.tested,
        "changed": len(change.changed),
        "mapped": len(result["rows"]),
        "checks": len(result["tests"]),
        "blockers": len(result["hard"]),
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
        "policy_sha256": result["mapDigest"],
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
    except (KeyError, TypeError, OSError, ValueError, subprocess.SubprocessError):
        raise SystemExit(
            "Cannot validate merge identity, base policy or JUnit report."
        ) from None
    if result["decision"] != "MAPPED CHECKS PASSED":
        raise SystemExit("Mapped evidence is blocked or requires review.")


if __name__ == "__main__":
    main()
