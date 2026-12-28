"""Shared verification contract for local and hosted runs."""

import hashlib
import json
import re
import sys
from pathlib import Path
from xml.etree import ElementTree as ET

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from assurance.intake.junit import outcome as junit_outcome
from assurance.intake.junit import validated_root
from scripts import check_executions
from scripts import retained_reports as reports

COMMON = frozenset(
    [
        "doctor",
        "adjudication",
        "challenge",
        "blind-first",
        "lint",
        "format",
        "dependencies",
        "prettier",
        "studio",
        "arena",
        "signals",
        "independent",
        "contract-study",
        "adversarial",
        "benchmarks",
        "trials",
        "public-review",
        "intake",
        "ledger",
        "research",
        "showcase",
        "rollout",
        "advice",
        "blind",
        "history",
        "systems",
        "suites",
        "field",
        "counsel",
        "reviewer-study",
        "research-sweep",
        "routes",
        "typescript",
        "pytest",
    ]
)
FULL = COMMON | frozenset(
    [
        "build",
        "postgres",
        "production-smoke",
        "seed",
        "ledger-live",
        "interop-live",
        "library",
        "java-regression",
        "history-browser",
        "systems-live",
        "suites-live",
        "intake-live",
        "java",
        "playwright",
        "accessibility",
        "contrast",
        "portable",
        "portable-contrast",
        "restore",
        "stop-postgres",
        "java-mutations",
        "python-mutations",
        "mcp",
        "redis",
        "engineering",
        "scale",
        "recovery",
    ]
)
CI = FULL - {"recovery"}
BROWSERS = frozenset(
    {"build", "postgres", "production-smoke", "seed", "playwright", "stop-postgres"}
)
REQUIRED = {
    "ci": CI,
    "quick": COMMON,
    "full": FULL,
    "browsers": BROWSERS,
    "recovery": frozenset({"recovery"}),
}
STAGES = FULL | {"setup", "cleanup"}
SUITES = ("pytest", "java", "playwright")
MAX_BYTES = 32 * 1024**2


def browser_matrix(report):
    """Match file and test names across engines, even when totals are equal."""
    browsers = ("chromium", "firefox", "webkit")
    cases = {project: set() for project in (*browsers, "api")}
    try:
        root = xml_root(report)
    except ValueError as exc:
        raise RuntimeError("Incomplete or ambiguous Playwright report") from exc
    for suite in root.iter("testsuite"):
        engine = suite.get("hostname")
        if engine not in cases:
            raise RuntimeError(f"Unexpected Playwright project: {engine}")
        tests = suite.findall("testcase")
        if len(tests) != int(suite.attrib["tests"]):
            raise RuntimeError(f"Incomplete Playwright report for {engine}")
        for test in tests:
            key = (suite.attrib["name"], test.attrib["name"])
            if key in cases[engine]:
                raise RuntimeError(f"Duplicate Playwright case in {engine}: {key}")
            cases[engine].add(key)
    if not cases["chromium"] or any(cases[b] != cases["chromium"] for b in browsers):
        raise RuntimeError("Playwright engines did not run the same set of tests")
    if not cases["api"] or cases["api"] & cases["chromium"]:
        raise RuntimeError("Missing or duplicated API-only tests in Playwright report")
    return {project: len(tests) for project, tests in cases.items()}


def regular(path):
    if (
        path.is_symlink()
        or not path.is_file()
        or not 0 < path.stat().st_size <= MAX_BYTES
    ):
        raise ValueError("Invalid verification report")
    with path.open("rb") as stream:
        body = stream.read(MAX_BYTES + 1)
    if not 0 < len(body) <= MAX_BYTES:
        raise ValueError("Unexpected report length")
    return body


def read_json(path):
    return decode_json(regular(path))


def decode_json(body):
    def unique(pairs):
        data = dict(pairs)
        if len(pairs) != len(data):
            raise ValueError("Ambiguous verification report")
        return data

    def invalid(_):
        raise ValueError("Non-finite number in verification report")

    return json.loads(body, object_pairs_hook=unique, parse_constant=invalid)


