"""Keep all ten local executions distinct and the downloaded evidence replayable."""

import io
import json
import subprocess
import sys
from xml.etree import ElementTree as ET
from zipfile import ZipFile

import pytest

from assurance.intake.evidence import Packet, inventory
from assurance.rollout.cli import impact
from assurance.rollout.policy import enforcement_code
from scripts import regression129 as investigation
from scripts import regression_replay as replay
from scripts import regression_strength as strength


@pytest.mark.parametrize("case", replay.SCENARIOS, ids=lambda case: case.key)
def test_missing_and_failed_checks_block_for_different_reasons(case):
    data = investigation.checked(investigation.inputs(case), case)
    baseline, candidate, control, failed, repaired = data["runs"]
    assert [row["id"] for row in data["runs"]] == list(replay.ORDER)
    assert [row["mavenExit"] for row in data["runs"]] == [0, 0, 0, 1, 0]
    assert [row["gateExit"] for row in data["runs"]] == [None, 1, None, 1, 3]
    assert len({row["revision"] for row in data["runs"]}) == 3
    assert candidate["revision"] == failed["revision"]
    assert baseline["revision"] == control["revision"]
    assert baseline["testSourceSha256"] == candidate["testSourceSha256"]
    assert (
        control["testSourceSha256"]
        == failed["testSourceSha256"]
        == repaired["testSourceSha256"]
    )
    assert baseline["testSourceSha256"] != control["testSourceSha256"]
    assert baseline["assertion"] is candidate["assertion"] is None
    assert (
        control["assertion"]
        == repaired["assertion"]
        == {"expected": case.expected, "actual": case.expected, "test": case.identity}
    )
    assert failed["assertion"] == {
        "expected": case.expected,
        "actual": case.wrong,
        "test": case.identity,
    }
    assert candidate["diagnostic"]["blockers"] == [case.key + " has missing evidence"]
    assert failed["diagnostic"]["blockers"] == [case.key + " has failure evidence"]
    assert repaired["diagnostic"]["blockers"] == []
    assert repaired["decision"] == "MAPPED CHECKS PASSED"
    for row in [candidate, failed, repaired]:
        packet = Packet.model_validate(row["packet"])
        diagnostic = impact(packet, {case.source: case.line})
        diagnostic["exitCode"] = enforcement_code(diagnostic["decision"])
        assert diagnostic == row["diagnostic"]
        assert row["revision"] == packet.revision
        assert row["tests"] == inventory(packet.report)
        assert diagnostic["decision"] == row["decision"]
        assert row["boundary"] == row["tests"].get(data["test"], "missing")


def test_calendar_controls_use_ordinary_and_ending_dates():
    data = investigation.checked(investigation.inputs())
    assert {x["date"] for x in data["dates"]} == {
        "2028-06-14",
        "2028-04-30",
        "2028-12-31",
        "2028-02-29",
    }
    assert all(
        (r["baseline"], r["candidate"], r["repair"]) == (False, True, False)
        for r in data["dates"]
    )


def test_rebate_generation_uses_integer_half_up_and_rejects_different_rules():
    case = replay.REBATE
    rule = json.loads(investigation.inputs(case)["contract.json"])
    source = replay.generated(rule, [case.identity], case)
    assert "Rebate.cents(105)" in source and "assertEquals(11, actual" in source
    assert "BigDecimal" not in source
    for change in (
        {"percent": 10.0},
        {"purchaseCents": 104},
        {"rounding": "HALF_EVEN"},
    ):
        with pytest.raises(ValueError, match="half-cent"):
            replay.generated({**rule, **change}, [case.identity], case)
    with pytest.raises(ValueError, match="gap"):
        replay.generated(rule, [replay.IDENTITY], case)


