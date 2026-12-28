"""One dependency-free JUnit grammar. Readers retain their own limits and identities."""

import math
import re
import unicodedata
from collections import Counter
from xml.etree import ElementTree as ET

MAX_XML = 256_000
MAX_CASES = 500
_OUTCOMES = {"failure", "error", "skipped"}
_DETAILS = {"properties", "system-out", "system-err"}
_COUNTERS = {"tests", "errors", "skipped", "failures"}
_RESULT_FIELDS = {
    "status",
    "result",
    "outcome",
    "failed",
    "passed",
    "failure",
    "error",
    "ignored",
}


def _totals(node, results, *, diagnostic=False):
    counts = Counter(results)
    for field, status in [
        ("tests", None),
        ("failures", "failure"),
        ("errors", "error"),
        ("skipped", "skipped"),
    ]:
        if field not in node.attrib and not (
            node.tag == "testsuite" and field == "tests" and not diagnostic
        ):
            continue
        count = len(results) if status is None else counts[status]
        if node.get(field) != str(count):
            raise ValueError(f"JUnit {field} count disagrees with individual cases")


def _attributes(node):
    # ElementTree expands namespaced attributes. Compare local names before
    # looking up exact keys so a second spelling cannot hide a conflicting count.
    for name, value in node.attrib.items():
        local = unicodedata.normalize("NFKC", name.rsplit("}", 1)[-1]).casefold()
        field = re.sub(r"[._\s-]", "", local)
        if field in _RESULT_FIELDS:
            raise ValueError("Ambiguous JUnit result attribute")
        if field in _COUNTERS:
            if name != field or node.tag == "testcase":
                raise ValueError("Ambiguous JUnit counter name")
        elif (
            field == "disabled"
            and name == field
            and node.tag != "testcase"
            and value == "0"
        ):
            continue
        elif field in {"disabled", "skips", "skip", "fails", "total", "testsrun"} or (
            field.endswith("count")
            and field[:-5] in _COUNTERS | _RESULT_FIELDS | {"test", "skip"}
        ):
            raise ValueError("Unsupported JUnit counter")
    try:
        seconds = float(node.get("time", "0"))
    except ValueError:
        raise ValueError("Invalid test duration") from None
    if not math.isfinite(seconds) or seconds < 0:
        raise ValueError("Invalid test duration")
    if (node.text or "").strip() or any((c.tail or "").strip() for c in node):
        raise ValueError("Use explicit JUnit result elements instead of free text")


def _detail(node):
    """Logs and failures may contain text or CDATA, never a second XML inventory."""
    if node.tag == "properties":
        if any(child.tag != "property" or len(child) for child in node):
            raise ValueError("Unexpected nested JUnit property")
    elif node.tag not in _DETAILS | _OUTCOMES or len(node):
        raise ValueError("Unexpected nested case or result")


def outcome(case):
    """Return the sole explicit outcome or the implicit pass for a validated case."""
    return next((node.tag for node in case if node.tag in _OUTCOMES), "passed")


def validated_root(report: bytes | str, *, max_bytes=MAX_XML, diagnostic=False):
    """Check the entire tree before any report reader selects cases or removes logs.

    Failure diagnostics may be partial and cannot award a pass. They tolerate absent
    totals but still reject inconsistent totals, unexpected nodes and result fields.
    """
    body = report if isinstance(report, bytes) else report.encode("utf-8")
    if len(body) > max_bytes:
        raise ValueError(f"JUnit report exceeds the {max_bytes} byte limit")
    if re.search(rb"<!\s*(DOCTYPE|ENTITY)", body, re.IGNORECASE) or b"\0" in body:
        raise ValueError("Expected UTF-8 JUnit without DTD or entity declarations")
    try:
        root = ET.fromstring(body.decode("utf-8"))
    except (ET.ParseError, UnicodeError):
        raise ValueError("Could not parse the JUnit XML") from None
    if root.tag not in ("testsuites", "testsuite"):
        raise ValueError("Expected a testsuite or testsuites root")
    suites = list(root) if root.tag == "testsuites" else [root]
    if not suites:
        raise ValueError("Missing test suites")
    all_results = []
    for suite in suites:
        if suite.tag != "testsuite":
            raise ValueError("Use a flat inventory of JUnit test suites")
        _attributes(suite)
        results = []
        for case in suite:
            if case.tag in _DETAILS:
                _detail(case)
                continue
            if case.tag != "testcase":
                raise ValueError("Unexpected suite-level result or nested suite")
            _attributes(case)
            for node in case:
                _detail(node)
            if sum(node.tag in _OUTCOMES for node in case) > 1:
                raise ValueError("Ambiguous JUnit outcome")
            results.append(outcome(case))
        _totals(suite, results, diagnostic=diagnostic)
        all_results.extend(results)
    if root.tag == "testsuites":
        _attributes(root)
        _totals(root, all_results, diagnostic=diagnostic)
    return root


def parse(
    report: str, *, max_cases: int = MAX_CASES
) -> tuple[ET.Element, dict[str, str]]:
    """Validate portable intake identities independently of the native runner formats."""
    root = validated_root(report)
    results = {}
    for case in root.iter("testcase"):
        parts = [case.get(k, "") for k in ("classname", "name")]
        key = "::".join(parts)
        if (
            key in results
            or len(key) > 200
            or any(
                not p
                or p != p.strip()
                or "::" in p
                or re.search(r"[<>\x00-\x1f\x7f]", p)
                or not p.isprintable()
                for p in parts
            )
        ):
            raise ValueError(
                "Expected a unique, printable classname and name for every case"
            )
        results[key] = outcome(case)
    if not 0 < len(results) <= max_cases:
        raise ValueError(f"Expected between 1 and {max_cases} test cases")
    return root, results
