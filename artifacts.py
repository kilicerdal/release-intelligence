"""Run-scoped evidence. Only typed, bounded inputs can become downloadable files."""

import dis
import hashlib
import io
import json
import math
import zipfile
from contextlib import nullcontext
from datetime import datetime
from xml.etree import ElementTree as ET

from psycopg.types.json import Jsonb

from analysis_engine import ROOT, SOURCE, connect, digest, evidence
from assurance.intake.junit import outcome, validated_root
from assurance.review_index import index_run
from bank.settlement import settle
from intelligence import evaluate, policy
from observations import ROUTES, SETTLE, Call, evidence_object, network
from scripts.attachment_integrity import screenshot, trace_archive
from telemetry import measured

LIMIT = 32 * 1024 * 1024
SUITES = {
    "API": (
        "tests.test_bank",
        {
            "test_opening_balance",
            "test_pending_payment",
            "test_invalid_amount",
            "test_confirmed_debit",
            "test_insufficient_funds",
            "test_completed_replay",
        },
    ),
    "Browser": (
        "bank.spec.ts",
        {"view account", "create payment", "confirm settlement"},
    ),
}
TASKS = {
    "view account": "account",
    "create payment": "payment",
    "confirm settlement": "settlement",
}
BROWSER_FILES = {f"{slug}.{ext}" for slug in TASKS.values() for ext in ("zip", "png")}
REQUIRED = {
    "api.xml",
    "api-requests.json",
    "test-sources.json",
    "browser.xml",
    "api.log",
    "browser.log",
    "run.json",
    "requirements.json",
    "settlement.diff",
}
TYPES = {
    "png": "image/png",
    "zip": "application/zip",
    "xml": "text/plain",
    "log": "text/plain",
    "diff": "text/plain",
    "json": "application/json",
}


def sha(blob):
    return hashlib.sha256(blob).hexdigest()


def pack(files):
    stream = io.BytesIO()
    with zipfile.ZipFile(stream, "w", zipfile.ZIP_DEFLATED) as out:
        for name, blob in sorted(files.items()):
            out.writestr(name, blob)
    return stream.getvalue()


def unpack(blob, allowed):
    if len(blob) > LIMIT:
        raise ValueError("Oversized archive")
    with zipfile.ZipFile(io.BytesIO(blob)) as archive:
        items = archive.infolist()
        names = archive.namelist()
        if (
            len(names) != len(set(names))
            or set(names) - allowed
            or sum(i.file_size for i in items) > LIMIT
        ):
            raise ValueError("Unexpected, duplicated or oversized archive contents")
        return {name: archive.read(name) for name in names}


def sources(data):
    return {
        "test-sources.json": json.dumps(
            {
                p: (ROOT / p).read_text().splitlines()
                for p in [
                    "tests/test_bank.py",
                    "tests/probe_timeout.py",
                    "e2e/bank.spec.ts",
                    SOURCE,
                ]
            },
            indent=2,
        ).encode(),
        "requirements.json": (ROOT / "demo/requirements.json").read_bytes(),
        "settlement.diff": ("\n".join(data["diff"]) + "\n").encode(),
    }


def parse_suite(group, raw, files, probe=False):
    classname, expected = SUITES[group]
    if probe and group == "API":
        expected = expected | {"test_timeout_retry"}
    root = validated_root(raw, max_bytes=2_000_000)
    suites = root.findall("testsuite")
    if root.tag != "testsuites" or len(suites) != 1:
        raise ValueError("Expected one test suite")
    suite = suites[0]
    if not {"tests", "failures", "errors", "skipped"} <= suite.attrib.keys():
        raise ValueError("Missing Northstar report totals")
    cases = suite.findall("testcase")
    if (
        len(cases) != int(suite.attrib["tests"])
        or len(cases) != len(expected)
        or {c.get("name") for c in cases} != expected
    ):
        raise ValueError(f"{group} test inventory mismatch")
    results = []
    for case in cases:
        name = case.attrib["name"]
        duration = float(case.attrib["time"])
        if (
            case.get("classname")
            != ("tests.probe_timeout" if name == "test_timeout_retry" else classname)
            or not math.isfinite(duration)
            or duration < 0
        ):
            raise ValueError("Invalid test identity or duration")
        status = outcome(case)
        links = [group.lower() + ".xml", group.lower() + ".log"]
        if name in TASKS:
            links.extend(
                sorted(
                    k
                    for k in files
                    if k.startswith(TASKS[name] + ".") and k in BROWSER_FILES
                )
            )
        results.append(
            {
                "group": group,
                "name": name,
                "duration": duration,
                "status": status,
                "raw": ET.tostring(case, encoding="unicode"),
                "artifacts": links,
            }
        )
    return results


