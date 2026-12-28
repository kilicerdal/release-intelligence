"""Turn fresh JUnit reports into one minimal packet understood by Evidence intake."""

import hashlib
import json
import os
import re
import subprocess
import tempfile
from pathlib import Path
from xml.etree import ElementTree as ET

from assurance.intake.evidence import MAX_CASES, MAX_XML, Packet, assess, inventory

from . import INTEGRATIONS, ROOT

TOOLS = ROOT / ".local/tools"
JAVA = INTEGRATIONS / "java"

# Names come from the two concrete engine reports, never from fuzzy suffix matching.
MAP = {
    "ri.BoundaryTest::boundary": ("PAY-19", "Reject the first excess cent"),
    "ri.RefundTest::conservation": ("PAY-21", "Conserve principal"),
    "ri.RefundTest::split": ("PAY-22", "Preserve acceptance under splitting"),
}
ALIASES = {
    "ri.BoundaryTest::boundary()": "ri.BoundaryTest::boundary",
    "RefundTest::conservation": "ri.RefundTest::conservation",
    "RefundTest::split": "ri.RefundTest::split",
}


def java_environment():
    env = os.environ.copy()
    jdk = TOOLS / "amazon-corretto-21.jdk/Contents/Home"
    if (jdk / "bin/javac").is_file():
        env["JAVA_HOME"] = str(jdk)
    env["PATH"] = os.pathsep.join(
        [
            str(TOOLS / "apache-maven-3.9.11/bin"),
            str(TOOLS / "gradle-8.14.3/bin"),
            str(Path(env["JAVA_HOME"]) / "bin") if env.get("JAVA_HOME") else os.defpath,
            env["PATH"],
        ]
    )
    env["GRADLE_USER_HOME"] = str(TOOLS / "gradle-cache")
    return env


def revision():
    combined = hashlib.sha256()
    for file in sorted((JAVA / "src").rglob("*.java")):
        combined.update(str(file.relative_to(JAVA)).encode() + b"\0")
        combined.update(hashlib.sha256(file.read_bytes()).digest())
    return combined.hexdigest()


def aggregate(folder: Path):
    """Drop logs, properties and personal paths. Reject collisions and count drift."""
    files = sorted(folder.glob("TEST-*.xml"))
    if not 1 <= len(files) <= MAX_CASES:
        raise ValueError("Expected a nonempty JUnit report directory")
    cases = {}
    for path in files:
        if path.is_symlink() or not path.is_file() or path.stat().st_size > MAX_XML:
            raise ValueError("Invalid or oversized JUnit input")
        for case, result in inventory(path.read_text(encoding="utf-8")).items():
            name = ALIASES.get(case, case)
            if name in cases:
                raise ValueError(f"Duplicate normalized case {name}")
            cases[name] = result
            if len(cases) > MAX_CASES:
                raise ValueError("Too many cases")
    suite = ET.Element("testsuite", name="payments", tests=str(len(cases)))
    for key, result in sorted(cases.items()):
        group, name = key.split("::")
        row = ET.SubElement(suite, "testcase", classname=group, name=name)
        if result != "passed":
            ET.SubElement(row, result)
    return ET.tostring(suite, encoding="unicode")


def begin(output: Path):
    """Record the source state before a native build and retire prior generated files."""
    output.mkdir(mode=0o700, parents=True, exist_ok=True)
    if output.is_symlink() or any(
        path.is_symlink() or not path.is_file() for path in output.iterdir()
    ):
        raise ValueError("Expected a regular evidence directory")
    marker = output / "pending"
    complete = output / "complete"
    if any(output.iterdir()) and not any(
        path.exists()
        and path.stat().st_size == 64
        and re.fullmatch("[a-f0-9]{64}", path.read_text())
        for path in (marker, complete)
    ):
        raise ValueError("Use a fresh directory for build evidence")
    if complete.exists():
        complete.replace(marker)
    marker.write_text(revision(), encoding="utf-8")
    for generated in ("junit.xml", "map.json", "packet.json"):
        old = output / generated
        if old.exists():
            old.replace(output / (generated + ".previous"))


