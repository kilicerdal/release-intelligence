"""Compare untrusted parallel JUnit reports with a separately supplied plan."""

from collections import Counter
from copy import deepcopy
from typing import Annotated
from xml.etree import ElementTree as ET

from pydantic import Field, TypeAdapter, model_validator

from assurance.intake.evidence import (
    MAX_CASES,
    MAX_XML,
    Name,
    Strict,
    canonical,
    inventory,
)

Number = Annotated[int, Field(ge=1, le=1_000_000_000_000)]
Label = Annotated[str, Field(pattern=r"^[a-zA-Z0-9][a-zA-Z0-9._-]{0,63}$")]


class Execution(Strict):
    revision: str = Field(pattern=r"^([0-9a-f]{40}|[0-9a-f]{64})$")
    environment: Label
    workflow: Label
    run: Number
    attempt: Number


class Plan(Execution):
    shards: dict[
        Label, Annotated[list[Name], Field(min_length=1, max_length=MAX_CASES)]
    ] = Field(min_length=1, max_length=64)

    @model_validator(mode="after")
    def unique(self):
        cases = [test for group in self.shards.values() for test in group]
        if (
            len(set(cases)) != len(cases)
            or len(cases) > MAX_CASES
            or any(
                test.count("::") != 1
                or any(not k or k != k.strip() for k in test.split("::"))
                for test in cases
            )
        ):
            raise ValueError("Expected unique class::name IDs across the entire plan")
        return self


class Shard(Execution):
    shard: Label
    report: str = Field(min_length=1, max_length=MAX_XML)


SHARDS = TypeAdapter(Annotated[list[Shard], Field(max_length=128)])


def check(plan, actual):
    wanted = Plan.model_validate(plan)
    reports = SHARDS.validate_python(actual, strict=True)
    expected = {case: key for key, group in wanted.shards.items() for case in group}
    ids = Counter(row.shard for row in reports)
    issues = set()
    seen = Counter()
    for key in wanted.shards:
        if ids[key] == 0:
            issues.add(f"Missing shard {key}")
    for row in reports:
        key = row.shard
        if key not in wanted.shards:
            issues.add(f"Unknown shard {key}")
        if ids[key] > 1:
            issues.add(f"Repeated shard {key}")
        for field in Execution.model_fields:
            if getattr(row, field) != getattr(wanted, field):
                issues.add(f"Wrong {field} on {key}")
        try:
            observations = inventory(row.report)
        except ValueError:
            issues.add(f"Invalid or duplicated JUnit inventory on {key}")
            continue
        seen.update(observations.keys())
        for case, status in observations.items():
            if case not in expected:
                issues.add(f"Unexpected test on {key}")
            elif expected[case] != key:
                issues.add(f"Misassigned test on {key}")
            if seen[case] > 1:
                issues.add("Repeated test identity")
            if status != "passed":
                issues.add(f"Non-passing test on {key}")
    for case in expected.keys() - seen.keys():
        issues.add(f"Missing test on {expected[case]}")
    return {
        "decision": "BLOCK" if issues else "COMPLETE",
        "expected": len(expected),
        "observed": sum(seen.values()),
        "unique": len(seen),
        "issues": sorted(issues),
        "planDigest": canonical(wanted.model_dump()),
        "reportDigest": canonical(
            sorted([canonical(row.model_dump()) for row in reports])
        ),
    }


def sample():
    meta = {
        "revision": "6a" * 20,
        "environment": "linux-jdk21",
        "workflow": "loans",
        "run": 144,
        "attempt": 3,
    }
    plan = {**meta, "shards": {}}
    parts = []
    for label in ("loans", "deposits", "returns", "catalog"):
        tests = [
            f"{label}.Checks::{case}" for case in ("accepted", "rejected", "boundary")
        ]
        plan["shards"][label] = tests
        suite = ET.Element("testsuite", tests="3")
        for test in tests:
            cls, name = test.split("::")
            ET.SubElement(suite, "testcase", classname=cls, name=name)
        parts.append(
            {**meta, "shard": label, "report": ET.tostring(suite, encoding="unicode")}
        )
    return plan, parts


def examples():
    plan, rows = sample()

    def change(**updates):
        varied = deepcopy(rows)
        varied[-1].update(updates)
        return varied

    reports = {
        "Four green shards": rows,
        "Three of four": rows[:-1],
        "Duplicate delivery": rows[:-1] + [rows[0]],
        "Repeated tests": change(report=rows[0]["report"]),
        "Different revision": change(revision="d" * 40),
        "Different environment": change(environment="linux-jdk17"),
        "Mixed attempts": change(attempt=2),
        "Wrong run": change(run=145),
        "Skipped boundary": change(
            report=rows[-1]["report"].replace(
                'name="boundary" />', 'name="boundary"><skipped /></testcase>'
            )
        ),
    }
    return [{"name": name, **check(plan, parts)} for name, parts in reports.items()]