def validate(files):
    if not REQUIRED <= files.keys() or files.keys() - (REQUIRED | BROWSER_FILES):
        raise ValueError("Incomplete or unknown evidence set")
    if sum(map(len, files.values())) > LIMIT or not all(files.values()):
        raise ValueError("Empty or oversized evidence")
    data = evidence()
    info = evidence_object(files["run.json"])
    if (
        type(info.get("version")) is not int
        or info["version"] != 2
        or not isinstance(info.get("exit"), dict)
        or info["exit"].keys() != SUITES.keys()
        or any(not isinstance(info.get(key), str) for key in ("started", "ended"))
        or type(info.get("probe")) is not bool
        or info.get("revision") != data["revision"]
        or any(files[k] != v for k, v in sources(data).items())
    ):
        raise ValueError("Evidence does not match this checkout")
    if "projection" in info and info["projection"] != "normalized-synthetic-calls-1":
        raise ValueError("Unknown evidence projection")
    for name, body in files.items():
        if name.endswith(".png"):
            screenshot(body)
        if name.endswith(".zip"):
            trace_archive(body, projected="projection" in info)
    if info["probe"]:
        rule = next(r for r in data["requirements"] if r[0] == "SET-104")
        rule[-1].append("test_timeout_retry")
    start, end = (datetime.fromisoformat(info[key]) for key in ("started", "ended"))
    if start.tzinfo is None or end.tzinfo is None or start > end:
        raise ValueError("Missing time zone or reversed collection interval")
    data.update(ended=info["ended"], probe=info["probe"])
    tests = []
    issues = []
    for group in SUITES:
        rows = parse_suite(group, files[group.lower() + ".xml"], files, info["probe"])
        code = info["exit"][group]
        if (
            type(code) is not int
            or code not in (0, 1)
            or bool(code) != any(t["status"] in {"error", "failure"} for t in rows)
        ):
            raise ValueError("Exit status conflicts with JUnit")
        if any(t["status"] in {"error", "skipped"} for t in rows):
            issues.append(f"{group} includes errors or skipped checks")
        tests.extend(rows)
    for name in sorted(
        {"account.zip", "payment.zip", "settlement.zip", "settlement.png"}
        - files.keys()
    ):
        issues.append(f"Missing {name}")
    api_calls = evidence_object(files["api-requests.json"])
    if set(api_calls) != {t["name"] for t in tests if t["group"] == "API"} or any(
        not isinstance(entries, list) for entries in api_calls.values()
    ):
        raise ValueError("Observation inventory does not match API results")
    executable = {n for _, n in dis.findlinestarts(settle.__code__)}
    for t in tests:
        name = t["name"]
        if name in TASKS:
            archive = files.get(TASKS[name] + ".zip")
            try:
                calls = network(archive) if archive else []
            except (ValueError, KeyError, TypeError, AttributeError, IndexError):
                raise ValueError("Invalid browser network evidence") from None
        else:
            t["artifacts"].append("api-requests.json")
            calls = api_calls[name]
        t["calls"] = []
        for raw in calls:
            c = Call.model_validate(raw)
            if (
                c.route not in ROUTES
                or set(c.lines) - executable
                or (c.route != SETTLE and (c.lines or c.timeout))
            ):
                raise ValueError("Unexpected observation")
            if c.route == SETTLE and not c.lines:
                issues.append("Missing settlement line capture · " + name)
            t["calls"].append(c.model_dump())
        if (
            not calls
            and t["status"] == "passed"
            and not (name in TASKS and not archive)
        ):
            issues.append("No requests recorded · " + name)
    return {**data, "tests": tests, "issues": issues, "complete": not issues}


def persist(files, origin=None):
    data = validate(files)
    files = files.copy()
    if origin:
        origin = origin.copy()
        files.update(origin.pop("originals"))
        data["github"] = origin
        if origin["conclusion"] != "success":
            data["issues"].append("GitHub workflow did not succeed")
            data["complete"] = False
    delivery = (
        f"{origin['repo']}/{origin['number']}/{origin['run']}/{origin['attempt']}"
        if origin
        else sha(files["run.json"])
    )
    return store_run(data, files, "northstar", delivery)


SNAPSHOT_VERSION = 2


def snapshot_content(data):
    """Seal inputs by default, including future adapters and their provenance."""
    return json.dumps(
        {
            k: v
            for k, v in data.items()
            if k not in {"initial", "artifacts", "telemetry"}
        },
        sort_keys=True,
        separators=(",", ":"),
        allow_nan=False,
    ).encode()