def test_editor_messages_preserve_test_identities_by_reason():
    report = investigation.checked(investigation.inputs())
    packet = Packet.model_validate(report["runs"][1]["packet"])
    names = ["absent", "failed", "skipped", "unavailable", "another"]
    packet.policy.requirements[0].tests = ["suite::" + name for name in names]
    packet.report = (
        '<testsuite tests="4">'
        + "".join(
            f'<testcase classname="suite" name="{name}"><{state}/></testcase>'
            for name, state in zip(
                names[1:], ["failure", "skipped", "error", "error"], strict=True
            )
        )
        + "</testsuite>"
    )
    findings = impact(packet, {replay.SOURCE: 7})["findings"]
    assert [(item["message"].split(" · ")[-1], item["tests"]) for item in findings] == [
        ("1 missing test", ["suite::absent"]),
        ("1 failed assertion", ["suite::failed"]),
        ("1 skipped test", ["suite::skipped"]),
        ("2 execution errors", ["suite::unavailable", "suite::another"]),
    ]
    assert all(item["line"] == 7 and item["severity"] == "error" for item in findings)


@pytest.mark.parametrize("case", replay.SCENARIOS, ids=lambda case: case.key)
def test_sanitized_failure_must_match_the_captured_value_and_junit_assertion(case):
    node = ET.Element("testcase")
    capture = ET.SubElement(node, "system-out")
    capture.text = "RI_OBSERVED=" + json.dumps(case.wrong)
    message = f"{case.message} ==> expected: <{json.dumps(case.expected)}> but was: <{json.dumps(case.wrong)}>"
    f = ET.SubElement(
        node, "failure", type="org.opentest4j.AssertionFailedError", message=message
    )
    assert replay.read_assertion(node, case, True)["actual"] == case.wrong
    f.set("message", message + " private text")
    with pytest.raises(ValueError, match="assertion"):
        replay.read_assertion(node, case, True)
    f.set("message", message)
    for value in ("", "1", "null", json.dumps(case.expected), "true\nextra log"):
        capture.text = "RI_OBSERVED=" + value
        with pytest.raises(ValueError, match="Observed"):
            replay.read_assertion(node, case, True)


def test_template_uses_the_rule_and_rejects_an_unknown_gap():
    inputs = investigation.inputs()
    original = inputs["LoanTest.java"]
    contract = json.loads(inputs["contract.json"])
    assert b"dueDayIsInclusive" not in original
    method = replay.generated(contract, [replay.IDENTITY])
    assert (
        "actual = tested.overdue(onTime)" in method
        and "assertFalse(actual" in method
        and "LocalDate.of(2028, 2, 29)" in method
    )
    other = {**contract, "due": "2029-01-30", "lastOnTime": "2029-01-30"}
    assert "LocalDate.of(2029, 1, 30)" in replay.generated(other, [replay.IDENTITY])
    with pytest.raises(ValueError, match="incomplete"):
        replay.extend(replay.extend(original, method), method)
    with pytest.raises(ValueError, match="gap"):
        replay.generated(contract, [])
    with pytest.raises(ValueError, match="inclusive"):
        replay.generated({**contract, "lastOnTime": "2028-02-28"}, [replay.IDENTITY])


def test_evidence_download_rejects_source_and_report_drift(monkeypatch, tmp_path):
    changed = investigation.inputs()
    changed["candidate/Loan.java"] = changed["repair/Loan.java"]
    with pytest.raises(ValueError, match="inputs changed"):
        investigation.checked(changed)
    saved = json.loads(investigation.REPORT.read_bytes())
    failed = next(row for row in saved["runs"] if row["id"] == "regression")
    assert failed["tests"][replay.IDENTITY] == "failure"
    failed["tests"][replay.IDENTITY] = "passed"
    changed_path = tmp_path / "edited.json"
    changed_path.write_bytes(investigation.encoded(saved))
    monkeypatch.setattr(investigation, "REPORT", changed_path)
    with pytest.raises(ValueError, match="investigation changed"):
        investigation.package()


