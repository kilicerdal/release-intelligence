"""Validate a trusted requirements map separately from untrusted JUnit data."""

import hashlib
import json
from typing import Annotated, ClassVar, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from .junit import MAX_CASES, MAX_XML, parse

MAX_FILES = 100
Key = Annotated[str, Field(pattern=r"^[A-Z]{2,12}-[0-9]{1,6}$")]
Name = Annotated[str, Field(min_length=1, max_length=200, pattern=r"^[^\p{C}<>]+$")]
Path = Annotated[str, Field(max_length=200, pattern=r"^[\w.-][\w ./@+-]*$")]
Identity = Annotated[str, Field(pattern=r"^[a-zA-Z0-9][a-zA-Z0-9._-]{1,39}$")]


def canonical(obj) -> str:
    data = json.dumps(obj, sort_keys=True, separators=(",", ":")).encode()
    return hashlib.sha256(data).hexdigest()


def decode(raw):
    def unique(pairs):
        result = dict(pairs)
        if len(result) != len(pairs):
            raise ValueError("Duplicate JSON field")
        return result

    try:
        return json.loads(raw, object_pairs_hook=unique)
    except (json.JSONDecodeError, RecursionError, UnicodeError):
        raise ValueError("Expected valid JSON") from None


def paths(values, allow_prefix=False):
    for path in values:
        parts = path.removesuffix("/") if allow_prefix else path
        if any(s in ("", ".", "..") or s != s.strip() for s in parts.split("/")):
            raise ValueError("Use relative paths with no empty or parent segments")
    if len(set(values)) != len(values):
        raise ValueError("Duplicate file path")
    return values


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)


class Rule(Strict):
    key: Key
    title: Name
    severity: Literal["Critical", "High", "Advisory"]
    paths: list[Path] = Field(min_length=1, max_length=25)
    tests: list[Name] = Field(min_length=1, max_length=MAX_CASES)

    @model_validator(mode="after")
    def check(self):
        paths(self.paths, True)
        if (
            len(set(self.tests)) != len(self.tests)
            or not self.title.strip()
            or any(
                test.count("::") != 1
                or any(not part or part != part.strip() for part in test.split("::"))
                for test in self.tests
            )
        ):
            raise ValueError(
                "Each requirement needs a title and unique class::name IDs"
            )
        return self

    def includes(self, path: str):
        return any(
            path.startswith(p) if p.endswith("/") else p == path for p in self.paths
        )


class Policy(Strict):
    max_links: ClassVar[int] = MAX_CASES
    repo: str = Field(
        pattern=r"^[a-zA-Z0-9_-]+/[a-zA-Z0-9_-][a-zA-Z0-9_.-]*$", max_length=150
    )
    workflow: str = Field(
        pattern=r"^\.github/workflows/[\w.-]+\.ya?ml$", max_length=150
    )
    dependencies: list[
        Annotated[
            str, Field(pattern=r"^[a-z][a-z0-9-]*@[A-Za-z0-9_.-]+$", max_length=75)
        ]
    ] = Field(max_length=10)
    requirements: list[Rule] = Field(min_length=1, max_length=50)

    @model_validator(mode="after")
    def check(self):
        if len({r.key for r in self.requirements}) != len(self.requirements):
            raise ValueError("Each requirement key must be unique")
        if len(set(self.dependencies)) != len(self.dependencies):
            raise ValueError("Repeated upstream dependency")
        if sum(len(r.tests) for r in self.requirements) > self.max_links:
            raise ValueError("Too many test links")
        return self


class Packet(Strict):
    policy: Policy
    changed: list[Path] = Field(min_length=1, max_length=MAX_FILES * 2)
    revision: str = Field(pattern=r"^[a-zA-Z0-9][a-zA-Z0-9._/-]{0,99}$")
    report: str = Field(min_length=1, max_length=MAX_XML)

    @field_validator("changed")
    @classmethod
    def validate_paths(cls, value):
        return paths(value)


def inventory(report: str, *, max_cases: int = MAX_CASES) -> dict[str, str]:
    """Keep only class, name and result. Ignore logs, properties and failure messages."""
    return parse(report, max_cases=max_cases)[1]


def assess(packet: Packet, *, github=None, max_cases: int = MAX_CASES) -> dict:
    policy = packet.policy
    tests = inventory(packet.report, max_cases=max_cases)
    unowned = [
        p for p in packet.changed if not any(r.includes(p) for r in policy.requirements)
    ]
    hard = [f"No mapping for {p}" for p in unowned]
    rows, risks, mapped = [], [], set()
    for rule in policy.requirements:
        affected = [p for p in packet.changed if rule.includes(p)]
        if not affected:
            continue
        mapped.update(rule.tests)
        states = {t: tests.get(t, "missing") for t in rule.tests}
        blocked = {s for s in states.values() if s != "passed"}
        status = "Passed"
        if blocked == {"skipped"} and rule.severity == "Advisory":
            status = "Risk"
            risks.append(rule.key)
        elif blocked:
            status = "Blocked"
            hard.append(f"{rule.key} has {', '.join(sorted(blocked))} evidence")
        rows.append(
            {
                **rule.model_dump(),
                "affected": affected,
                "states": states,
                "status": status,
            }
        )
    outside = [
        name
        for name, status in tests.items()
        if status != "passed" and name not in mapped
    ]
    if outside:
        hard.append(f"{len(outside)} non-passing check(s) outside the active map")
    if github and github["conclusion"] != "success":
        hard.append("The GitHub workflow was unsuccessful")
    return {
        "policy": policy.model_dump(),
        "mapDigest": canonical(policy.model_dump()),
        "changed": packet.changed,
        "revision": packet.revision,
        "reportDigest": hashlib.sha256(packet.report.encode()).hexdigest(),
        "tests": tests,
        "rows": rows,
        "hard": hard,
        "risks": risks,
        "github": github,
    }