def assessment_content(assessment):
    # PostgreSQL JSONB does not preserve dictionary insertion order.
    return json.dumps(assessment, indent=2, sort_keys=True, allow_nan=False).encode()


def check_collector(data, project):
    """A generic upload must not replace a built-in suite in the reviewer queue."""
    required = {"recovery": "replay-3", "java-payments": "surefire-1"}.get(project)
    if required and (
        data.get("collector") != required or data.get("assurance") is not True
    ):
        raise ValueError("Reserved project requires its own evidence collector")
    if project == "northstar" and "custom" in data:
        raise ValueError("Reserved project does not accept generic reports")


def seal_inputs(data, project, delivery):
    check_collector(data, project)
    origin = "github" if "github" in data else "custom" if "custom" in data else "demo"
    meta = data.get(origin, {})
    return {
        "version": SNAPSHOT_VERSION,
        "scope": [
            project,
            origin,
            meta.get("repo", "northstar/transactions"),
            str(meta.get("number", 184)),
        ],
        "delivery": delivery,
        "mode": "assertions" if data["assurance"] else "coverage",
        "policy": policy(data),
    }


def check_snapshot(run, data, found):
    """Fail closed before reading an assessment or interpreting any observations."""
    seal = data.get("seal")
    if not isinstance(seal, dict) or seal.get("version") != SNAPSHOT_VERSION:
        return "Legacy snapshot · Recollect evidence under the current policy."
    try:
        expected = {a["name"]: a["sha256"] for a in data["artifacts"]}
        if len(expected) != len(data["artifacts"]) or found != expected:
            changed = sorted(
                k
                for k in found.keys() | expected.keys()
                if found.get(k) != expected.get(k)
            )
            return "Missing or changed evidence · " + (
                ", ".join(changed) or "File inventory"
            )
        manifest = {k: v for k, v in expected.items() if k != "manifest.json"}
        if expected["manifest.json"] != sha(assessment_content(manifest)):
            return "Evidence inventory differs from the stored manifest."
        if (
            seal["scope"] != run["scope"]
            or seal != seal_inputs(data, run["project"], run["delivery"])
            or expected["snapshot.json"] != sha(snapshot_content(data))
        ):
            return "Normalized observations or policy differ from the sealed snapshot."
        if data["initial"]["policy"] != seal["policy"] or expected[
            "assessment.json"
        ] != sha(assessment_content(data["initial"])):
            return "Recorded result differs from the stored assessment."
    except (AttributeError, TypeError, ValueError, KeyError):
        return "Incomplete snapshot metadata. Recollect the evidence."
    return None


def store_run(data, files, project, delivery, connection=None):
    data, files = data.copy(), files.copy()
    signature = sha(
        json.dumps(
            {
                name: sha(body)
                for name, body in files.items()
                if name
                not in {"pull.json", "workflow.json", "artifact.json", "changes.json"}
            },
            sort_keys=True,
        ).encode()
    )
    data["signature"] = signature
    data.setdefault("assurance", False)
    data["runtime"] = digest()
    data["seal"] = seal_inputs(data, project, delivery)
    files["snapshot.json"] = snapshot_content(data)
    files["telemetry.json"] = measured(data)
    data["initial"] = evaluate(data, data["revision"])
    files["assessment.json"] = assessment_content(data["initial"])
    manifest = {name: sha(body) for name, body in files.items()}
    files["manifest.json"] = assessment_content(manifest)
    data["artifacts"] = [
        {"name": name, "bytes": len(body), "sha256": sha(body)}
        for name, body in sorted(files.items())
    ]
    with nullcontext(connection) if connection is not None else connect() as db:
        if connection is None:
            db.execute((ROOT / "schema.sql").read_text())
        saved = db.execute(
            "INSERT INTO analyses(snapshot,project,delivery) VALUES (%s,%s,%s) ON CONFLICT(project,delivery) DO NOTHING RETURNING id",
            (Jsonb(data), project, delivery),
        ).fetchone()
        if not saved:
            run, original = db.execute(
                "SELECT id,snapshot FROM analyses WHERE project=%s AND delivery=%s",
                (project, delivery),
            ).fetchone()
            if original.get("signature") != signature or any(
                data.get("github", {}).get(k) != original.get("github", {}).get(k)
                for k in ("head", "base_sha", "tested", "archive", "conclusion")
            ):
                raise ValueError("Delivery ID already used for different evidence")
            return run, original
        run = saved[0]
        with db.cursor() as cur:
            cur.executemany(
                "INSERT INTO artifacts(analysis,name,content,sha256) VALUES (%s,%s,%s,%s)",
                [(run, k, v, sha(v)) for k, v in files.items()],
            )
        index_run(db, run, data)
    return run, data