def test_download_is_deterministic_and_self_contained(tmp_path, monkeypatch):
    def forbidden(*args, **kwargs):
        pytest.fail("Serving the investigation should never start a subprocess")

    with monkeypatch.context() as local:
        local.setattr(subprocess, "run", forbidden)
        raw = investigation.package()
        assert raw == investigation.package()
    with ZipFile(io.BytesIO(raw)) as bundle:
        assert bundle.testzip() is None
        assert set(bundle.namelist()) == replay.EVIDENCE | {"SHA256SUMS"}
        assert b"+        return !today.isBefore(dueDate);" in bundle.read(
            "candidate.diff"
        )
        assert b"+    @Test void dueDayIsInclusive()" in bundle.read("generated.diff")
        assert b"+        return today.isAfter(dueDate);" in bundle.read("repair.diff")
        assert b'<failure expected="false" actual="true"' in bundle.read(
            "regression/junit.xml"
        )
        assert b'<failure expected="11" actual="10"' in bundle.read(
            "rebate/regression/junit.xml"
        )
        for case in replay.SCENARIOS:
            record = json.loads(bundle.read(case.report))
            assert record["requirement"] == case.key
            for row in record["runs"]:
                xml = bundle.read(case.prefix + row["id"] + "/junit.xml").decode()
                assert inventory(xml) == row["tests"]
                if row["id"] in replay.REVIEWED:
                    assert row["packet"]["report"] == xml
        assert b"<failure" not in bundle.read("repair/junit.xml")
        assert bundle.read("regression.json") == investigation.REPORT.read_bytes()
        for name in bundle.namelist():
            if not name.endswith(("junit.xml", ".json")):
                continue
            assert not any(
                key in bundle.read(name)
                for key in (
                    b"java.class.path",
                    b"sun.java.command",
                    b"<properties>",
                    b"<system-out>",
                )
            )
        bundle.extractall(tmp_path)
    replay.verify_files(tmp_path)
    (tmp_path / "generated/LoanTest.java").write_bytes(b"changed")
    # The extracted script must detect the edit before invoking Git or Maven.
    attempt = subprocess.run(
        [sys.executable, "-I", "-S", str(tmp_path / "replay.py"), "--offline"],
        cwd=tmp_path,
        env={"PATH": ""},
        capture_output=True,
        check=False,
    )
    assert attempt.returncode and b"File mismatch" in attempt.stderr
    (tmp_path / "SHA256SUMS").write_bytes(b"")
    with pytest.raises(ValueError, match="Incomplete"):
        replay.verify_files(tmp_path)


def test_offline_archive_creation_never_replaces_an_existing_file(
    tmp_path, monkeypatch
):
    path = tmp_path / "existing.zip"
    path.write_bytes(b"review")
    monkeypatch.setattr(sys, "argv", ["regression129", "--check", "--out", str(path)])
    with pytest.raises(FileExistsError):
        investigation.main()
    assert path.read_bytes() == b"review"


def test_git_isolation_drops_callers_repository_and_maven_arguments():
    env = replay.environment(
        {
            "PATH": "here",
            "GIT_DIR": "project",
            "GIT_INDEX_FILE": "index",
            "GIT_CONFIG_COUNT": "5",
            "MAVEN_ARGS": "-DskipTests",
        }
    )
    assert env["PATH"] == "here" and env["GIT_TERMINAL_PROMPT"] == "0"
    assert not set(env) & {
        "GIT_DIR",
        "GIT_INDEX_FILE",
        "GIT_CONFIG_COUNT",
        "MAVEN_ARGS",
    }


@pytest.mark.parametrize(
    "xml",
    [
        '<testsuite tests="0" failures="0" errors="0" skipped="0"/>',
        '<testsuite><testcase classname="library.LoanTest" name="dueDayIsInclusive"><failure type="Other"/></testcase></testsuite>',
        '<testsuite><testcase classname="x" name="a"><skipped/></testcase></testsuite>',
        '<testsuite><testcase classname="x" name="a"/><testcase classname="x" name="a"/></testsuite>',
    ],
)
def test_build_failure_is_not_proof_of_the_regression(tmp_path, monkeypatch, xml):
    def fake(*args, **kwargs):
        reports = tmp_path / "target/surefire-reports"
        reports.mkdir(parents=True)
        (reports / "TEST-loan.xml").write_text(xml)
        return subprocess.CompletedProcess(args, 1)

    monkeypatch.setattr(subprocess, "run", fake)
    with pytest.raises(ValueError):
        replay.compile_run(tmp_path, {}, True, None)


