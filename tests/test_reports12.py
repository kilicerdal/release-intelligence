"""Reopen original reports and reject incomplete or inconsistent evidence."""

import hashlib
import sys
from xml.etree import ElementTree as ET

import pytest

from scripts import ci_evidence
from scripts import retained_reports as reports
from scripts import verification_contract as contract
from scripts.verify import Verification
from tests.verification_samples import store_results


def replace_report(folder, stage, body):
    """Exercise content checks even if a fresh digest accompanies the change."""
    (folder / reports.FILES[stage]).write_bytes(body)
    path = folder / "summary.json"
    data = contract.read_json(path)
    data["checks"][stage]["report_sha256"] = hashlib.sha256(body).hexdigest()
    path.write_bytes(contract.encoded(data))


@pytest.mark.parametrize("mode", ["full", "ci"])
def test_all_dashboard_and_portable_states_must_be_counted(tmp_path, mode):
    store_results(tmp_path, mode)
    result = contract.inspect_results(tmp_path, mode)
    assert result["views"] == {"dashboard": 508, "portable": 294}
    assert len(reports.inventory("contrast")) == 44
    assert len(reports.inventory("portable-contrast")) == 6
    for case in ("java", "rebate"):
        for stage in ("baseline", "candidate", "control", "regression", "repair"):
            assert ("light", 320, case + "-" + stage) in reports.inventory("portable")
    for tab in (
        "home",
        "ai-challenge",
        "ai-answer",
        "effectiveness",
        "java-reveal",
        "rebate-reveal",
    ):
        assert ("dark", 390, tab) in reports.inventory("portable")
    for tab in (
        "present",
        "present-compare",
        "present-merge",
        "present-impact",
        "present-repair",
        "present-rule",
        "compare",
        "counsel",
        "database",
        "review",
    ):
        assert ("dark", 390, "/decision#" + tab) in reports.inventory("dashboard")
    for stage in ("baseline", "candidate", "control", "regression", "repair"):
        for name in ("", "rebate-"):
            assert ("light", 1360, "/regression#" + name + stage) in reports.inventory(
                "dashboard"
            )
    for sample in ("choices", "database"):
        assert (
            "light",
            390,
            f"/decision?inspect={sample}#review",
        ) in reports.inventory("dashboard")
    result["views"]["dashboard"] -= 1
    with pytest.raises(ValueError, match="view counts"):
        contract.public_run(result, mode)


@pytest.mark.parametrize(
    "stage", ["accessibility", "portable", "contrast", "portable-contrast"]
)
@pytest.mark.parametrize(
    "change", ["missing", "duplicate", "extra", "width", "theme", "destination"]
)
def test_every_view_occurs_once_even_when_totals_still_match(tmp_path, stage, change):
    store_results(tmp_path, "ci")
    data = contract.read_json(tmp_path / reports.FILES[stage])
    rows = data["log"] if stage == "portable" else data
    if change == "missing":
        rows.pop()
    elif change == "duplicate":
        rows[1] = rows[0]
    elif change == "extra":
        rows.append(rows[0])
    elif change == "width":
        rows[0]["width"] = float(rows[0]["width"])
    elif change == "theme":
        rows[0]["theme"] = "system"
    else:
        key = {"accessibility": "route", "portable": "dest"}.get(stage, "url")
        rows[0][key] = "unknown"
    replace_report(tmp_path, stage, contract.encoded(data))
    with pytest.raises(ValueError, match="coverage"):
        contract.inspect_results(tmp_path, "ci")


@pytest.mark.parametrize("page", ["dashboard", "portable"])
def test_axis_needing_followup_requires_samples_on_that_same_view(tmp_path, page):
    store_results(tmp_path, "ci")
    stage, follow, dest = (
        ("accessibility", "contrast", "route")
        if page == "dashboard"
        else ("portable", "portable-contrast", "dest")
    )
    data = contract.read_json(tmp_path / reports.FILES[stage])
    rows = data["log"] if stage == "portable" else data
    followup = contract.read_json(tmp_path / reports.FILES[follow])
    sample = followup[0]
    row = next(
        r
        for r in rows
        if r[dest] == sample["url"]
        and r["theme"] == sample["theme"]
        and r["width"] == sample["width"]
    )
    row["incomplete"] = ["color-contrast"]
    replace_report(tmp_path, stage, contract.encoded(data))
    with pytest.raises(ValueError, match="coverage"):
        contract.inspect_results(tmp_path, "ci")
    sample["values"] = [{"selector": "h2", "color": "rgb(10, 10, 10)", "min": 4.5}]
    replace_report(tmp_path, follow, contract.encoded(followup))
    contract.inspect_results(tmp_path, "ci")
    sample["values"][0]["min"] = 4.499
    replace_report(tmp_path, follow, contract.encoded(followup))
    with pytest.raises(ValueError, match="coverage"):
        contract.inspect_results(tmp_path, "ci")


