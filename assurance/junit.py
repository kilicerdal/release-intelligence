"""Sanitize Surefire XML and reconcile test identities with the assertion sidecar."""

import argparse
import json
import math
from datetime import datetime
from pathlib import Path
from typing import Literal
from xml.etree import ElementTree as ET

from pydantic import Field

from analysis_engine import ROOT, digest
from artifacts import sha, store_run
from assurance.intake.junit import outcome, validated_root
from assurance.proofs import Proof, Strict
from assurance.replay import encoded, rules


def current_suite():
    """Track the Java suite separately from changes to the service under test."""
    root = ROOT / "examples/java"
    paths = [
        root / "pom.xml",
        root / "project.json",
        *sorted((root / "src").rglob("*.java")),
    ]
    return sha(
        encoded({p.relative_to(root).as_posix(): sha(p.read_bytes()) for p in paths})
    )


class Configuration(Strict):
    version: Literal[1]
    project: str = Field(pattern=r"^[a-z][a-z0-9-]{1,39}$")
    repo: str
    number: int = Field(gt=0)
    title: str
    branch: str
    classname: str
    mapping: dict[str, str] = Field(min_length=1)
    requirements: list[str] = Field(min_length=1)


class Sidecar(Strict):
    version: Literal[1]
    revision: str
    suite_revision: str
    endpoint: Literal["/repaired/accounts"]
    ended: str
    proofs: list[Proof]


def read(path):
    if path.stat().st_size > 1_000_000:
        raise ValueError("Input too large")
    return path.read_text(encoding="utf8")


def unique(pairs):
    result = {}
    for k, v in pairs:
        if k in result:
            raise ValueError("Duplicate key in configuration or sidecar")
        result[k] = v
    return result


def prepare(config, xml, sidecar):
    spec = Configuration.model_validate(
        json.loads(read(config), object_pairs_hook=unique)
    )
    if spec.project in {"northstar", "recovery", "parcel"} or len(
        set(spec.mapping.values())
    ) != len(spec.mapping):
        raise ValueError("Reserved project or duplicate test identity")
    suite = validated_root(read(xml), max_bytes=1_000_000)
    if not {"tests", "failures", "errors", "skipped"} <= suite.attrib.keys():
        raise ValueError("Missing Surefire counters")
    if suite.tag != "testsuite" or suite.get("name") != spec.classname:
        raise ValueError("Expected configured Surefire suite")
    side = Sidecar.model_validate(json.loads(read(sidecar), object_pairs_hook=unique))
    if side.revision != digest() or not datetime.fromisoformat(side.ended).tzinfo:
        raise ValueError("Different revision or missing timezone")
    if (
        side.suite_revision != current_suite()
        or config.read_bytes() != (ROOT / "examples/java/project.json").read_bytes()
    ):
        raise ValueError("Java suite or configuration changed. Collect a fresh report.")
    proofs = {p.name: p for p in side.proofs}
    if len(proofs) != len(side.proofs):
        raise ValueError("Repeated proof")
    cases = suite.findall("testcase")
    if len(cases) != int(suite.attrib["tests"]) or len(
        {c.get("name") for c in cases}
    ) != len(cases):
        raise ValueError("Duplicate or truncated test inventory")
    unmapped = sorted({c.attrib["name"] for c in cases} - spec.mapping.keys())
    missing = sorted(spec.mapping.keys() - {c.attrib["name"] for c in cases})
    if missing or unmapped:
        raise ValueError(f"Unmapped {unmapped}, missing {missing}")
    safe = ET.Element(
        "testsuite",
        {
            k: suite.attrib[k]
            for k in ["name", "tests", "errors", "failures", "skipped"]
        },
    )
    tests = []
    issues = []
    for c in cases:
        name = spec.mapping[c.attrib["name"]]
        duration = float(c.attrib["time"])
        if (
            c.get("classname") != spec.classname
            or not math.isfinite(duration)
            or duration < 0
        ):
            raise ValueError("Malformed identity or duration")
        status = outcome(c)
        result = ET.SubElement(
            safe, "testcase", {k: c.attrib[k] for k in ("classname", "name", "time")}
        )
        if status != "passed":
            ET.SubElement(result, status)
        if status in {"skipped", "error"}:
            issues.append(f"{name} was {status}")
            tests.append(
                {
                    "name": name,
                    "group": "API",
                    "duration": duration,
                    "status": status,
                    "artifacts": ["api.xml"],
                    "raw": status,
                    "requirement": None,
                }
            )
            proofs.pop(name, None)
            continue
        proof = proofs.pop(name, None)
        prefix = f"RI-PROOF {side.revision} {side.suite_revision} "
        lines = [
            line
            for node in c.findall("system-out")
            for line in (node.text or "").splitlines()
            if line.startswith("RI-PROOF ")
        ]
        if (
            not proof
            or len(lines) != 1
            or not lines[0].startswith(prefix)
            or Proof.model_validate_json(lines[0][len(prefix) :]) != proof
        ):
            raise ValueError(f"Missing or conflicting assertion evidence for {name}")
        test = proof.result(duration=duration)
        if status != test["status"]:
            raise ValueError("Assertions disagree with JUnit")
        test["artifacts"].append("api.xml")
        tests.append(test)
    if proofs:
        raise ValueError("Unmatched proof")
    req = [
        r
        for r in rules(scope=spec.mapping.values())
        if r[0] in spec.requirements and r[0].startswith("SET-")
    ]
    if len(req) != len(spec.requirements) or any(
        t["requirement"] and t["requirement"] not in spec.requirements for t in tests
    ):
        raise ValueError("Unknown or unmapped requirement")
    provenance = {
        "component": "bank/settlement.py",
        "implementation": "bank/repaired.py",
        "endpoint": side.endpoint,
        "suite_revision": side.suite_revision,
        "configuration": "examples/java/project.json",
        "configuration_revision": sha(config.read_bytes()),
    }
    files = {
        "provenance.json": encoded(provenance),
        "api.xml": ET.tostring(safe),
        "assertions.json": encoded(side.model_dump()),
        "requirements.json": encoded(spec.model_dump()),
    }
    data = {
        "custom": spec.model_dump(),
        "revision": side.revision,
        "ended": side.ended,
        "file": provenance["component"],
        "provenance": provenance,
        "diff": [
            "REST Assured verification of the corrected provider",
            f"Component · {provenance['component']}",
            f"Tested · {side.endpoint} · {provenance['implementation']}",
            f"Suite · {side.suite_revision}",
            f"Configuration · {provenance['configuration']} · {provenance['configuration_revision']}",
            "Test scope only · " + spec.classname,
        ],
        "requirements": req,
        "tests": tests,
        "complete": not issues,
        "issues": issues,
        "assurance": True,
        "collector": "surefire-1",
    }
    return data, files, spec.project


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("config", "xml", "sidecar"):
        parser.add_argument(name, type=Path)
    parser.add_argument("--save", action="store_true")
    args = parser.parse_args()
    try:
        data, files, project = prepare(args.config, args.xml, args.sidecar)
        print(
            project,
            [
                (t["name"], t["status"], t.get("supported", False))
                for t in data["tests"]
            ],
        )
        if args.save:
            print(
                "Stored run",
                store_run(data, files, project, sha(files["assertions.json"]))[0],
            )
    except (ValueError, OSError, KeyError) as exc:
        parser.error(str(exc))
