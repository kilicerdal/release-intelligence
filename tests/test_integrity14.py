"""One malformed JUnit corpus enters native, imported and packaged readers unchanged."""

import io
import json
import runpy
import zipfile
from xml.etree import ElementTree as ET

import pytest

import artifacts
import onboarding
from analysis_engine import ROOT
from assurance import junit as surefire
from assurance.field import project
from assurance.intake import verify
from assurance.intake.evidence import inventory
from assurance.intake.junit import validated_root
from assurance.interop import build
from assurance.rollout import packages
from assurance.suites import native
from scripts import ci_diagnostics, library, regression129, regression_replay
from scripts import verification_contract as contract
from tests.demo_commits14 import demo_commits
from tests.test_verification41 import java_report

ALIASES = {
    "capitalized-failures": ("suite", "Failures"),
    "upper-tests": ("suite", "TESTS"),
    "namespaced-errors": ("suite", "{urn:other}errors"),
    "namespaced-skipped": ("root", "{urn:other}Skipped"),
    "root-errors": ("root", "Errors"),
    "root-missing-canonical": ("root", "TESTS"),
    "disabled": ("suite", "disabled"),
    "skips": ("suite", "skips"),
    "failed-count": ("suite", "failedCount"),
    "alternate-count": ("suite", "error_count"),
    "case-total": ("case", "tests"),
    "divided-name": ("root", "fail-ures"),
    "unicode-counter": ("suite", "Ｆailures"),
}


def northstar(group="API"):
    classname, names = artifacts.SUITES[group]
    root = ET.Element("testsuites")
    suite = ET.SubElement(
        root,
        "testsuite",
        name=classname,
        tests=str(len(names)),
        errors="0",
        failures="0",
        skipped="0",
    )
    for name in sorted(names):
        ET.SubElement(suite, "testcase", name=name, classname=classname, time="0.25")
    return root


@pytest.fixture(scope="module")
def packaged(tmp_path_factory):
    """Read from the produced ZIP so a stale standalone parser fails this matrix."""
    with zipfile.ZipFile(io.BytesIO(regression129.package())) as kit:
        file = kit.extract("replay.py", tmp_path_factory.mktemp("junit-replay"))
    return runpy.run_path(file)["raw_report"]


@pytest.fixture(scope="module")
def comparison(tmp_path_factory):
    repo = tmp_path_factory.mktemp("git-input")
    demo_commits(repo)
    return repo


def malformed(issue):
    report = northstar()
    suite, case = report[0], report[0][0]
    if issue in ALIASES:
        scope, field = ALIASES[issue]
        node = {"suite": suite, "root": report, "case": case}[scope]
        if scope == "root" and issue != "root-missing-canonical":
            node.attrib.update(tests="6", skipped="0", failures="0", errors="0")
        node.set(field, "1")
    elif issue in {
        "status",
        "outcome",
        "result",
        "Status",
        "{urn:other}result",
        "failure",
        "skipped",
    }:
        case.set(issue, "failed")
    elif issue in {"system-out", "system-err", "error", "properties", "failure-body"}:
        parent = ET.SubElement(case, "failure" if issue == "failure-body" else issue)
        ET.SubElement(parent, "failure")
    elif issue == "nested-property":
        properties = ET.SubElement(suite, "properties")
        ET.SubElement(ET.SubElement(properties, "property"), "skipped")
    elif issue == "nested-case":
        ET.SubElement(ET.SubElement(suite, "system-out"), "testcase")
    elif issue == "nested-suite":
        ET.SubElement(ET.SubElement(case, "system-err"), "testsuite")
    elif issue == "unexpected-namespace":
        ET.SubElement(case, "{urn:other}failure")
    elif issue == "suite-error":
        ET.SubElement(suite, "error")
    elif issue == "suite-result":
        suite.set("result", "failed")
    elif issue == "root-failure":
        ET.SubElement(report, "failure")
    elif issue == "two-states":
        ET.SubElement(case, "failure")
        ET.SubElement(case, "error")
    elif issue == "free-text":
        case.text = "failed"
    elif issue == "root-count":
        report.set("errors", "1")
    elif issue == "counter":
        suite.set("tests", "7")
    elif issue == "nonfinite":
        case.set("time", "NaN")
    elif issue == "negative":
        suite.set("time", "-0.1")
    elif issue == "doctype":
        return b"<!DOCTYPE testsuites>" + ET.tostring(report)
    elif issue == "truncated":
        return ET.tostring(report)[:-4]
    else:
        raise ValueError(issue)
    return ET.tostring(report, encoding="utf-8")


