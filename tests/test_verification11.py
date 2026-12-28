"""Recheck the retained evidence and its public projection without running services."""

import json
from xml.etree import ElementTree as ET

import pytest

from scripts import ci_diagnostics, review
from scripts import verification_contract as contract
from tests.verification_samples import store_results


def test_stages_share_one_inventory_and_every_failure_can_be_diagnosed(tmp_path):
    assert contract.FULL - contract.CI == {"recovery"}
    assert {"doctor", "adjudication"} <= contract.COMMON < contract.CI
    for stage in set().union(*contract.REQUIRED.values()):
        failure = {"passed": False, "checks": {stage: {"exit": 2}}}
        (tmp_path / "summary.json").write_bytes(contract.encoded(failure))
        report = ci_diagnostics.diagnostics(tmp_path)
        assert report["stage"] == stage and report["exit"] == 2


@pytest.mark.parametrize(
    "issue", ["tests", "exit", "extra", "matrix", "skip", "report"]
)
def test_invalid_or_ambiguous_ci_summaries_are_rejected(tmp_path, issue):
    data = store_results(tmp_path, "ci")
    checks = data["checks"]
    if issue == "tests":
        checks["pytest"]["counts"]["tests"] = True
    elif issue == "exit":
        checks["java"]["exit"] = False
    elif issue == "extra":
        checks["unknown"] = {"exit": 0}
    elif issue == "matrix":
        checks["playwright"]["projects"]["api"] = 2
    elif issue == "skip":
        checks["java"]["counts"]["skipped"] = 1
    elif issue == "report":
        del checks["java"]["report_sha256"]
    (tmp_path / "summary.json").write_bytes(contract.encoded(data))
    with pytest.raises(ValueError):
        contract.inspect_results(tmp_path, "ci")


@pytest.mark.parametrize("suite", contract.SUITES)
def test_unmodified_totals_cannot_hide_different_test_identities(tmp_path, suite):
    store_results(tmp_path, "full")
    path = tmp_path / (suite + ".xml")
    root = ET.parse(path)
    for node in root.iter("testcase"):
        node.set("name", "a" * 64)
    root.write(path, encoding="utf-8")
    with pytest.raises(ValueError, match="differ"):
        contract.inspect_results(tmp_path, "full")


@pytest.mark.parametrize(
    "issue", ["missing", "unbalanced", "duplicate", "hidden", "wrong_count"]
)
def test_reports_must_contain_real_unambiguous_cases(tmp_path, issue):
    store_results(tmp_path, "ci")
    path = tmp_path / "playwright.xml"
    root = ET.parse(path).getroot()
    if issue == "missing":
        path.unlink()
    else:
        if issue == "unbalanced":
            root[1][0].set("name", "different case")
        elif issue == "duplicate":
            root.append(root[0])
        elif issue == "hidden":
            ET.SubElement(root[2][0], "failure")
            root[2].set("failures", "0")
        elif issue == "wrong_count":
            root.set("tests", "10")
        path.write_bytes(ET.tostring(root))
    with pytest.raises((ValueError, RuntimeError)):
        contract.inspect_results(tmp_path, "ci")


def test_surefire_preserves_only_hashed_case_identifiers_and_outcomes(tmp_path):
    path = tmp_path / "raw.xml"
    path.write_text(
        '<testsuite name="ri.Sensitive" tests="2" errors="1" failures="0">'
        '<properties><property name="secret" value="private"/></properties>'
        '<testcase name="permit" classname="ri.Sensitive" time="12"/>'
        '<testcase name="decline" classname="ri.Sensitive"><error message="private"/>'
        "<system-out>private</system-out></testcase></testsuite>"
    )
    retained = contract.retain_java([path], tmp_path)
    assert contract.counts([retained]) == {
        "tests": 2,
        "errors": 1,
        "failures": 0,
        "skipped": 0,
    }
    assert all(
        x not in retained.read_text()
        for x in ("permit", "decline", "Sensitive", "private", "secret", "time=")
    )
    (tmp_path / "summary.json").write_text(
        '{"passed":false,"checks":{"java":{"exit":1}}}'
    )
    assert ci_diagnostics.diagnostics(tmp_path)["cases"][0]["outcome"] == "error"
    with pytest.raises(ValueError, match="source inventory"):
        contract.suite_record("java", retained)


def test_even_a_recomputed_digest_cannot_permit_java_metadata(tmp_path):
    store_results(tmp_path, "ci")
    path = tmp_path / "java.xml"
    root = ET.parse(path)
    ET.SubElement(root.getroot()[0][0], "system-err").text = "private"
    root.write(path, encoding="utf-8")
    with pytest.raises(ValueError, match="metadata"):
        contract.suite_record("java", path)


def test_reproducible_reports_recheck_private_runs_and_exclude_runner_details(
    tmp_path, monkeypatch
):
    output = tmp_path / ".local/releases"
    output.mkdir(parents=True)
    monkeypatch.setattr(review.package, "ROOT", tmp_path)
    monkeypatch.setattr(review, "OUTPUT", output)
    monkeypatch.setattr(review, "RECEIPT", output / "receipt.json")
    snapshot = {"sha256": "1" * 64}
    data = {"candidate": snapshot, "retained": {}}
    for n, mode in enumerate(["full", "quick"]):
        stamp = f"20261227T10000000000{n}Z"
        run = tmp_path / ".local/verification" / stamp
        run.mkdir(parents=True)
        store_results(run, mode)
        data[mode] = contract.inspect_results(run, mode)
        data["retained"][mode] = stamp
    review.write_reports(data, include_receipt=True)
    assert review.check_receipt(snapshot) == data
    docs = review.reports(data)
    assert all(path.read_bytes() == body for path, body in docs.items())
    assert all(
        b"private" not in body.lower() and b"20261227" not in body
        for body in docs.values()
    )
    body = json.loads(next(v for k, v in docs.items() if k.suffix == ".json"))
    assert body["runs"]["full"]["passed"] == 8 and body["runs"]["quick"]["passed"] == 1
    data["full"]["checks"]["pytest"].update(seconds=999, log="private")
    assert docs == review.reports(data)
    (run / "pytest.xml").write_text('<testsuite name="missing" tests="0"/>')
    with pytest.raises(ValueError, match="differ"):
        review.check_receipt(snapshot)


def test_java_step_cannot_pass_by_reusing_a_previous_attempt(tmp_path):
    import sys

    from scripts.verify import Verification

    output = tmp_path / "retained"
    output.mkdir()
    run = tmp_path / ".local/runs/old/surefire-reports"
    run.mkdir(parents=True)
    samples = tmp_path / "samples"
    samples.mkdir()
    store_results(samples, "ci")
    (run / "TEST-stale.xml").write_bytes((samples / "source.xml").read_bytes())
    verification = Verification(tmp_path, output, "full")
    verification.step("java", sys.executable, "-c", "pass")
    with pytest.raises(RuntimeError, match="Missing"):
        verification.totals("java")
    assert not (output / "java.xml").exists()
