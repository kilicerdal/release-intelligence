"""Guard the distinction between red test evidence and a broken collection."""

import json
import shutil
from datetime import UTC, datetime
from xml.etree import ElementTree as ET

import pytest

import analysis_engine
import server
from analysis_engine import ROOT, digest
from assurance import gates, junit, runner
from assurance.replay import prepare
from scripts.verify import environment


def test_demo_ignores_unrelated_database_and_verification_ignores_all_overrides(
    monkeypatch,
):
    calls = []

    def capture(*args, **kwargs):
        calls.append((args, kwargs))

    monkeypatch.setattr(analysis_engine.psycopg, "connect", capture)
    monkeypatch.delenv("RI_DATABASE_URL", raising=False)
    monkeypatch.setenv("DATABASE_URL", "postgresql://other@unrelated/other")
    analysis_engine.connect()
    assert calls == [
        (
            (),
            {
                "host": str(ROOT / ".local/pg"),
                "port": 5432,
                "dbname": "postgres",
                "user": "reviewer",
            },
        )
    ]
    target = "postgresql://reviewer@db:5432/reviewer"
    monkeypatch.setenv("RI_DATABASE_URL", target)
    analysis_engine.connect()
    assert calls[-1] == ((target,), {})
    monkeypatch.setenv("PGHOST", "other")
    assert not {"RI_DATABASE_URL", "DATABASE_URL", "PGHOST"} & environment().keys()
    monkeypatch.setenv("RI_DATABASE_URL", "postgresql:///other")
    with pytest.raises(ValueError, match="explicit"):
        analysis_engine.connect()
    assert len(calls) == 2


def java_report(path, failure):
    metadata = json.loads((ROOT / "examples/java/project.json").read_bytes())
    data, _ = prepare("repaired")
    proofs = {item["name"]: item["proof"] for item in data["tests"]}
    suite = ET.Element(
        "testsuite",
        name=metadata["classname"],
        tests="4",
        failures=str(int(failure)),
        errors="0",
        skipped="0",
    )
    side = {
        "version": 1,
        "revision": digest(),
        "suite_revision": junit.current_suite(),
        "endpoint": "/repaired/accounts",
        "ended": datetime.now(UTC).isoformat(),
        "proofs": [],
    }
    for i, (raw, name) in enumerate(metadata["mapping"].items()):
        node = ET.SubElement(
            suite, "testcase", classname=metadata["classname"], name=raw, time="0.1"
        )
        proof = proofs[name]
        if i == 0 and failure:
            ET.SubElement(node, "failure")
            proof["balance"] = 95000
        ET.SubElement(
            node, "system-out"
        ).text = f"RI-PROOF {digest()} {junit.current_suite()} {json.dumps(proof)}"
        side["proofs"].append(proof)
    (path / "surefire-reports").mkdir()
    (path / "surefire-reports/TEST-ri.SettlementTest.xml").write_bytes(
        ET.tostring(suite)
    )
    (path / "assertions.json").write_text(json.dumps(side))


def parcel_report(path, failure):
    root = ET.parse(ROOT / ".local/parcel.xml")
    suite = root.find("testsuite")
    suite.set("timestamp", datetime.now(UTC).isoformat())
    if failure:
        suite.set("failures", "1")
        ET.SubElement(suite.find("testcase"), "failure")
    root.write(path / "parcel.xml")


@pytest.mark.parametrize(
    ("suite", "project"), [("java", "java-payments"), ("parcel", "parcel")]
)
def test_green_then_red_then_interrupted(db, monkeypatch, tmp_path, suite, project):
    shutil.copytree(
        ROOT / "examples" / suite,
        tmp_path / "examples" / suite,
        ignore=shutil.ignore_patterns("target"),
    )
    monkeypatch.setattr(runner, "ROOT", tmp_path)
    paths = set()
    for mode, code, expected in [
        ("green", 0, "Ready"),
        ("red", 1, "Needs review"),
        ("interrupted", 130, "Insufficient evidence"),
        ("missing", 17, "Insufficient evidence"),
        ("malformed", 1, "Insufficient evidence"),
        ("stale", 1, "Insufficient evidence"),
    ]:

        def run(name, path, mode=mode, code=code):
            assert name == suite and path not in paths
            paths.add(path)
            if mode == "interrupted":
                raise KeyboardInterrupt
            if mode == "missing":
                return code
            if name == "java":
                java_report(path, mode == "red")
                report = path / "assertions.json"
            else:
                parcel_report(path, mode == "red")
                report = path / "parcel.xml"
            if mode == "malformed":
                report.write_text("invalid")
            if mode == "stale":
                report.write_text(
                    report.read_text().replace(
                        datetime.now(UTC).date().isoformat(), "2000-01-01"
                    )
                )
            return code

        monkeypatch.setattr(runner, "execute", run)
        assert runner.run(suite) == code
        report = server.assessment(project=project)
        assert report["status"] == expected
        assert len(report["rows"]) == 2
        if mode == "green":
            first = report["id"]
            if suite == "java":
                assert report["provenance"]["endpoint"] == "/repaired/accounts"
                with monkeypatch.context() as tmp:
                    tmp.setattr(junit, "current_suite", lambda: "changed")
                    assert server.assessment(first)["status"] == "Insufficient evidence"
        else:
            assert report["id"] > first
            assert server.assessment(first)["archived"]
        if mode == "red":
            assert len(report["failures"]) == 1
        if mode == "stale":
            assert "timestamp" in report["issues"][0]


@pytest.mark.parametrize(
    "file", ["pom.xml", "src/test/java/ri/SettlementTest.java", "project.json"]
)
def test_java_source_and_config_freshness(file, tmp_path, monkeypatch):
    original = junit.current_suite()
    folder = tmp_path / "examples/java"
    shutil.copytree(
        ROOT / "examples/java", folder, ignore=shutil.ignore_patterns("target")
    )
    monkeypatch.setattr(junit, "ROOT", tmp_path)
    assert junit.current_suite() == original
    path = folder / file
    path.write_bytes(path.read_bytes() + b"\n")
    assert junit.current_suite() != original


def test_mutation_and_recovery_gates_reject_regressions(tmp_path):
    directory = ROOT / "evaluation/v4"
    xml = ET.parse(directory / "pit.xml")
    xml.find("mutation").set("status", "SURVIVED")
    bad = tmp_path / "mutations.xml"
    xml.write(bad)
    with pytest.raises(ValueError, match="Java mutations"):
        gates.pit(bad)
    mutants = json.loads((directory / "properties.json").read_bytes())
    mutants["results"][0]["status"] = "Survived"
    with pytest.raises(ValueError, match="Python mutations"):
        gates.python_mutants(mutants)
    drill = json.loads((directory / "drill.json").read_bytes())
    drill["migration"]["recovered"] = {}
    with pytest.raises(ValueError, match="Recovery"):
        gates.recovery(drill)