def xml_root(path):
    return validated_root(regular(path), max_bytes=MAX_BYTES)


def encoded(data):
    return (json.dumps(data, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()


def fingerprint(data):
    return hashlib.sha256(encoded(data)).hexdigest()


def summarize(outcomes):
    return {
        "tests": len(outcomes),
        "failures": outcomes.count("failure"),
        "skipped": outcomes.count("skipped"),
        "errors": outcomes.count("error"),
    }


def read_cases(paths):
    """Validate actual case outcomes and IDs before trusting any declared counts."""
    records = {}
    for path in paths:
        for suite in xml_root(path).iter("testsuite"):
            for case in suite.findall("testcase"):
                key = (
                    suite.get("hostname", ""),
                    suite.get("name", ""),
                    case.get("classname", ""),
                    case.get("name", ""),
                )
                if not all(key[1:]) or key in records:
                    raise ValueError("Missing or repeated JUnit identity")
                records[key] = junit_outcome(case)
    return records


def counts(paths):
    return summarize(list(read_cases(paths).values()))


def retain_java(paths, folder):
    """Keep an independently countable minimal XML without names, logs or JVM settings."""
    if not paths or len({p.parent for p in paths}) != 1:
        raise ValueError("Expected one Java run")
    cases = read_cases(paths)
    redacted = {}
    for (_, suite, classname, name), status in cases.items():
        if suite != classname:
            raise ValueError("Unexpected Java test class")
        anonymous_class = fingerprint([classname])
        identity = (anonymous_class, fingerprint([classname, name]))
        if identity in redacted:
            raise ValueError("Repeated Java identity")
        redacted[identity] = status
    path = folder / "java.xml"
    with path.open("xb") as stream:
        stream.write(java_xml(redacted))
    return path


def java_xml(redacted):
    if not redacted:
        raise ValueError("Missing Java cases")
    root = ET.Element("testsuites")
    for group in sorted({a for a, b in redacted}):
        results = {b: v for (a, b), v in redacted.items() if a == group}
        totals = summarize(list(results.values()))
        row = ET.SubElement(
            root, "testsuite", name=group, **{k: str(v) for k, v in totals.items()}
        )
        for item, result in sorted(results.items()):
            case = ET.SubElement(row, "testcase", classname=group, name=item)
            if result != "passed":
                ET.SubElement(case, result)
    return ET.tostring(root, encoding="utf-8")


def case_inventory(name, records):
    """Expose a fixed project label or an opaque case ID, never a raw JUnit name."""
    browser = name == "playwright"
    inventory = {key: {} for key in check_executions.PROJECTS} if browser else {}
    for (host, suite, classname, case), outcome in records.items():
        if browser and host not in inventory:
            raise ValueError("Unexpected Playwright project")
        target = inventory[host] if browser else inventory
        # Keep project names outside the digest so each engine's membership
        # can be checked independently using the same anonymized case IDs.
        identity = fingerprint(["", suite, classname, case])
        if identity in target:
            raise ValueError("Ambiguous test inventory")
        target[identity] = outcome
    return inventory


def execution_document(folders, summary):
    """Reopen retained XML and check that the public export recounts correctly."""
    runs = {}
    for mode, folder in folders.items():
        runs[mode] = {
            name: case_inventory(name, read_cases([folder / (name + ".xml")]))
            for name in SUITES
            if name in REQUIRED[mode]
        }
    body = encoded(
        {
            "schema": check_executions.SCHEMA,
            "summary_sha256": hashlib.sha256(summary).hexdigest(),
            "runs": runs,
        }
    )
    check_executions.verify(body, summary)
    return body


def suite_record(name, path):
    records = read_cases([path])
    inventory = case_inventory(name, records)
    result = {
        "counts": summarize(list(records.values())),
        "inventory_sha256": fingerprint(inventory),
    }
    if name == "playwright":
        result["projects"] = browser_matrix(path)
    if name == "java":
        sanitized = {}
        for (host, suite, classname, case), outcome in records.items():
            if (
                host
                or suite != classname
                or not all(
                    re.fullmatch("[a-f0-9]{64}", value) for value in (classname, case)
                )
            ):
                raise ValueError("Expected anonymous Java identifiers")
            sanitized[classname, case] = outcome
        source = Path(__file__).resolve().parents[1] / "examples/java/src/test/java"
        expected = {
            fingerprint([".".join(p.relative_to(source).with_suffix("").parts)])
            for p in source.rglob("*Test.java")
        }
        if {group for group, _ in sanitized} != expected:
            raise ValueError("Java suites do not match the source inventory")
        content = regular(path)
        if java_xml(sanitized) != content:
            raise ValueError("Unexpected Java metadata")
        result["report_sha256"] = hashlib.sha256(content).hexdigest()
    return result


def audit(data, mode):
    """Check stage membership, typed outcomes and browser counts in a receipt."""
    checks = data.get("checks")
    required = REQUIRED.get(mode)
    if (
        data.get("mode") != mode
        or data.get("passed") is not True
        or not required
        or not isinstance(checks, dict)
        or set(checks) != required
        or any(
            not isinstance(item, dict)
            or type(item.get("exit")) is not int
            or item["exit"] != 0
            for item in checks.values()
        )
    ):
        raise ValueError(f"Missing or unsuccessful {mode} stage")
    for name in reports.FILES.keys() & required:
        digest = checks[name].get("report_sha256")
        if not isinstance(digest, str) or not re.fullmatch("[0-9a-f]{64}", digest):
            raise ValueError(f"Missing {name} report fingerprint")
    total = 0
    for name in SUITES:
        if name not in required:
            continue
        summary = checks[name].get("counts")
        if (
            not isinstance(summary, dict)
            or set(summary) != {"tests", "failures", "errors", "skipped"}
            or any(
                type(v) is not int or (v <= 0 if k == "tests" else v != 0)
                for k, v in summary.items()
            )
        ):
            raise ValueError(f"Incomplete {name} execution")
        total += summary["tests"]
    if "playwright" in required:
        projects = checks["playwright"].get("projects")
        if (
            not isinstance(projects, dict)
            or set(projects) != {"api", "chromium", "firefox", "webkit"}
            or any(type(n) is not int or n <= 0 for n in projects.values())
            or len({projects[k] for k in projects if k != "api"}) != 1
            or sum(projects.values()) != checks["playwright"]["counts"]["tests"]
        ):
            raise ValueError("Inconsistent browser matrix")
    return total


def check_reports(folder, checks):
    for name in SUITES:
        if name not in checks:
            continue
        fresh = suite_record(name, folder / (name + ".xml"))
        if any(v != checks[name].get(k) for k, v in fresh.items()):
            raise ValueError(f"Retained {name} results differ from the summary")


def inspect_reports(folder, checks):
    """Reopen each stage output and validate the same bytes that were hashed."""
    views = {}
    for name, filename in reports.FILES.items():
        if name not in checks:
            continue
        raw = regular(folder / filename)
        if hashlib.sha256(raw).hexdigest() != checks[name].get("report_sha256"):
            raise ValueError(f"Retained {name} result differs from its fingerprint")
        result = reports.validate(name, raw, decode_json)
        if name not in reports.VALIDATORS:
            views[name] = result
    if views:
        try:
            return reports.views(views)
        except (ValueError, TypeError, KeyError, AttributeError) as exc:
            raise ValueError(
                "Accessibility or portable coverage differs from inventory"
            ) from exc
    return None


def inspect_results(folder, mode):
    if folder.is_symlink() or not folder.is_dir():
        raise ValueError("Expected a retained run directory")
    data = read_json(folder / "summary.json")
    data["executions"] = audit(data, mode)
    checks = data["checks"]
    check_reports(folder, checks)
    views = inspect_reports(folder, checks)
    if mode in ("ci", "full"):
        if (
            hashlib.sha256(regular(folder / "evidence.zip")).hexdigest()
            != checks["seed"]["evidence_sha256"]
        ):
            raise ValueError("Collected evidence changed")
        data["views"] = views
    return data


def public_run(data, mode):
    """Construct the public projection from a closed list of fields."""
    total = audit(data, mode)
    checks = data["checks"]
    suites = {}
    for name in SUITES:
        if name not in checks:
            continue
        digest = checks[name].get("inventory_sha256")
        if not isinstance(digest, str) or not re.fullmatch("[a-f0-9]{64}", digest):
            raise ValueError("Invalid suite fingerprint")
        suites[name] = {
            "passed": checks[name]["counts"]["tests"],
            "inventory_sha256": digest,
        }
    result = {"stages": sorted(REQUIRED[mode]), "passed": total, "suites": suites}
    if mode in ("full", "ci"):
        views = data["views"]
        if any(
            type(views[k]) is not int or views[k] != len(reports.inventory(k))
            for k in ("dashboard", "portable")
        ):
            raise ValueError("Invalid view counts")
        result.update(
            projects=checks["playwright"]["projects"],
            dashboard=views["dashboard"],
            portable=views["portable"],
        )
    return result


def public_documents(identity, runs, *, run_id=None, attempt=None):
    """Render deterministic evidence for a checked ZIP or the separate CI verify job."""
    local = set(runs) == {"full", "quick"}
    if not local and set(runs) != {"ci"}:
        raise ValueError("Invalid public report modes")
    if not re.fullmatch("[a-f0-9]{64}" if local else "[a-f0-9]{40}", identity):
        raise ValueError("Invalid public source identity")
    scope = (
        "Local review of an extracted source ZIP using installed tools."
        if local
        else "CI verification job for this commit. Recovery runs in a separate job."
    )
    key = "archive_sha256" if local else "commit"
    out = {
        "schema": "ri-verification-1",
        "scope": scope,
        key: identity,
        "runs": {mode: public_run(data, mode) for mode, data in runs.items()},
    }
    if local and (run_id is not None or attempt is not None):
        raise ValueError("Local summaries cannot claim a workflow identity")
    if not local:
        out.update(check_executions.workflow_identity(identity, run_id, attempt))
        out["schema"] = "ri-verification-2"
    primary = out["runs"]["full" if local else "ci"]
    lines = [
        "# Release Intelligence · Verification",
        "",
        scope,
        "",
        ("Source ZIP SHA-256" if local else "Git commit") + " · `" + identity + "`",
        "",
        f"**{primary['passed']:,} test executions passed** across {len(primary['stages'])} verification stages. No failures, errors or skips.",
        "",
        "| Suite | Passed |",
        "| --- | ---: |",
    ]
    for name, label in [
        ("pytest", "Python"),
        ("java", "Java"),
        ("playwright", "Playwright"),
    ]:
        lines.append(f"| {label} | {primary['suites'][name]['passed']:,} |")
    projects = primary["projects"]
    lines.extend(
        [
            "",
            f"Playwright ran {projects['chromium']} tests each in Chromium, Firefox and WebKit and {projects['api']} API checks.",
            "",
            f"Accessibility automation checked {primary['dashboard']} dashboard views and {primary['portable']} offline views.",
        ]
    )
    if not local:
        lines.extend(["", f"Workflow run {run_id} · Attempt {attempt}"])
    if local:
        lines.extend(
            [
                "",
                f"The quick suite passed {out['runs']['quick']['passed']:,} tests. Its tests overlap the full suite and are counted separately.",
            ]
        )
    lines.extend(
        [
            "",
            "The summary lists stages and inventory fingerprints. The separate case file lets you recount the executions offline with check_executions.py. These results cover the checked examples. They provide no deployment approval or assurance of production behavior.",
            "",
        ]
    )
    return {".json": encoded(out), ".md": "\n".join(lines).encode()}
