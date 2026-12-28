"""Audit schema boundaries and control cases without a JVM, editor or database server."""

import json
import os
import shlex
import sqlite3
import subprocess
import sys
from pathlib import Path
from xml.etree import ElementTree as ET

import pytest

from assurance.intake.evidence import Packet, assess, inventory
from assurance.interop import INTEGRATIONS, report
from assurance.interop.build import (
    MAP,
    aggregate,
    begin,
    collect,
    revision,
    verify_draws,
)
from assurance.interop.events import deliver, setup
from assurance.interop.study import IDS, accepted, formatted, reconcile
from assurance.rollout.cli import main

READER = INTEGRATIONS / "vscode/report.cjs"


def test_record_corresponds_to_current_sources_and_both_controls():
    evidence = report()
    assert evidence["javaSource"] == revision()
    assert [item["id"] for item in evidence["checks"]] == list(range(19, 25))
    assert evidence["sdk"]["v1"] == evidence["sdk"]["repair"] == IDS
    assert evidence["sdk"]["v2"] == "NoSuchMethodError"
    receipt = evidence["receipts"]
    assert receipt["findings"]["clean"] == []
    assert receipt["findings"]["swapped"] != receipt["findings"]["upstream"]
    assert receipt["rendered"]["swapped"] == receipt["rendered"]["upstream"]
    assert [r[0] for r in receipt["rendered"]["numeric"]] == [IDS[0]] * 2
    assert evidence["delivery"]["protected"]["entries"] == 1
    assert evidence["delivery"]["unprotected"]["entries"] == 4


def test_reconcile_ignores_row_order_but_rejects_duplication():
    expected = formatted([(8, "A", 101), (9, "B", 101)])
    assert expected[0][-1] == "$1.01"
    assert reconcile(expected, expected[::-1], expected) == []
    assert reconcile(expected, expected, expected[:1] * 2) == ["API → display"]
    assert reconcile(expected, [], []) == ["database → API"]


@pytest.mark.parametrize(
    "original,spent,amount,result",
    [
        (0, 0, 1, False),
        (1, 0, 1, True),
        (100, 100, 1, False),
        (10000, 6000, 4000, True),
        (10000, 6000, 4001, False),
        (100, -1, 1, False),
        (100, 0, 0, False),
        (100, 101, -1, False),
    ],
)
def test_exact_boundaries(original, spent, amount, result):
    assert accepted(original, spent, amount) is result


@pytest.mark.parametrize("account,amount", [("A", 11), ("B", 10)])
def test_conflicting_delivery_does_not_gain_a_second_receipt(account, amount):
    with sqlite3.connect(":memory:") as db:
        setup(db)
        deliver(db, "id", "A", 10, True)
        with pytest.raises(ValueError, match="Conflicting"):
            deliver(db, "id", account, amount, True)
        deliver(db, "id", "A", 10, True)
        deliver(db, "next", "A", 10, True)
        assert db.execute("SELECT id FROM statement ORDER BY id").fetchall() == [
            ("id",),
            ("next",),
        ]
    db.close()


def raw(names, content=""):
    root = ET.Element("testsuite", tests=str(len(names)))
    ET.SubElement(root, "system-out").text = content
    for key in names:
        group, name = key.split("::")
        ET.SubElement(root, "testcase", classname=group, name=name)
    return ET.tostring(root, encoding="unicode")


def test_generate_same_minimal_packet_with_both_report_dialects(tmp_path):
    maven = [
        "ri.BoundaryTest::boundary",
        "RefundTest::conservation",
        "RefundTest::split",
    ]
    gradle = [
        "ri.BoundaryTest::boundary()",
        "ri.RefundTest::conservation",
        "ri.RefundTest::split",
    ]
    observed = []
    for engine, keys in [("maven", maven), ("gradle", gradle)]:
        source = tmp_path / engine
        source.mkdir()
        for i, key in enumerate(keys):
            (source / f"TEST-{i}.xml").write_text(
                raw([key], "diagnostics stay private")
            )
        output = source / "ri"
        collect(source, output)
        packet = Packet.model_validate_json((output / "packet.json").read_bytes())
        assert "private" not in packet.report
        assert inventory(packet.report) == dict.fromkeys(MAP, "passed")
        assert assess(packet)["hard"] == []
        assert assess(packet)["reportDigest"] == report()["junit"]
        observed.append(packet)
    assert observed[0] == observed[1]


def test_normalization_does_not_turn_duplicates_into_extra_coverage(tmp_path):
    names = ["ri.BoundaryTest::boundary", "ri.BoundaryTest::boundary()"]
    (tmp_path / "TEST-conflict.xml").write_text(raw(names))
    with pytest.raises(ValueError, match="Duplicate"):
        aggregate(tmp_path)


def test_missing_case_blocks_build_hook(tmp_path):
    (tmp_path / "TEST-partial.xml").write_text(raw(["ri.BoundaryTest::boundary"]))
    with pytest.raises(ValueError, match="cannot clear"):
        collect(tmp_path, tmp_path / "out")


