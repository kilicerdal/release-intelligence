"""Diagnose weak assertions and duplicates without deleting any tests."""

from collections import defaultdict
from typing import Annotated, Literal

from pydantic import Field, TypeAdapter, model_validator

from assurance.intake.evidence import Name, Strict

from .cases import FAULTS, LANGUAGES, outcomes, probes
from .native import assertion_line


class Observation(Strict):
    """Each record represents matched executions on a control and its faults."""

    name: Name
    language: Literal["pytest", "Playwright", "REST Assured"]
    operation: Name
    assertions: list[Name] = Field(max_length=50)
    repaired: bool
    against: list[Name] = Field(min_length=1, max_length=100)
    caught: list[Name] = Field(max_length=100)

    @model_validator(mode="after")
    def validate_row(self):
        if (
            not self.repaired
            or not set(self.caught) <= set(self.against)
            or (self.caught and not self.assertions)
            or any(
                len(set(values)) != len(values)
                for values in (self.caught, self.against, self.assertions)
            )
        ):
            raise ValueError(
                "Require a passing repair and unique, observed assertions and faults"
            )
        return self


OBSERVATIONS = TypeAdapter(
    Annotated[list[Observation], Field(min_length=1, max_length=500)]
)


def assess(raw):
    tests = OBSERVATIONS.validate_python(raw, strict=True)
    if len({r.name for r in tests}) != len(tests):
        raise ValueError("Duplicate measurement name")
    weak = []
    duplicates = {}
    equivalents = defaultdict(list)
    kept = []
    # Require the same operation, language and control panel. Equal fault counts
    # alone do not mean that assertions or transport paths can be substituted.
    for row in tests:
        signature = (
            row.operation,
            tuple(sorted(row.assertions)),
            tuple(sorted(row.against)),
            tuple(sorted(row.caught)),
        )
        existing = next(
            (
                other
                for other in equivalents[signature]
                if row.language == other.language
            ),
            None,
        )
        equivalents[signature].append(row)
        if not row.caught:
            weak.append(row.name)
        if existing:
            duplicates[row.name] = existing.name
        elif not row.caught and any(
            other.language == row.language
            and other.operation == row.operation
            and set(row.assertions) < set(other.assertions)
            and set(row.against) <= set(other.against)
            and other.caught
            for other in tests
        ):
            continue
        else:
            kept.append(row)

    def detected(items):
        return {(t.language, t.operation, fault) for t in items for fault in t.caught}

    if detected(kept) != detected(tests):
        raise ValueError("Proposed consolidation loses demonstrated detection")
    available = {fault for row in tests for fault in row.against}
    found = {fault for row in kept for fault in row.caught}
    return {
        "tested": len(tests),
        "recommended": len(kept),
        "keep": [row.name for row in kept],
        "weak": weak,
        "redundant": list(duplicates),
        "coveredBy": duplicates,
        "equivalentAcrossLanguages": [
            [row.name for row in group]
            for group in equivalents.values()
            if len({row.language for row in group}) > 1
        ],
        "detected": len(found),
        "missed": len(available - found),
        "survivors": sorted(available - found),
    }


def summarize(receipts):
    keys = probes()
    if set(receipts) != set(LANGUAGES):
        raise ValueError("Missing native framework")
    cases = outcomes()
    rows = []
    for language in LANGUAGES:
        items = receipts[language]
        required = [
            {
                "id": item.name,
                "result": item.assertion or "passed",
                "line": assertion_line(item, language),
            }
            for item in keys
        ]
        if items != required:
            raise ValueError(
                f"{language} execution record differs from matched controls"
            )
        for i in range(0, len(keys), 2):
            probe = keys[i]
            fault = FAULTS[probe.key][0]
            rows.append(
                {
                    "name": f"{language}/{probe.key}/{probe.variant}",
                    "language": language,
                    "operation": probe.key,
                    "assertions": list(probe.fields),
                    "repaired": items[i + 1]["result"] == "passed",
                    "against": [fault],
                    "caught": [fault] if items[i]["result"] != "passed" else [],
                }
            )
    generated = [row for row in rows if row["name"].endswith("/full")]
    return {
        "languages": list(LANGUAGES),
        "cases": [
            {
                "key": key,
                **data,
                "repaired": all(
                    r["repaired"] for r in generated if r["operation"] == key
                ),
                "detected": all(
                    r["caught"] for r in generated if r["operation"] == key
                ),
            }
            for key, data in cases.items()
        ],
        "executions": len(generated) * 2,
        "detected": sum(bool(r["caught"]) for r in generated),
        "repaired": sum(r["repaired"] for r in generated),
        "maintenanceExecutions": (len(rows) - len(generated)) * 2,
    }, rows
