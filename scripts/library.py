"""Run an unrelated Maven project against two revisions in a disposable repository."""

import argparse
import json
import os
import shutil
import subprocess
import tempfile
from pathlib import Path
from xml.etree import ElementTree as ET

from assurance.intake.evidence import Packet, decode, inventory
from assurance.interop.build import TOOLS, java_environment

ROOT = Path(__file__).resolve().parents[1]
EXAMPLE = ROOT / "examples/library"
SOURCE = Path("src/main/java/library/Loan.java")
BOUNDARY = "library.LoanTest::dueDayIsInclusive"


def packet(policy, xml, revision, paths):
    """Retain the test identities and outcomes, dropping machine properties and logs."""
    results = inventory(xml)
    suite = ET.Element("testsuite", name="circulation", tests=str(len(results)))
    for case, status in sorted(results.items()):
        group, name = case.split("::")
        test = ET.SubElement(suite, "testcase", classname=group, name=name)
        if status != "passed":
            ET.SubElement(test, status)
    return Packet.model_validate(
        {
            "policy": policy,
            "changed": paths,
            "revision": revision,
            "report": ET.tostring(suite, encoding="unicode"),
        }
    )


def execute(work, offline):
    # Do not inherit an index, object store, hooks, credentials or user identity.
    env = {k: v for k, v in java_environment().items() if not k.startswith("GIT_")}
    env.update(
        GIT_CONFIG_GLOBAL=os.devnull,
        GIT_CONFIG_NOSYSTEM="1",
        GIT_AUTHOR_DATE="2025-01-01T00:00:00Z",
        GIT_COMMITTER_DATE="2025-01-01T00:00:00Z",
    )

    def git(*args):
        return subprocess.run(
            [
                "git",
                "-c",
                "core.hooksPath=" + os.devnull,
                "-c",
                "user.name=Library fixture",
                "-c",
                "user.email=fixture@example.invalid",
                *args,
            ],
            check=True,
            capture_output=True,
            text=True,
            cwd=work,
            env=env,
            timeout=20,
        ).stdout.strip()

    git("init", "--quiet", "--template=")
    shutil.copytree(EXAMPLE / "src", work / "src")
    shutil.copyfile(EXAMPLE / "pom.xml", work / "pom.xml")
    policy = decode((EXAMPLE / "policy.json").read_text())
    runs = {}
    for label, source in [
        ("baseline", EXAMPLE / "versions/baseline.java.txt"),
        ("defective", EXAMPLE / "versions/defective.java.txt"),
        ("repair", EXAMPLE / SOURCE),
    ]:
        shutil.copyfile(source, work / SOURCE)
        git("add", "--", "pom.xml", "src")
        git("commit", "--quiet", "-m", label)
        head = git("rev-parse", "HEAD")
        if label == "baseline":
            base = head
            continue
        paths = git("diff", "--name-only", base, head, "--").splitlines()
        if paths != [str(SOURCE)]:
            raise ValueError("Unexpected library diff")
        build = subprocess.run(
            [
                "mvn",
                "-B",
                "-ntp",
                *(["-o"] if offline else []),
                f"-Dmaven.repo.local={TOOLS / 'm2'}",
                "test",
            ],
            cwd=work,
            env=env,
            timeout=150,
            check=False,
            capture_output=True,
            text=True,
        )
        target = work / "target"
        reports = list((target / "surefire-reports").glob("TEST-*.xml"))
        if len(reports) != 1:
            raise ValueError(
                "Expected a fresh library test report. Check the Maven cache and JDK."
            )
        # Archive this build outside target so Maven must recompile the second revision.
        data = packet(policy, reports[0].read_text(), head, paths)
        target.rename(work / ("build-" + label))
        actual = inventory(data.report)
        defective = label == "defective"
        expected = {
            key: "failure" if defective and key == BOUNDARY else "passed"
            for key in policy["requirements"][0]["tests"]
        }
        if actual != expected or build.returncode != int(defective):
            raise ValueError(f"Unexpected Maven result for {label}")
        path = work / (label + ".json")
        path.write_text(data.model_dump_json(indent=2))
        run = subprocess.run(
            [
                str(ROOT / "ri"),
                "annotate",
                "--packet",
                str(path),
                "--base",
                base,
                "--head",
                head,
                "--enforce",
            ],
            cwd=work,
            env=env,
            capture_output=True,
            text=True,
            timeout=20,
            check=False,
        )
        verdict = decode(run.stdout)
        expected_code = 1 if defective else 3
        expected_findings = [BOUNDARY] if defective else []
        annotation = decode((work / ".local/ri-review.json").read_text())
        if (
            verdict["revision"] != head
            or verdict["exitCode"] != expected_code
            or run.returncode != expected_code
            or verdict["decision"] != ("BLOCK" if defective else "MAPPED CHECKS PASSED")
            or annotation != {k: v for k, v in verdict.items() if k != "output"}
            or [test for finding in verdict["findings"] for test in finding["tests"]]
            != expected_findings
        ):
            raise ValueError(f"Unexpected gate for {label}")
        if defective and (
            len(verdict["findings"]) != 1
            or verdict["findings"][0]["path"] != str(SOURCE)
            or verdict["findings"][0]["line"] != 7
        ):
            raise ValueError("The failing boundary must map to the changed line")
        runs[label] = {
            "packet": data.model_dump(),
            "decision": annotation,
            "mavenExit": build.returncode,
        }
    return runs


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--offline", action="store_true", help="Use only cached Maven dependencies"
    )
    parser.add_argument(
        "--save",
        action="store_true",
        help="Retain sanitized packets and findings in a fresh local directory",
    )
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix="circulation-") as directory:
        runs = execute(Path(directory), args.offline)
    if args.save:
        (ROOT / ".local").mkdir(exist_ok=True)
        path = Path(tempfile.mkdtemp(prefix="loans-", dir=ROOT / ".local"))
        for label, run in runs.items():
            for key in ("packet", "decision"):
                (path / f"{label}-{key}.json").write_text(
                    json.dumps(run[key], indent=2) + "\n"
                )
        print(f"Saved {path.relative_to(ROOT)}")
    for label, run in runs.items():
        result = run["decision"]
        print(
            f"{label} · Maven {run['mavenExit']} · {result['decision']} · gate {result['exitCode']}"
        )


if __name__ == "__main__":
    main()