def collect(folder: Path, output: Path, *, fresh=False):
    marker = output / "pending"
    if fresh:
        if (
            not marker.is_file()
            or marker.is_symlink()
            or marker.read_text() != revision()
            or any(
                path.stat().st_mtime_ns < marker.stat().st_mtime_ns
                for path in folder.glob("TEST-*.xml")
            )
        ):
            raise ValueError("Build reports predate the run or Java sources changed")
        report = folder / "TEST-ri.RefundTest.xml"
        if (
            not report.is_file()
            or report.is_symlink()
            or report.stat().st_size > MAX_XML
        ):
            raise ValueError("Missing or invalid property report")
        verify_draws(report)
    component = "src/main/java/ri/Refund.java"
    packet = Packet.model_validate(
        {
            "report": aggregate(folder),
            "changed": [component],
            "revision": revision(),
            "policy": {
                "repo": "example/payment-properties",
                "workflow": ".github/workflows/verification.yml",
                "dependencies": [],
                "requirements": [
                    {
                        "key": key,
                        "title": title,
                        "severity": "Critical",
                        "paths": [component],
                        "tests": [name],
                    }
                    for name, (key, title) in MAP.items()
                ],
            },
        }
    )
    review = assess(packet)
    if review["hard"] or review["risks"] or set(review["tests"]) != set(MAP):
        raise ValueError("Evidence cannot clear the mapped checks")
    output.mkdir(mode=0o700, parents=True, exist_ok=True)
    for name, body in (
        ("junit.xml", packet.report),
        ("map.json", packet.policy.model_dump_json(indent=2)),
        ("packet.json", packet.model_dump_json(indent=2)),
    ):
        with (output / name).open("x", encoding="utf-8") as stream:
            stream.write(body)
    if fresh:
        marker.replace(output / "complete")
    print(f"Evidence intake · {len(review['tests'])} checks · {review['reportDigest']}")


def verify_draws(report: Path):
    """Count actual jqwik checks and their seeds independently of the XML test totals."""
    content = report.read_text(encoding="utf-8")
    inventory(content)
    messages = "\n".join(
        node.text or "" for node in ET.fromstring(content).iter("system-out")
    )
    blocks = re.split(r"RefundTest:(\w+) =", messages)
    observed = []
    for name, block in zip(blocks[1::2], blocks[2::2], strict=True):
        values = re.findall(
            r"^(tries|checks|seed) = (\d+)\b", block, flags=re.MULTILINE
        )
        observed.append((name, values))
    expected = [
        ("conservation", [("tries", "2000"), ("checks", "2000"), ("seed", "7519")]),
        ("split", [("tries", "1000"), ("checks", "1000"), ("seed", "7522")]),
    ]
    if sorted(observed) != expected:
        raise ValueError("Incomplete jqwik execution or unexpected property seeds")


def run_build(engine: str):
    """Execute an isolated build. Never collect an earlier build's XML."""
    (ROOT / ".local").mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=ROOT / ".local") as scratch:
        folder = Path(scratch) / "out"
        if engine == "maven":
            cmd = [
                "mvn",
                "-B",
                "-ntp",
                "-f",
                str(JAVA / "pom.xml"),
                f"-Dmaven.repo.local={TOOLS / 'm2'}",
                f"-Dri.build={folder}",
                "test",
            ]
        elif engine == "gradle":
            cmd = [
                "gradle",
                "--no-daemon",
                "-p",
                str(JAVA),
                "--project-cache-dir",
                str(Path(scratch) / "cache"),
                f"-PriBuild={folder}",
                "test",
            ]
        else:
            raise ValueError("Expected maven or gradle")
        before = revision()
        subprocess.run(cmd, env=java_environment(), cwd=ROOT, check=True, timeout=240)
        data = (folder / "ri/packet.json").read_bytes()
        packet = Packet.model_validate_json(data)
        review = assess(packet)
        if (
            packet.revision != before
            or (folder / "ri/complete").read_text() != before
            or before != revision()
            or review["tests"] != dict.fromkeys(MAP, "passed")
            or review["hard"]
            or review["risks"]
            or packet.report != (folder / "ri/junit.xml").read_text()
            or packet.policy.model_dump()
            != json.loads((folder / "ri/map.json").read_bytes())
        ):
            raise RuntimeError("Incomplete or stale build evidence")
        return packet.model_dump()