@pytest.mark.parametrize("stage", reports.FILES)
def test_even_harmless_reformatting_of_original_reports_is_detected(tmp_path, stage):
    store_results(tmp_path, "full")
    path = tmp_path / reports.FILES[stage]
    path.write_bytes(path.read_bytes() + b"\n")
    with pytest.raises(ValueError, match=stage):
        contract.inspect_results(tmp_path, "full")


@pytest.mark.parametrize(
    "stage, path, value",
    [
        ("python-mutations", ("survivors",), ["undetected"]),
        ("python-mutations", ("results", 0, "actual"), "incorrect"),
        ("python-mutations", ("results", 0, "input"), {}),
        ("recovery", ("crash", "after_retry", "debits"), 2),
        ("recovery", ("migration", "recovered", "balance"), 1),
        ("recovery", ("events", "timeline", 0, "applied"), 1),
        ("recovery", ("load", "ordinary", "passed"), False),
        ("recovery", ("load", "burst", "throughput"), 1),
        ("scale", ("scale", "cases", 1, "p95"), 0),
        ("scale", ("scale", "cases", 0, "passes", 0, "workers_us"), []),
        ("scale", ("protocol",), {}),
        ("scale", ("sources",), {}),
        ("engineering", ("drills", 2, "evidence", "final", "ticket"), "R9"),
        ("engineering", ("drills", 2, "evidence", "results"), ["Reserved"] * 8),
        ("engineering", ("performance", 0, "delayed_delta", "regression"), False),
        ("engineering", ("performance", 0, "baseline", "p95"), 0),
        ("portable", ("log", 0, "overflow"), False),
        ("portable", ("log", 0, "violations"), ["failed"]),
        ("portable", ("requests",), ["outbound request"]),
        ("accessibility", (0, "issues"), ["failed"]),
        ("accessibility", (0, "incomplete"), ["unresolved"]),
    ],
)
def test_matching_digest_cannot_hide_invalid_outcomes(tmp_path, stage, path, value):
    store_results(tmp_path, "full")
    data = target = contract.read_json(tmp_path / reports.FILES[stage])
    for key in path[:-1]:
        target = target[key]
    target[path[-1]] = value
    replace_report(tmp_path, stage, contract.encoded(data))
    with pytest.raises(ValueError):
        contract.inspect_results(tmp_path, "full")


@pytest.mark.parametrize("issue", ["survivor", "duplicate", "untested"])
def test_pit_requires_nine_distinct_killed_mutations(tmp_path, issue):
    store_results(tmp_path, "ci")
    root = ET.parse(tmp_path / "mutations.xml").getroot()
    if issue == "survivor":
        root[0].set("status", "SURVIVED")
    elif issue == "untested":
        root[0].set("numberOfTestsRun", "0")
    else:
        root[1] = root[0]
    replace_report(tmp_path, "java-mutations", ET.tostring(root))
    with pytest.raises(ValueError, match="java-mutations"):
        contract.inspect_results(tmp_path, "ci")


def test_receipts_record_the_original_output_and_refuse_stale_inputs(tmp_path):
    output = tmp_path / "retained"
    output.mkdir()
    (tmp_path / ".local").mkdir()
    verification = Verification(tmp_path, output, "full")
    source = tmp_path / ".local/portable-audit.json"
    store_results(output, "ci")
    retained = output / source.name
    original = retained.rename(output / "fixture.json")
    verification.step(
        "portable",
        sys.executable,
        "-c",
        f"import shutil;shutil.copyfile({str(original)!r}, {str(source)!r})",
    )
    source.write_text("{}")
    verification.retain()
    assert retained.read_bytes() == original.read_bytes()
    assert (
        verification.results["portable"]["report_sha256"]
        == hashlib.sha256(original.read_bytes()).hexdigest()
    )
    with pytest.raises(ValueError, match="reuse"):
        verification.step("portable", sys.executable, "-c", "pass")


def test_separate_recovery_job_rechecks_report_before_upload(tmp_path, monkeypatch):
    run = tmp_path / ".local/verification/recovery"
    run.mkdir(parents=True)
    store_results(run, "recovery")
    monkeypatch.setattr(ci_evidence, "ROOT", tmp_path)
    for key, value in {
        "EVIDENCE_HEAD": "1" * 40,
        "EVIDENCE_TESTED": "1" * 40,
        "GITHUB_RUN_ID": "70",
        "GITHUB_RUN_ATTEMPT": "2",
    }.items():
        monkeypatch.setenv(key, value)
    ci_evidence.main(recovery=True)
    path = run / "recovery.json"
    path.symlink_to(path.rename(run / "original"))
    with pytest.raises(SystemExit, match="matching reports"):
        ci_evidence.main(recovery=True)
    path.unlink()
    replace_report(run, "recovery", b'{"crash":{},"crash":{}}')
    with pytest.raises(SystemExit, match="matching reports"):
        ci_evidence.main(recovery=True)
