"""Shared format for paired fault and repair observations."""

from typing import Any, TypedDict


class Check(TypedDict):
    id: str
    title: str
    finding: str
    control: str
    detected: bool
    repaired: bool
    evidence: dict[str, Any]


def check(
    key: str,
    title: str,
    finding: str,
    control: str,
    detected: bool,
    repaired: bool,
    **evidence: Any,
) -> Check:
    return {
        "id": key,
        "title": title,
        "finding": finding,
        "control": control,
        "detected": detected,
        "repaired": repaired,
        "evidence": evidence,
    }


def cents(value: int) -> int:
    if type(value) is not int or not 0 < value <= 10**12:
        raise ValueError("Use a positive whole number of cents within the lab limit")
    return value
