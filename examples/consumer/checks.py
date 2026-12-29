"""A two-case test runner with a JUnit output path supplied by the caller."""

import sys
from pathlib import Path
from xml.etree import ElementTree

from basket import tax


def check(destination):
    cases = [("ordinary", 104, 10), ("tie", 105, 11)]
    suite = ElementTree.Element("testsuite", name="basket", tests=str(len(cases)))
    failures = 0
    for name, cents, expected in cases:
        case = ElementTree.SubElement(
            suite, "testcase", classname="basket.Price", name=name
        )
        actual = tax(cents)
        if actual != expected:
            failures += 1
            failure = ElementTree.SubElement(case, "failure")
            failure.text = f"Expected {expected} cents and observed {actual}"
    suite.set("failures", str(failures))
    with destination.open("xb") as output:
        ElementTree.ElementTree(suite).write(output, encoding="utf-8")
    return int(bool(failures))


if __name__ == "__main__":
    raise SystemExit(check(Path(sys.argv[1])))
