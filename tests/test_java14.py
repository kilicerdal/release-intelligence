"""The saved evidence must support the UI claims independently of the labels."""

import io
import json
import subprocess
import sys
from xml.etree import ElementTree as ET
from zipfile import ZipFile

import pytest

from scripts import parcel14 as study
from scripts import regression129, regression_strength


@pytest.fixture
def proof():
    return study.checked()


def test_four_cross_builds_isolate_the_program_and_test_edits(proof):
    history = proof["builds"]
    assert len(history) == len({b["revision"] for b in history.values()}) == 14
    first = [history[k] for k in ("original", "changed", "expectation", "masked")]
    assert [b["mavenExit"] for b in first] == [0, 1, 1, 0]
    assert [b["review"]["decision"] for b in first] == [
        "REVIEW",
        "BLOCK",
        "BLOCK",
        "BLOCK",
    ]
    assert study.cross(history) == [
        {"grams": 500, "previous": 500, "current": 800, "masked": True}
    ]
    history["changed"]["testSha256"] = history["masked"]["testSha256"]
    with pytest.raises(ValueError, match="Cross-build"):
        study.cross(history)


def test_each_commit_is_tied_to_inspectable_sources_and_parameter_outcomes(proof):
    for key, parent, program, suite, policy in study.PLAN:
        entry = proof["builds"][key]
        assert entry["programSha256"] == study.sha(proof["programs"][program].encode())
        assert entry["testSha256"] == study.sha(proof["suites"][suite].encode())
        assert entry["parent"] == parent and entry["policy"] == policy
        specs = study.inspection(proof["suites"][suite])
        assert {r["grams"] for r in entry["rows"]} == set(specs)
        assert entry["passed"] == sum(r["outcome"] == "passed" for r in entry["rows"])
        if parent:
            prior = proof["builds"][parent]
            changes = [
                path
                for field, path in (
                    ("program", study.PROGRAM),
                    ("suite", study.TEST),
                    ("policy", study.RULE),
                )
                if prior[field] != entry[field]
            ]
            assert sorted(changes) == entry["changed"]


@pytest.mark.parametrize("name,mode", [("weak", "removed"), ("circular", "circular")])
def test_green_build_with_wrong_charge_needs_an_effective_assertion(proof, name, mode):
    run = proof["builds"][name]
    assert run["mavenExit"] == 0 and run["passed"] == 3 and run["assertion"] == mode
    assert run["review"]["decision"] == "BLOCK" and run["review"]["deviations"] == [500]
    assert "cannot establish assertion effectiveness" in run["review"]["reasons"][0]
    observation = study.evidence_by_weight(run)[500]
    assert observation["actual"] == 800 and observation["expected"] == (
        800 if name == "circular" else 500
    )
    assert (
        observation["test"]
        == study.evidence_by_weight(proof["builds"]["restored"])[500]["test"]
    )


def test_unknown_assertion_form_is_never_credited_as_independent(proof):
    source = proof["suites"]["old"].replace(
        "assertEquals(expected, actual)", "assertEquals(other, actual)"
    )
    assert study.inspection(source)[500][3] == "unknown"
    with pytest.raises(ValueError, match="Repeated"):
        study.inspection(source.replace('"502,800"', '"500,500"'))


def test_a_missing_value_can_reuse_a_green_junit_index(proof):
    current, prior = (proof["builds"][k] for k in ("missing", "changed"))
    assert current["mavenExit"] == 0 and current["review"]["missing"] == [500]
    assert (
        current["review"]["decision"] == "BLOCK" and not current["review"]["deviations"]
    )
    assert (
        study.evidence_by_weight(current)[502]["test"]
        == study.evidence_by_weight(prior)[500]["test"]
    )
    assert proof["lineage"]["missing"]["missing"] == [500]
    assert proof["lineage"]["restored"]["added"] == [500]


def test_exact_additional_test_changes_the_decision_on_identical_code(proof):
    wide, extra, repair = (proof["builds"][k] for k in ("wide", "extra", "repair"))
    assert wide["programSha256"] == extra["programSha256"] != repair["programSha256"]
    assert extra["testSha256"] == repair["testSha256"]
    assert [r["review"]["decision"] for r in (wide, extra, repair)] == [
        "REVIEW",
        "BLOCK",
        "REVIEW",
    ]
    assert extra["review"]["failed"] == [501]
    assert proof["additional"] == study.evidence_by_weight(extra)[501]
    assert proof["additional"]["expected"] - proof["additional"]["actual"] == 300
    assert all(r["outcome"] == "passed" for r in repair["rows"])