def test_fresh_builds_cannot_reuse_a_previous_report(tmp_path):
    (tmp_path / "target").mkdir()
    with pytest.raises(ValueError, match="reused"):
        replay.compile_run(tmp_path, {}, True, None)


@pytest.fixture(scope="module")
def standalone_parser(tmp_path_factory):
    """Exercise the code actually delivered in the ZIP, including its inlined parser."""
    import runpy

    with ZipFile(io.BytesIO(investigation.package())) as z:
        script = z.extract("replay.py", tmp_path_factory.mktemp("standalone-junit"))
    return runpy.run_path(script)["raw_report"]


def surefire(case):
    return (
        '<testsuite tests="1" errors="0" failures="0" skipped="0">'
        '<testcase classname="library.LoanTest" name="earlyReturn" '
        + case
        + "</testcase></testsuite>"
    )


@pytest.mark.parametrize(
    "xml",
    [
        surefire('status="skipped">'),
        surefire('outcome="failure">'),
        surefire('result="error">'),
        surefire(">").replace("</testsuite>", "<error/></testsuite>"),
        surefire("><system-out><failure/></system-out>"),
        surefire("><system-err><skipped/></system-err>"),
        surefire("><properties><error/></properties>"),
        surefire("><failure/><error/>"),
        surefire("><failure/>"),
        surefire("><skipped/>"),
        surefire("><unknown/>"),
        surefire('time="NaN">'),
        surefire(">failed"),
        surefire(">").replace('tests="1"', 'tests="0"'),
        "<!DOCTYPE testsuite>" + surefire(">"),
        surefire("><system-out>" + "x" * 256000 + "</system-out>"),
    ],
    ids=[
        "status",
        "outcome",
        "result",
        "suite-error",
        "hidden-failure",
        "hidden-skip",
        "hidden-error",
        "double-result",
        "failure-count",
        "skip-count",
        "unknown",
        "duration",
        "free-text",
        "case-count",
        "doctype",
        "oversize",
    ],
)
def test_raw_import_and_both_replays_reject_conflicting_evidence(
    xml, standalone_parser
):
    with pytest.raises(ValueError) as reason:
        inventory(xml)
    for parser in (replay.raw_report, standalone_parser):
        with pytest.raises(ValueError) as error:
            parser(xml.encode(), 0)
        assert str(error.value) == str(reason.value)


def test_surefire_validates_before_discarding_raw_properties(tmp_path, monkeypatch):
    def fake(*args, **kwargs):
        reports = tmp_path / "target/surefire-reports"
        reports.mkdir(parents=True)
        (reports / "TEST-loan.xml").write_text(surefire('status="skipped">'))
        return subprocess.CompletedProcess(args, 0)

    monkeypatch.setattr(subprocess, "run", fake)
    with pytest.raises(ValueError, match="Ambiguous"):
        replay.compile_run(tmp_path, {}, True, None)


def test_replay_requires_exact_surefire_outcomes_after_import_checks(standalone_parser):
    xml = surefire('time="0.001"><system-out>debug</system-out>')
    for parser in (replay.raw_report, standalone_parser):
        assert (
            inventory(xml)
            == parser(xml.encode(), 0)[1]
            == {"library.LoanTest::earlyReturn": "passed"}
        )
        for raw, code in [
            (xml, 1),
            (xml.replace('errors="0" ', ""), 0),
            ("<testsuites>" + xml + "</testsuites>", 0),
        ]:
            assert inventory(raw) == inventory(xml)
            with pytest.raises(ValueError, match="Maven outcome"):
                parser(raw.encode(), code)


