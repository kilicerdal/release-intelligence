"""Small, countable fixtures for exercising the verification contract."""

import hashlib
from xml.etree import ElementTree as ET

from assurance import benchmarks
from scripts import retained_reports as reports
from scripts import verification_contract as contract


def store_results(run, mode, blob=b"fixture", revision="0" * 64):
    checks = {name: {"exit": 0} for name in contract.REQUIRED[mode]}
    (run / "pytest.xml").write_text(
        '<testsuite name="pytest" tests="1"><testcase classname="tests.private" name="boundary"/></testsuite>'
    )
    if "java" in checks:
        source = run / "source.xml"
        cases = ET.Element("testsuites")
        for cls in (
            "ri.LegacyReceiptTest",
            "ri.SettlementTest",
            "ri.CompatibilityTest",
        ):
            row = ET.SubElement(cases, "testsuite", name=cls, tests="1")
            ET.SubElement(row, "testcase", classname=cls, name="private_case")
        source.write_bytes(ET.tostring(cases))
        if not (run / "java.xml").exists():
            contract.retain_java([source], run)
        root = ET.Element("testsuites")
        for project in ("api", "chromium", "firefox", "webkit"):
            spec = "contracts.spec.ts" if project == "api" else "site.spec.ts"
            suite = ET.SubElement(
                root, "testsuite", hostname=project, name=spec, tests="1"
            )
            ET.SubElement(suite, "testcase", classname=spec, name="private browser")
        (run / "playwright.xml").write_bytes(ET.tostring(root))
        (run / "evidence.zip").write_bytes(blob)
        checks["seed"]["evidence_sha256"] = hashlib.sha256(blob).hexdigest()
        checks["production-smoke"]["revision"] = revision
    store_reports(run, checks)
    for name in contract.SUITES:
        if name in checks:
            checks[name].update(contract.suite_record(name, run / (name + ".xml")))
    data = {"mode": mode, "passed": True, "checks": checks}
    (run / "summary.json").write_bytes(contract.encoded(data))
    return data


def store_reports(run, checks):
    """Offline verification fixtures reuse the published, synthetic control records."""
    data = {}
    if "accessibility" in checks:
        data["accessibility"] = [
            {"theme": t, "width": w, "route": v, "issues": [], "incomplete": []}
            for t, w, v in reports.inventory("dashboard")
        ]
        data["portable"] = {
            "log": [
                {
                    "theme": t,
                    "width": w,
                    "dest": v,
                    "overflow": 0,
                    "violations": [],
                    "incomplete": [],
                }
                for t, w, v in reports.inventory("portable")
            ],
            "requests": [],
            "errors": [],
        }
        for stage in ("contrast", "portable-contrast"):
            data[stage] = [
                {"theme": t, "width": w, "url": v, "values": []}
                for t, w, v in reports.inventory(stage)
            ]
        data["java-mutations"] = benchmarks.PIT.read_bytes()
        data["python-mutations"] = reports.reference("v4/properties.json")
        data["scale"] = reports.reference("benchmarks/report.json")
        data["scale"]["sources"] = benchmarks.fingerprints()
        data["engineering"] = reports.reference("engineering/report.json")
    if "recovery" in checks:
        data["recovery"] = reports.reference("v4/drill.json")
    for stage, material in data.items():
        raw = material if isinstance(material, bytes) else contract.encoded(material)
        (run / reports.FILES[stage]).write_bytes(raw)
        checks[stage]["report_sha256"] = hashlib.sha256(raw).hexdigest()