@pytest.mark.parametrize(
    "issue",
    [
        *ALIASES,
        "status",
        "outcome",
        "result",
        "Status",
        "{urn:other}result",
        "failure",
        "skipped",
        "system-out",
        "system-err",
        "error",
        "properties",
        "failure-body",
        "nested-property",
        "nested-case",
        "nested-suite",
        "unexpected-namespace",
        "suite-error",
        "suite-result",
        "root-failure",
        "two-states",
        "free-text",
        "root-count",
        "counter",
        "nonfinite",
        "negative",
        "doctype",
        "truncated",
    ],
)
def test_same_corruption_rejected_before_reader_specific_work(
    tmp_path, monkeypatch, packaged, comparison, issue
):
    monkeypatch.chdir(comparison)
    body = malformed(issue)
    text = body.decode()
    report = tmp_path / "TEST-sample.xml"
    report.write_bytes(body)
    with pytest.raises(ValueError) as invalid:
        validated_root(body)
    # Require the same failure as the grammar, not a later project/suite mismatch.
    readers = {
        "Northstar API": lambda: artifacts.parse_suite("API", body, {}),
        "Northstar browser": lambda: artifacts.parse_suite("Browser", body, {}),
        "Parcel": lambda: onboarding.prepare(
            ROOT / "examples/parcel/project.json", report
        ),
        "Surefire": lambda: surefire.prepare(
            ROOT / "examples/java/project.json", report, tmp_path / "no-sidecar"
        ),
        "verification": lambda: contract.read_cases([report]),
        "retained Java": lambda: contract.retain_java([report], tmp_path),
        "Playwright": lambda: contract.browser_matrix(report),
        "diagnostics": lambda: ci_diagnostics.failed_cases(report, False),
        "intake": lambda: inventory(text),
        "CLI project": lambda: project.snapshot(
            "example/sample", ["HEAD~1", "HEAD"], [("HEAD", report)]
        ),
        "installed upstream": lambda: verify.normalize(report),
        "package replay": lambda: packages.normalize(report, "certifi"),
        "Maven and Gradle": lambda: build.aggregate(tmp_path),
        "property results": lambda: build.verify_draws(report),
        "native suite": lambda: native.parse("pytest", [report], {}),
        "library": lambda: library.packet({}, text, "a" * 40, []),
        "replay": lambda: regression_replay.raw_report(body, 0),
        "standalone": lambda: packaged(body, 0),
    }
    for reader, check in readers.items():
        with pytest.raises((ValueError, RuntimeError)) as error:
            check()
        reason = error.value.__cause__ or error.value
        assert str(reason) == str(invalid.value), reader
    assert not (tmp_path / "java.xml").exists()


@pytest.mark.parametrize("group", ["API", "Browser"])
def test_original_northstar_reports_still_accept_text_and_cdata(group):
    report = northstar(group)
    ET.SubElement(report[0][0], "system-out").text = "<failure/> is diagnostic text"
    actual = artifacts.parse_suite(group, ET.tostring(report), {})
    assert len(actual) == len(artifacts.SUITES[group][1])
    assert all(row["status"] == "passed" for row in actual)


def test_native_java_proofs_and_parcel_routes_survive_validation(tmp_path):
    java_report(tmp_path, False)
    run, _, _ = surefire.prepare(
        ROOT / "examples/java/project.json",
        tmp_path / "surefire-reports/TEST-ri.SettlementTest.xml",
        tmp_path / "assertions.json",
    )
    assert run["complete"] and len(run["tests"]) == 4
    path = ROOT / "examples/parcel/project.json"
    config = json.loads(path.read_bytes())
    root = ET.Element("testsuites")
    suite = ET.SubElement(
        root,
        "testsuite",
        tests="2",
        timestamp="2026-02-01T00:00:00Z",
        errors="0",
        skipped="0",
        failures="0",
    )
    for rule in config["requirements"]:
        case = ET.SubElement(
            suite,
            "testcase",
            classname=config["classname"],
            name=rule["tests"][0],
            time="0.1",
        )
        ET.SubElement(
            ET.SubElement(case, "properties"),
            "property",
            name="route",
            value=config["route"],
        )
    report = tmp_path / "parcel.xml"
    report.write_bytes(ET.tostring(root))
    assert onboarding.prepare(path, report)[0]["complete"]


def test_native_ci_keeps_long_runner_names_and_its_larger_size_limit(tmp_path):
    suite = ET.Element("testsuite", name="pytest", tests="700")
    for n in range(700):
        ET.SubElement(
            suite,
            "testcase",
            name="test_" + str(n) + "[param::" + "x" * 350 + "]",
            classname="tests.sample",
        )
    path = tmp_path / "large.xml"
    body = ET.tostring(suite)
    path.write_bytes(body)
    assert len(body) > 256_000 and contract.counts([path])["tests"] == 700
    with pytest.raises(ValueError, match="byte limit"):
        inventory(body.decode())
