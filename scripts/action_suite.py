"""Authorize one inventory edit from the reviewed base of a two-parent merge."""

from dataclasses import dataclass
from typing import Literal

from assurance.intake.evidence import (
    Key,
    Name,
    Path,
    Policy,
    Rule,
    Strict,
    canonical,
    decode,
    paths,
)
from scripts.pr_context import git


class IncompleteBase(ValueError):
    """The base cannot supply a complete set of trusted case identities."""


def document(revision, name):
    paths([name])
    key = revision + ":" + name
    entry = git("ls-tree", "-z", revision, "--", ":(literal)" + name)
    if not entry.startswith(b"100644 blob ") or entry.count(b"\0") != 1:
        raise ValueError("Expected a regular, non-executable JSON input")
    if not 0 < int(git("cat-file", "-s", key)) <= 128_000:
        raise ValueError("Unexpected input length")
    return decode(git("cat-file", "blob", key))


def inventory(ids):
    # Share the intake grammar, uniqueness and size limit with mapped checks.
    cases = Rule(
        key="SUITE-1",
        title="Expected test inventory",
        paths=["inventory.json"],
        severity="Critical",
        tests=ids,
    ).tests
    if any(":::" in item for item in cases):
        raise ValueError("Ambiguous test identity")
    return cases


class Plan(Strict):
    operation: Literal["add", "rename", "retire"]
    test: Name
    source: Path
    reason: Name
    requirement: Key | None = None
    replacement: Name | None = None

    def project(self, policy, tests):
        """Derive every permitted change. Preserve all other rule fields."""
        paths([self.source])
        if not self.reason.strip() or not any(
            rule.includes(self.source) for rule in policy.requirements
        ):
            raise ValueError("A mapped source and reason are required")
        if (self.operation == "add") != (self.requirement is not None) or (
            self.operation == "rename"
        ) != (self.replacement is not None):
            raise ValueError("Unexpected plan fields")
        if self.operation == "add":
            if self.test in tests:
                raise ValueError("Addition requires a new ID")
        elif self.test not in tests or self.replacement in tests:
            raise ValueError("Unknown source ID or duplicate destination")
        if self.operation == "add" and self.requirement not in {
            rule.key for rule in policy.requirements
        }:
            raise ValueError("Unknown requirement")

        def edit(items, add):
            if self.operation == "add":
                return [*items, self.test] if add else items
            if self.operation == "rename":
                return [
                    self.replacement if item == self.test else item for item in items
                ]
            return [item for item in items if item != self.test]

        updated = policy.model_dump()
        for rule in updated["requirements"]:
            rule["tests"] = edit(rule["tests"], rule["key"] == self.requirement)
        # Revalidate both the inventory and the map. Retiring the last check
        # on any requirement, even a different requirement, is forbidden.
        return Policy.model_validate(updated), inventory(edit(tests, True))


@dataclass(frozen=True)
class Suite:
    policy: Policy
    tests: list[str]
    transition: str = "stable"
    plan_sha256: str = ""


def resolve(change, policy_name, suite_name, load=document):
    """Reject self-approval, stale plans, mixed changes and policy drift."""
    policy = Policy.model_validate(load(change.base, policy_name))
    raw = load(change.base, suite_name)
    if isinstance(raw, dict):
        if set(raw) != {"tests", "plan"}:
            raise ValueError("Malformed reviewed inventory")
        tests, plan = inventory(raw["tests"]), Plan.model_validate(raw["plan"])
    else:
        tests, plan = inventory(raw), None
    # Even an unrelated PR must use a coherent base. A proposal cannot
    # supply a missing ID by changing its own inventory or filing a plan.
    known = set(tests)
    if any(not known.issuperset(rule.tests) for rule in policy.requirements):
        raise IncompleteBase()
    metadata = {policy_name, suite_name, policy.workflow}
    changed = set(change.changed)
    if len(metadata) != 3:
        raise ValueError("Expected distinct workflow, map and suite inputs")
    if not changed.intersection({policy_name, suite_name}):
        return Suite(policy, tests)
    proposal = load(change.tested, suite_name)
    if plan is None:
        # An isolated proposal can describe a future change but can never
        # grant itself permission to use new IDs in this merge.
        if (
            changed != {suite_name}
            or not isinstance(proposal, dict)
            or set(proposal) != {"tests", "plan"}
            or proposal["tests"] != tests
        ):
            raise ValueError("Missing base authorization")
        plan = Plan.model_validate(proposal["plan"])
        if plan.source in metadata:
            raise ValueError("Separate test source required")
        plan.project(policy, tests)
        return Suite(policy, tests, "plan-" + plan.operation, canonical(proposal))
    if changed == {suite_name} and proposal == tests:
        return Suite(policy, tests, "cancel-" + plan.operation, canonical(raw))
    derived, target = plan.project(policy, tests)
    allowed = {plan.source, suite_name}
    if derived != policy:
        allowed.add(policy_name)
    if (
        plan.source in metadata
        or changed != allowed
        or proposal != target
        or Policy.model_validate(load(change.tested, policy_name)) != derived
    ):
        raise ValueError("Proposed edits differ from the reviewed plan")
    return Suite(derived, target, "apply-" + plan.operation, canonical(raw))