@pytest.mark.parametrize(
    "name,label,verdict,through",
    [
        ("unapproved", "Unapproved change", "BLOCK", 500),
        ("intentional", "Intentional change", "REVIEW", 499),
        ("accidental", "Accidental change", "BLOCK", 500),
        ("outdated", "Outdated test", "BLOCK", 499),
    ],
)
def test_rule_and_approval_are_separate_from_the_java_result(
    proof, name, label, verdict, through
):
    row = proof["ruleReview"][name]
    assert (row["classification"], row["decision"], row["activeThrough"]) == (
        label,
        verdict,
        through,
    )
    assert bool(row["expectationChanges"]) == (name in {"unapproved", "outdated"})
    assert bool(row["deviations"]) == (name in {"unapproved", "accidental"})


def test_rename_is_optional_explicit_and_scoped_to_one_review(proof):
    change = proof["lineage"]["renamed"]
    initial = study.mapping(change)
    assert initial["mapped"] == "parcel.PostageTest::postage"
    assert initial["status"] == "CONFIRM RENAME"
    with pytest.raises(ValueError, match="proposed"):
        study.mapping(change, "parcel.PostageTest::unrelated")
    confirmed = study.mapping(change, initial["proposed"])
    assert confirmed["mapped"] == "parcel.PostageTest::chargeByWeight"
    assert study.mapping(change) == initial
    with pytest.raises(ValueError, match="eligible"):
        study.mapping(proof["lineage"]["missing"])


@pytest.mark.parametrize("name,kind", [("split", "split"), ("merged", "merge")])
def test_splitting_or_merging_must_preserve_checks_and_expectations(proof, name, kind):
    after = proof["builds"][name]
    prior = proof["builds"][after["parent"]]
    delta = study.lineage(prior, after)
    assert delta["obligationsPreserved"] and delta["kind"] == kind
    assert delta["retained"] == [499, 500, 501, 502]
    after["rows"][2]["expected"] = 500
    assert not study.lineage(prior, after)["obligationsPreserved"]
    assert study.lineage(prior, after)["expectationChanges"] == [501]


def test_retired_mapping_needs_evidence_before_maintenance(proof):
    rules = proof["rules"]
    assert proof["maintenance"]["replacement"] == "PARCEL-3"
    assert proof["maintenance"]["status"] == "MAINTENANCE REVIEW"
    rules["retired"]["status"] = "active"
    assert study.maintenance(rules, proof["builds"]["merged"]) is None


def test_malformed_parcel_observation_is_not_an_input(proof):
    for raw in (
        "RI_WEIGHT=500,500,800\nprivate",
        "RI_WEIGHT=509,500,800",
        "RI_WEIGHT=500,800,800",
    ):
        suite = ET.fromstring(
            '<testsuite><testcase classname="parcel.PostageTest" name="postage(int, int)[2]"><system-out>'
            + raw
            + "</system-out></testcase></testsuite>"
        )
        with pytest.raises(ValueError):
            study.observations(suite, {}, proof["suites"]["old"])


def test_cli_uses_exact_rename_confirmation(proof, monkeypatch, capsys):
    new = proof["rename"]["proposed"]
    monkeypatch.setattr(
        sys, "argv", ["parcel14", "--review", "renamed", "--confirm-rename", new]
    )
    study.main()
    assert json.loads(capsys.readouterr().out)["mapping"]["mapped"] == new


def test_shipped_studies_are_complete_and_checked_before_execution(tmp_path):
    with ZipFile(io.BytesIO(regression129.package())) as bundle:
        assert len(bundle.namelist()) == 61
        assert bundle.read("parcel/parcel.json") == study.REPORT.read_bytes()
        assert (
            bundle.read("strength/strength.json")
            == regression_strength.REPORT.read_bytes()
        )
        for case in study.INPUTS:
            assert bundle.read("parcel/" + case) == (study.DATA / case).read_bytes()
        for case in ("LoanSweep.java", "RebateSweep.java"):
            assert (
                bundle.read("strength/" + case)
                == (regression_strength.DATA / case).read_bytes()
            )
        bundle.extractall(tmp_path)
    (tmp_path / "parcel.py").write_text("raise RuntimeError('unexpected execution')")
    result = subprocess.run(
        [sys.executable, "-I", "-S", "replay.py", "--offline"],
        cwd=tmp_path,
        check=False,
        capture_output=True,
        timeout=10,
    )
    assert result.returncode != 0 and b"File mismatch" in result.stderr
    assert b"unexpected execution" not in result.stderr
