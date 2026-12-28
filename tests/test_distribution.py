"""Regression checks for the lighter source archive and external adapter."""

import json
import zipfile
from pathlib import Path

import pytest

from assurance.intake.evidence import assess
from scripts import media
from scripts.library import EXAMPLE, SOURCE, packet


def test_pinned_inventory_is_not_an_unchecked_substitute_for_media():
    raw = Path(media.INVENTORY).read_bytes()
    records = media.inventory(raw)
    assert len(records) == 7
    assert sum(item["bytes"] for item in records.values()) == 47974995
    with pytest.raises(ValueError):
        media.inventory(raw + b" ")
    name = next(iter(records))
    assert media.detached({media.INVENTORY: raw}, name, records[name]["sha256"])
    with pytest.raises(ValueError):
        media.detached({media.INVENTORY: raw}, name, "0" * 64)
    with pytest.raises(ValueError):
        media.detached(
            {media.INVENTORY: raw, name: b"film"}, name, records[name]["sha256"]
        )
    assert not media.detached({media.INVENTORY: raw}, "unrelated.mp4", "0" * 64)


def test_detached_archive_repeats_and_rejects_substitution(tmp_path):
    path = tmp_path / "film.zip"
    film = tmp_path / "film.mp4"
    film.write_bytes(b"hello")
    records = {film.name: {"bytes": 5, "sha256": media.digest(b"hello")}}
    first = media.build(tmp_path, path, records)
    assert media.build(tmp_path, path, records) == media.verify(path, records) == first
    film.write_bytes(b"world")
    with pytest.raises(ValueError):
        media.build(tmp_path, path, records)
    assert media.verify(path, records) == first
    with zipfile.ZipFile(path, "a") as archive:
        archive.writestr("extra", b"extra")
    with pytest.raises(ValueError):
        media.verify(path, records)


def test_library_reports_use_fixed_map_remove_logs_and_fail_closed():
    policy = json.loads((EXAMPLE / "policy.json").read_text())
    xml = '<testsuite tests="1"><testcase classname="library.LoanTest" name="firstLateDay"><system-out>private diagnostic</system-out></testcase></testsuite>'
    data = packet(policy, xml, "fixture", [str(SOURCE)])
    assert "private" not in data.report and "system-out" not in data.report
    assert assess(data)["hard"] == ["LOAN-14 has missing evidence"]
    assert assess(packet(policy, xml, "fixture", ["Other.java"]))["hard"] == [
        "No mapping for Other.java"
    ]
    with pytest.raises(ValueError):
        packet(policy, xml.replace('tests="1"', 'tests="2"'), "fixture", [str(SOURCE)])


def test_review_rejects_missing_stage_skips_and_unbalanced_browsers():
    from scripts.retained_reports import FILES
    from scripts.review import FULL, audit

    checks = {name: {"exit": 0} for name in FULL}
    for stage in FILES:
        checks[stage]["report_sha256"] = "a" * 64
    for name in ("pytest", "java", "playwright"):
        checks[name]["counts"] = {"tests": 7, "failures": 0, "errors": 0, "skipped": 0}
    projects = {"chromium": 2, "firefox": 2, "webkit": 2, "api": 1}
    checks["playwright"]["projects"] = projects
    run = {"mode": "full", "passed": True, "checks": checks}
    assert audit(run, "full") == 21
    projects.update(firefox=1, webkit=3)
    with pytest.raises(ValueError, match="matrix"):
        audit(run, "full")
    projects.update(firefox=2, webkit=2)
    checks["java"]["counts"]["skipped"] = 1
    with pytest.raises(ValueError, match="java"):
        audit(run, "full")
    del checks["library"]
    with pytest.raises(ValueError, match="stage"):
        audit(run, "full")


def test_paired_gate_replay_proves_the_fix_on_the_same_inputs():
    from scripts.replay_gap import REPORT, compare

    trials = compare()
    assert trials == json.loads(REPORT.read_bytes())
    for name, trial in trials.items():
        before, after = trial["v8.0"], trial["v8.4"]
        assert before["stream"] == after["stream"]
        assert before["falseAlarms"] == after["falseAlarms"] == 0
        assert after["missed"] == 0
        assert after["detected"] == (0 if name == "unchanged" else 4990)
        assert before["missed"] == (0 if name in ("unchanged", "duplicated") else 4990)
    assert trials["missing"]["v8.4"]["missingCents"] == 25327410
