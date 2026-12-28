"""Exercise the adapter against installed upstream tests and an isolated SQL journal."""

import os
import subprocess
import sys
from importlib.metadata import distribution, version
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import UUID
from xml.etree import ElementTree as ET

from fastapi import HTTPException

from access import Identity
from analysis_engine import ROOT, connect
from assurance.intake.junit import MAX_XML, validated_root

from .evidence import Packet, assess
from .journal import Decision, amend, open_review, view

DATA = ROOT / "evaluation/intake"


def packet(name):
    return Packet.model_validate_json((DATA / f"{name}.json").read_text())


def normalize(path):
    """Preserve each status and identity, dropping private or machine-specific metadata."""
    with path.open("rb") as stream:
        root = validated_root(stream.read(MAX_XML + 1))
    for suite in root:
        for k in ("hostname", "timestamp", "time"):
            suite.attrib.pop(k, None)
        for case in suite:
            name = case.attrib["classname"]
            case.set("classname", name[name.index("jsonschema.tests.") :])
            case.attrib.pop("time", None)
    ET.indent(root)
    return ET.tostring(root, encoding="unicode")


def verify():
    upstream = packet("upstream")
    if version("jsonschema") != "4.26.0":
        raise RuntimeError("Install the pinned upstream version")
    with TemporaryDirectory() as directory:
        report = Path(directory) / "upstream.xml"
        subprocess.run(
            [
                sys.executable,
                "-m",
                "pytest",
                "-q",
                "-p",
                "no:cacheprovider",
                "--rootdir",
                str(distribution("jsonschema").locate_file("").resolve()),
                "--pyargs",
                "jsonschema.tests.test_types",
                "jsonschema.tests.test_utils",
                f"--junitxml={report}",
            ],
            env={**os.environ, "PYTEST_DISABLE_PLUGIN_AUTOLOAD": "1"},
            cwd=directory,
            check=True,
            stdout=subprocess.PIPE,
        )
        replay = normalize(report)
    result = assess(upstream.model_copy(update={"report": replay}))
    if (
        result["hard"]
        or result["risks"]
        or len(result["tests"]) != 41
        or result["tests"] != assess(upstream)["tests"]
        or set(result["tests"]) != {t for r in result["rows"] for t in r["tests"]}
    ):
        raise RuntimeError("The upstream inventory or outcomes changed")
    print("Verified 41 installed jsonschema 4.26.0 cases across two mapped modules")


def exercise():
    sample = packet("harbor")
    actor = Identity()
    with connect() as db, db.transaction(force_rollback=True):
        db.execute(
            "CREATE TEMP TABLE intake_events (LIKE public.intake_events INCLUDING ALL)"
        )
        first = open_review(db, actor, assess(sample))
        ticket = UUID(first["id"])

        def add(previous, role, kind, target=ticket, **kwargs):
            return amend(
                db,
                target,
                actor,
                Decision(
                    previous=previous,
                    role=role,
                    kind=kind,
                    reviewer=role.lower(),
                    reason="Inspected the linked evidence",
                    **kwargs,
                ),
            )

        inventory = sample.model_copy(deep=True)
        inventory.revision = "2.4"
        inventory.policy.repo = "example/inventory"
        inventory.policy.dependencies = []
        inventory.report = sample.report.replace('skipped="1"', 'skipped="0"').replace(
            "<skipped/>", ""
        )
        reference = open_review(db, actor, assess(inventory))["id"]
        source = UUID(reference)
        add(1, "QA", "Approve", target=source)
        try:
            add(
                1,
                "Engineering",
                "Dependency",
                subject="inventory@2.4",
                available=True,
                reference=reference,
            )
        except ValueError as exc:
            if "upstream review" not in str(exc):
                raise
        else:
            raise RuntimeError("Accepted upstream with only one approval")
        add(2, "Engineering", "Approve", target=source)
        add(
            1,
            "Engineering",
            "Dependency",
            subject="inventory@2.4",
            available=True,
            reference=reference,
        )
        add(2, "QA", "Risk", subject="CAT-34", owner="retail", hours=12)
        add(3, "QA", "Approve")
        signed = add(4, "Engineering", "Approve")
        if signed["state"] != "Cleared":
            raise RuntimeError("Both reviewers must approve")
        try:
            add(4, "QA", "Hold")
        except HTTPException as exc:
            if exc.status_code != 409:
                raise
        else:
            raise RuntimeError("Accepted stale decision")
        add(3, "Engineering", "Hold", target=source)
        stale = view(db, ticket, actor)
        if (
            stale["state"] != "Blocked"
            or stale["approvals"]
            or not stale["upstream"]["inventory@2.4"]["stale"]
        ):
            raise RuntimeError("A downstream clearance survived an upstream hold")
        try:
            add(5, "Engineering", "Dependency", subject="inventory@2.4", available=True)
        except ValueError as exc:
            if "upstream review" not in str(exc):
                raise
        else:
            raise RuntimeError("Lost the original dependency binding")
        invalid = add(
            5, "Engineering", "Dependency", subject="inventory@2.4", available=False
        )
        failed = sample.report.replace('skipped="1"', 'failures="1"').replace(
            "<skipped/>", "<failure/>"
        )
        latest = add(6, "QA", "Evidence", report=failed)
        earlier = view(db, ticket, actor, 5)
        if (
            invalid["state"] != "Blocked"
            or invalid["approvals"]
            or latest["state"] != "Blocked"
            or not latest["evidence"]["hard"]
            or earlier["state"] != "Cleared"
            or len(earlier["timeline"]) != 5
            or earlier["evidence"]["reportDigest"] != first["evidence"]["reportDigest"]
        ):
            raise RuntimeError("Journal reconstruction failed")
        db.execute("UPDATE intake_events SET body=body-'reason' WHERE position=4")
        try:
            view(db, ticket, actor)
        except HTTPException as exc:
            if exc.status_code != 409:
                raise
        else:
            raise RuntimeError("Edited journal was accepted")
    print(
        "Verified PostgreSQL journal, stale writes, role approvals, upstream block and historical reconstruction"
    )
