"""Bind public claims to the execution reports and test identities of a checkout."""

from pathlib import Path

from . import verification_contract as contract
from .documentation import edition
from .package_release import RELEASE

RELATIVE = Path("evaluation") / edition(RELEASE) / "verification.json"
CASES = RELATIVE.with_name("executions.json")
META = "Local full verification. Separate ZIP summaries bind these results to the final archive."
START = "<!-- verification:start -->"
END = "<!-- verification:end -->"


def headline(run):
    counts = run["suites"]
    return (
        f"**{run['passed']:,} test executions passed** across {len(contract.FULL)} local stages. "
        f"{counts['pytest']['passed']:,} Python, {counts['java']['passed']:,} Java and "
        f"{counts['playwright']['passed']:,} Playwright executions. No failures, errors or skips."
    )


def section(run):
    return "\n".join([START, headline(run), END])


def encode(run):
    # CI runs recovery in its own job. Only compare the suite data shared by
    # both modes and check the declared full stage list against the contract.
    # No CI job can mint a local full-run receipt.
    return contract.encoded(
        {
            "scope": META,
            "version": RELEASE,
            "full": {**run, "stages": sorted(contract.FULL)},
        }
    )


def verify(markdown, data, run):
    if data != encode(run):
        raise ValueError(
            "Tracked test counts or inventory fingerprints differ from verification."
        )
    lines = markdown.splitlines()
    if (
        markdown.count(START) != 1
        or markdown.count(END) != 1
        or START not in lines
        or END not in lines
        or lines[lines.index(START) : lines.index(END) + 1] != section(run).splitlines()
    ):
        raise ValueError(
            "README verification section differs from verified executions."
        )