@pytest.mark.parametrize("case", replay.SCENARIOS, ids=lambda case: case.key)
def test_only_the_assertion_changes_mutant_detection(case):
    files = investigation.inputs(case)
    original = investigation.checked(files, case)
    proof = strength.checked()["cases"][case.key]
    strong, weak = proof["strong"], proof["weak"]
    assert strong["method"] == original["generated"]
    assert weak["method"] == strength.remove_assertion(strong["method"])
    assert "assert" not in weak["method"] and "RI_OBSERVED=" in weak["method"]
    assert proof["test"] == original["test"] == case.identity
    for variant, classification in [(strong, "DETECTED"), (weak, "SURVIVED")]:
        suite = replay.extend(files[case.name + "Test.java"], variant["method"], case)
        assert replay.sha(suite) == variant["testSourceSha256"]
        runs = variant["runs"]
        assert strength.classify(runs) == variant["classification"] == classification
        assert [row["actual"] for row in runs] == [
            case.expected,
            case.wrong,
            case.expected,
        ]
        assert [row["revision"] for row in runs] == [
            row["revision"] for row in original["runs"][2:]
        ]
        assert [row["mavenExit"] for row in runs] == [0, int(variant is strong), 0]
        for row in runs:
            assert (
                row["failed"] == int(row["boundary"] == "failure") == row["mavenExit"]
            )
            assert row["passed"] + row["failed"] == 3
    with pytest.raises(ValueError, match="single final assertion"):
        strength.remove_assertion(weak["method"])


@pytest.mark.parametrize(
    "index,status", [(0, "failure"), (1, "skipped"), (1, "error"), (2, "failure")]
)
def test_mutation_comparison_requires_valid_controls(index, status):
    rows = strength.checked()["cases"]["LOAN-14"]["strong"]["runs"]
    rows[index]["boundary"] = status
    with pytest.raises(ValueError):
        strength.classify(rows)


def test_sweep_distinguishes_half_even_from_half_down():
    proof = strength.checked()
    rows = proof["rounding"]
    assert [
        (r["purchaseCents"], r["halfUp"], r["halfEven"], r["halfDown"]) for r in rows
    ] == [
        (104, 10, 10, 10),
        (105, 11, 10, 10),
        (106, 11, 11, 11),
        (115, 12, 12, 11),
    ]
    assert proof["cases"]["REBATE-7"]["sweep"] == {
        "observations": 10001,
        "baseline": 0,
        "candidate": 500,
        "repair": 0,
        "halfDown": 1000,
    }
    assert proof["cases"]["LOAN-14"]["sweep"] == {
        "observations": 1098,
        "baseline": 0,
        "candidate": 366,
        "repair": 0,
    }
    for case in proof["cases"].values():
        hashes = case["observationsSha256"]
        assert hashes["baseline"] == hashes["repair"] != hashes["candidate"]


def test_rebate_sweep_rejects_an_error_moved_to_a_different_purchase():
    lines = [f"{n} {round(n / 10)}" for n in range(10001)]
    assert strength.check_rebates(lines, "candidate")[0] == 500
    lines[105:107] = ["105 11", "106 10"]
    with pytest.raises(ValueError, match="rebate errors"):
        strength.check_rebates(lines, "candidate")


def test_calendar_sweep_rejects_one_substituted_date():
    from datetime import date, timedelta

    days = [date(2028, 1, 1) + timedelta(days=i) for i in range(366)]
    lines = [
        f"{d} {d + timedelta(days=n)} {str(n >= 0).lower()}"
        for d in days
        for n in (-1, 0, 1)
    ]
    assert strength.check_calendar(lines, "candidate") == 366
    lines[0] = lines[3]
    with pytest.raises(ValueError, match="calendar input"):
        strength.check_calendar(lines, "candidate")


def test_strength_record_and_sweep_sources_are_pinned(tmp_path, monkeypatch):
    path = tmp_path / "strength.json"
    path.write_bytes(strength.REPORT.read_bytes() + b" ")
    with monkeypatch.context() as patch:
        patch.setattr(strength, "REPORT", path)
        with pytest.raises(ValueError, match="study changed"):
            strength.checked()
    (tmp_path / "LoanSweep.java").write_text("changed")
    monkeypatch.setattr(strength, "DATA", tmp_path)
    with pytest.raises(ValueError, match="Sweep source changed"):
        strength.checked()
