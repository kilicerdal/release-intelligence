"""Validation specific to versioned browser exports. Legacy intake stays bounded."""

import re
from typing import Annotated, ClassVar, Literal

from pydantic import Field, model_validator

from assurance.intake.evidence import Name, Packet, Policy, Rule, Strict, canonical

MAX_RESULTS = 3_000
MAX_SELECTION = 6 * MAX_RESULTS
Commit = Annotated[str, Field(pattern=r"^([a-f0-9]{40}|[a-f0-9]{64})$")]


class Comparison(Strict):
    base: Commit
    head: Commit
    digest: str = Field(pattern=r"^[a-f0-9]{64}$")

    def verify_git(self, base, head, paths, recorded):
        if self.base != base:
            raise ValueError(
                "Base commit differs from the export. Create a new comparison."
            )
        if self.head != head:
            raise ValueError(
                "Head commit differs from the export. Create a new comparison."
            )
        if set(paths) != set(recorded):
            raise ValueError(
                "Changed paths differ from the export. Create a new comparison."
            )


class ProjectRule(Rule):
    severity: Literal["Critical"]
    tests: list[Name] = Field(min_length=1, max_length=MAX_SELECTION)


class ProjectPolicy(Policy):
    max_links: ClassVar[int] = MAX_SELECTION
    requirements: list[ProjectRule] = Field(min_length=1, max_length=1)
    dependencies: list[str] = Field(max_length=0)


class ProjectPacket(Packet):
    version: Literal["ri-review-2"] = Field(alias="schema")
    comparison: Comparison
    policy: ProjectPolicy

    @model_validator(mode="after")
    def check_scope(self):
        c = self.comparison
        if (
            c.base == c.head
            or len(c.base) != len(c.head)
            or self.revision != c.head
            or any(
                not re.fullmatch(r"[\w.-][\w ./@+-]*", path, re.ASCII)
                for path in self.changed
            )
            or not set(self.policy.requirements[0].paths).issubset(self.changed)
        ):
            raise ValueError("Expected distinct commits and an exact path mapping")
        # This is a consistency check on imported scope, not proof of provenance.
        if c.digest != canonical(
            [self.version, self.policy.repo, c.base, c.head, sorted(self.changed)]
        ):
            raise ValueError("Comparison digest differs from the exported scope")
        return self
