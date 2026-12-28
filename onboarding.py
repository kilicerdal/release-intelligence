"""A narrow configuration-only adapter for a team's one-component pytest suite."""

import argparse
import difflib
import math
import re
from datetime import UTC, datetime
from pathlib import Path
from typing import Literal
from xml.etree import ElementTree as ET

from pydantic import BaseModel, ConfigDict, Field

from artifacts import sha, store_run
from assurance.intake.junit import outcome, validated_root


class Rule(BaseModel):
    model_config = ConfigDict(extra="forbid")
    key: str = Field(pattern=r"^[A-Z]+-[0-9]+$")
    title: str
    severity: Literal["Critical", "High", "Medium"]
    rule: str
    tests: list[str]


class Project(BaseModel):
    model_config = ConfigDict(extra="forbid")
    project: str = Field(pattern=r"^[a-z][a-z0-9-]{1,39}$")
    repo: str
    number: int = Field(gt=0)
    title: str
    branch: str
    component: str
    journey: str
    route: str = Field(pattern=r"^(GET|POST|PUT|DELETE|PATCH) /[^? ]+$")
    classname: str
    requirements: list[Rule] = Field(min_length=1)


def scrub(raw):
    raw = re.sub(
        r"(?i)(authorization|password|api[_-]?key|token)([ :=]+)(?:bearer )?[^\s\"'<>]+",
        r"\1\2[redacted]",
        raw,
    )
    return re.sub(r"[\w.+-]+@[\w.-]+\.[\w-]+", "[email]", raw)


def requirements(config):
    return [
        [
            r.key,
            r.title,
            r.severity,
            r.rule,
            config.component,
            config.journey,
            config.route,
            r.tests,
        ]
        for r in config.requirements
    ]


def prepare(path, report):
    directory = path.parent
    config = Project.model_validate_json(path.read_bytes())
    if config.project in {"northstar", "recovery", "java-payments"} or len(
        {r.key for r in config.requirements}
    ) != len(config.requirements):
        raise ValueError("Reserved project or repeated behavior")
    before = (directory / "before.txt").read_text().splitlines()
    after = (directory / Path(config.component).name).read_text().splitlines()
    diff = list(
        difflib.unified_diff(
            before, after, config.component, config.component, lineterm=""
        )
    )
    if not diff:
        raise ValueError("No component change")
    # This reader accepts up to a million Unicode characters, not a million bytes.
    with report.open(encoding="utf-8") as source:
        raw = source.read(1_000_001)
    if len(raw) > 1_000_000:
        raise ValueError("Unexpected XML size")
    root = validated_root(raw, max_bytes=4_000_000)
    suite = root.findall("testsuite")
    if (
        len(suite) != 1
        or not {"tests", "failures", "errors", "skipped"} <= suite[0].attrib.keys()
    ):
        raise ValueError("Expected a single pytest suite")
    tests = []
    for case in suite[0].findall("testcase"):
        if case.get("classname") != config.classname or not re.fullmatch(
            r"[\w\[\]-]+", case.attrib["name"]
        ):
            raise ValueError("Unexpected test identity")
        routes = [
            p.get("value")
            for p in case.findall("properties/property")
            if p.get("name") == "route"
        ]
        if routes != [config.route]:
            raise ValueError("Route mismatch")
        if any(node.tag in {"system-out", "system-err"} for node in case):
            raise ValueError("Unexpected Parcel output")
        duration = float(case.attrib["time"])
        if not math.isfinite(duration) or duration < 0:
            raise ValueError("Bad duration")
        tests.append(
            {
                "name": case.attrib["name"],
                "group": "API",
                "duration": duration,
                "status": outcome(case),
                "raw": scrub(ET.tostring(case, encoding="unicode")),
                "artifacts": ["api.xml"],
            }
        )
    if (
        not tests
        or len({t["name"] for t in tests}) != len(tests)
        or int(suite[0].attrib["tests"]) != len(tests)
    ):
        raise ValueError("Empty, truncated or ambiguous inventory")
    files = {
        "requirements.json": path.read_bytes(),
        "component.diff": scrub("\n".join(diff)).encode(),
        "api.xml": scrub(raw).encode(),
    }
    stamp = datetime.fromisoformat(suite[0].attrib["timestamp"])
    if stamp.tzinfo is None:
        raise ValueError("Expected offset-aware fixture time")
    data = {
        "custom": config.model_dump(exclude={"requirements"}),
        "revision": sha(files["component.diff"] + files["requirements.json"]),
        "ended": stamp.astimezone(UTC).isoformat(),
        "file": config.component,
        "diff": files["component.diff"].decode().splitlines(),
        "requirements": requirements(config),
        "tests": tests,
        "patch": "component.diff",
        "complete": all(t["status"] in ("passed", "failure") for t in tests),
    }
    return data, files, config.project


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("project", type=Path)
    parser.add_argument("junit", type=Path)
    parser.add_argument("delivery")
    args = parser.parse_args()
    print(
        "Imported run", store_run(*prepare(args.project, args.junit), args.delivery)[0]
    )