def test_stale_reports_cannot_be_promoted_after_a_skipped_build(tmp_path):
    old = tmp_path / "TEST-ri.RefundTest.xml"
    old.write_text(raw(list(MAP)))
    os.utime(old, (1, 1))
    output = tmp_path / "ri"
    begin(output)
    (output / "packet.json").write_text("previous")
    (output / "pending").replace(output / "complete")
    begin(output)
    assert not (output / "complete").exists()
    assert not (output / "packet.json").exists()
    with pytest.raises(ValueError, match="predate"):
        collect(tmp_path, output, fresh=True)
    assert (output / "packet.json.previous").read_text() == "previous"


def test_build_hook_preserves_unrelated_files(tmp_path):
    unrelated = tmp_path / "packet.json"
    unrelated.write_text("unrelated document")
    with pytest.raises(ValueError, match="fresh directory"):
        begin(tmp_path)
    assert unrelated.read_text() == "unrelated document"


def test_jqwik_rejects_smaller_trial_count_even_with_green_xml(tmp_path):
    path = tmp_path / "TEST-properties.xml"
    details = """RefundTest:split =
tries = 1000
checks = 1000
seed = 7522
RefundTest:conservation =
tries = 2000
checks = 2000
seed = 7519"""
    path.write_text(raw(list(MAP), details))
    verify_draws(path)
    path.write_text(raw(list(MAP), details.replace("checks = 2000", "checks = 1999")))
    with pytest.raises(ValueError, match="Incomplete"):
        verify_draws(path)


def run_reader(root):
    return subprocess.run(
        ["node", READER],
        cwd=root,
        text=True,
        capture_output=True,
        timeout=10,
        check=False,
    )


def test_intellij_descriptor_executes_real_cli_annotation_with_spaces(
    tmp_path, monkeypatch
):
    project = tmp_path / "checkout with spaces"
    source = project / "assurance/rollout/__init__.py"
    source.parent.mkdir(parents=True)
    source.write_bytes(
        (INTEGRATIONS.parent / "assurance/rollout/__init__.py").read_bytes()
    )
    monkeypatch.chdir(project)
    main(["annotate"])
    xml = subprocess.check_output(
        [sys.executable, INTEGRATIONS / "intellij/configure.py"], timeout=10
    )
    root = ET.fromstring(xml)
    options = {
        option.get("name"): option.get("value").replace(
            "$ProjectFileDir$", str(project)
        )
        for option in root.findall("tool/exec/option")
    }
    assert Path(options["COMMAND"]).is_absolute()
    reading = subprocess.run(
        [options["COMMAND"], *shlex.split(options["PARAMETERS"])],
        check=False,
        cwd=options["WORKING_DIRECTORY"],
        text=True,
        capture_output=True,
        timeout=10,
    )
    assert reading.returncode == 1
    assert "PAYMENT-482" in reading.stdout and "concurrent" in reading.stdout
    assert str(source.resolve()) + ":" in reading.stdout
    assert (
        root.find("tool/filter/option[@name='REGEXP']").get("value")
        == "^$FILE_PATH$:$LINE$:.*"
    )
    main(["annotate", "--base", "main", "--head", "repair"])
    repaired = run_reader(project)
    assert repaired.returncode == 0 and "CLEAR IN SIMULATION" in repaired.stdout
    assert "PAYMENT-482" not in repaired.stdout


def save_editor_packet(root, **override):
    target = root / ".local/ri-review.json"
    target.parent.mkdir(exist_ok=True)
    data = {
        "decision": "REVIEW",
        "evidence": "Synthetic",
        "revision": "candidate",
        "findings": [
            {
                "message": "Inspect the partial refund",
                "tests": ["RefundTest::split"],
                "line": 1,
                "requirement": "PAY-22",
                "severity": "warning",
                "path": "Payment.java",
                **override,
            }
        ],
    }
    target.write_text(json.dumps(data))
    return target


@pytest.mark.parametrize(
    "changed",
    [
        {"line": 0},
        {"line": 1.5},
        {"path": "/private/file"},
        {"path": "../outside"},
        {"path": "missing/../outside"},
        {"tests": ["bad\nline"]},
        {"severity": "debug"},
        {"message": "bad\x1b[31m"},
    ],
)
def test_invalid_editor_packet_fails_closed(tmp_path, changed):
    save_editor_packet(tmp_path, **changed)
    reply = run_reader(tmp_path)
    assert reply.returncode == 2 and not reply.stdout


def test_newer_or_unavailable_files_lose_source_links(tmp_path):
    packet = save_editor_packet(tmp_path)
    assert "Source unavailable" in run_reader(tmp_path).stdout
    source = tmp_path / "Payment.java"
    source.touch()
    os.utime(packet, (1, 1))
    output = run_reader(tmp_path)
    assert "Source is newer" in output.stdout and "Payment.java:1:" not in output.stdout


def test_editor_rejects_symbolic_links(tmp_path):
    packet = save_editor_packet(tmp_path)
    (tmp_path / "Payment.java").symlink_to(packet)
    assert run_reader(tmp_path).returncode == 2


def test_unassigned_check_without_an_attributable_source_remains_visible(tmp_path):
    save_editor_packet(tmp_path, path=None, line=None, requirement="UNASSIGNED")
    answer = run_reader(tmp_path)
    assert answer.returncode == 0
    assert "Packet finding" in answer.stdout and "RefundTest::split" in answer.stdout
    assert "Payment.java:" not in answer.stdout
    save_editor_packet(tmp_path, path=None, line=None)
    assert run_reader(tmp_path).returncode == 2
