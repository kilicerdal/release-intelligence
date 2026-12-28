"""Offline mapped-import, metadata, identity and as-of policy tests."""

import json
from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient
from pydantic import ValidationError

from access import Identity
from artifacts import pack, sha
from assurance.intake.evidence import Packet, assess, canonical, decode, inventory
from assurance.intake.github import fetch
from assurance.intake.journal import Decision, decision, project, render
from assurance.intake.verify import packet, verify
from server import app

NOW = datetime(2026, 1, 6, 12, 0, tzinfo=UTC)
LOCAL = Identity()


def test_unfamiliar_project_uses_the_same_map_engine(monkeypatch, tmp_path):
    # The caller's default options and local pytest config must not filter the replay.
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("PYTEST_ADDOPTS", "--collect-only")
    (tmp_path / "pytest.ini").write_text("[pytest]\naddopts = --collect-only\n")
    verify()
    data = assess(packet("upstream"))
    assert data["hard"] == data["risks"] == []
    assert len(data["rows"]) == 5 and len(data["tests"]) == 41
    assert set(data["tests"].values()) == {"passed"}
    changed = packet("upstream").model_copy(
        update={"changed": ["jsonschema/_types.py"]}
    )
    assert [r["key"] for r in assess(changed)["rows"]] == ["VAL-10", "VAL-11"]


@pytest.mark.parametrize(
    "path",
    ["/tmp/system.py", "../../parent", "src//here", "src/./bad", "src/a/", "C:\\test"],
)
def test_rejects_unusable_paths(path):
    data = packet("harbor").model_dump()
    data["changed"] = [path]
    with pytest.raises(ValidationError):
        Packet.model_validate(data)


def test_unknown_file_blocks_and_prefix_match_is_bounded():
    data = assess(
        packet("harbor").model_copy(update={"changed": ["src/stockpile/reserve.ts"]})
    )
    assert data["rows"] == []
    assert "No mapping" in data["hard"][0]


@pytest.mark.parametrize(
    "error",
    [
        "duplicate",
        "empty",
        "counter",
        "terminal",
        "hidden",
        "duration",
        "doctype",
        "oversized",
        "invalid",
        "outcome",
        "nested",
    ],
)
def test_ambiguous_reports_rejected(error):
    case = '<testcase classname="pricing" name="quote"/>'
    inner = {
        "duplicate": case + case,
        "empty": "",
        "terminal": case.replace("/>", "><skipped/><error/></testcase>"),
        "hidden": case + "<system-out><error/></system-out>",
        "duration": case.replace("/>", ' time="NaN"/>'),
        "oversized": case + " " * 256001,
        "invalid": "<testcase>",
        "outcome": case.replace("/>", ' status="failed"/>'),
        "nested": "<testsuite>" + case + "</testsuite>",
    }.get(error, case)
    count = {"empty": 0, "counter": 4, "duplicate": 2}.get(error, 1)
    prefix = "<!DOCTYPE testsuite>" if error == "doctype" else ""
    with pytest.raises(ValueError):
        inventory(f'{prefix}<testsuite tests="{count}">{inner}</testsuite>')


def test_substituted_test_and_unmapped_failure_cannot_pass():
    data = packet("harbor")
    data.report = data.report.replace("last_unit", "unplanned").replace(
        'name="unplanned"/>', 'name="unplanned"><error/></testcase>'
    )
    result = assess(data)
    assert result["rows"][0]["states"]["stock.Reservation::last_unit"] == "missing"
    assert len(result["hard"]) == 2
    assert result["risks"] == ["CAT-34"]


def test_report_log_data_is_excluded_even_from_failure_summary():
    data = packet("harbor")
    data.report = data.report.replace(
        "<skipped/>",
        '<skipped message="private-log"/><system-out>private-log</system-out>',
    )
    summary = json.dumps(assess(data))
    assert "private-log" not in summary and "<testcase" not in summary


def test_api_validates_duplicate_fields_and_private_preview(monkeypatch, tmp_path):
    client = TestClient(app)
    data = packet("harbor").model_dump()
    response = client.post("/intake/preview", json=data)
    assert response.status_code == 200 and response.json()["risks"] == ["CAT-34"]
    assert "no-store" in response.headers["cache-control"]
    assert (
        client.post(
            "/intake/inventory", json={"report": "<bad>private-content"}
        ).status_code
        == 422
    )
    invalid = client.post("/intake/policy", json={"text": '{"a":1,"a":2}'})
    assert invalid.status_code == 422 and "Duplicate" in invalid.text
    assert (
        client.post(
            "/intake/preview", json={"untrusted": "private-content"}
        ).status_code
        == 422
    )
    assert (
        client.post("/intake/inventory", json={"report": "x" * 810000}).status_code
        == 413
    )
    assert (
        client.post(
            "/intake/inventory", content="{}", headers={"content-type": "text/plain"}
        ).status_code
        == 415
    )
    config = tmp_path / "reviewers.json"
    config.write_text("{}")
    monkeypatch.setenv("RI_ACCESS_FILE", str(config))
    assert client.post("/intake/preview", json=data).status_code == 401


def fixture(issue=""):
    """Simulate the exact read endpoints, with a real zipped two-suite report."""
    sample = packet("harbor")
    repo = sample.policy.repo
    head, base = "a" * 40, "b" * 40
    pr = {
        "number": 12,
        "draft": False,
        "state": "open",
        "changed_files": 2,
        "base": {"sha": base, "ref": "main", "repo": {"full_name": repo}},
        "head": {"sha": head, "ref": "retry", "repo": {"full_name": repo}},
    }
    workflow = {
        "id": 35,
        "event": "pull_request",
        "repository": {"full_name": repo},
        "head_repository": {"full_name": repo},
        "head_branch": "retry",
        "head_sha": head,
        "status": "completed",
        "conclusion": "failure" if issue == "failed" else "success",
        "path": sample.policy.workflow,
        "run_attempt": 2,
        "pull_requests": [
            {
                "number": 12,
                "head": {"sha": head, "ref": "retry"},
                "base": {"sha": base, "ref": "main"},
            }
        ],
    }
    files = [{"status": "modified", "filename": name} for name in sample.changed]
    manifest = {
        "pr": 12,
        "run": 35,
        "repo": repo,
        "base": base,
        "tested": head,
        "attempt": 2,
        "mapping_sha256": canonical(sample.policy.model_dump()),
        "report_sha256": sha(sample.report.encode()),
    }
    if issue in manifest:
        manifest[issue] = 1 if isinstance(manifest[issue], int) else "bad"
    if issue == "fork":
        pr["head"]["repo"]["full_name"] = "fork/harbor"
    if issue == "missing":
        files.pop()
    if issue == "rename":
        files[1].update(status="renamed", previous_filename="old/original.ts")
    if issue == "wrong_workflow":
        workflow["path"] = ".github/workflows/other.yml"
    if issue == "event":
        workflow["event"] = "push"
    if issue == "draft":
        pr["draft"] = True
    archive = {
        "run.json": json.dumps(manifest).encode(),
        "junit.xml": sample.report.encode(),
    }
    if issue == "extra":
        archive["other"] = b"unexpected"
    raw = pack(archive)
    item = {
        "id": 40,
        "name": "ri-junit-2",
        "expired": issue == "expired",
        "size_in_bytes": len(raw),
        "workflow_run": {"id": 35, "head_sha": head},
        "digest": "sha256:" + sha(raw),
    }
    if issue == "digest":
        item["digest"] = "sha256:bad"
    responses = {
        "pulls/12": pr,
        "actions/runs/35": workflow,
        "pulls/12/files?per_page=100": files,
        "actions/runs/35/artifacts?name=ri-junit-2": {
            "total_count": 1,
            "artifacts": [item],
        },
    }

    def get(path):
        assert path.startswith("repos/example/harbor/")
        key = path.removeprefix("repos/example/harbor/")
        if key == "actions/artifacts/40/zip":
            if issue == "drift":
                workflow["run_attempt"] = 3
            if issue == "ref_drift":
                pr["base"]["ref"] = "stale"
                workflow["pull_requests"][0]["base"]["ref"] = "stale"
            if issue == "owner_drift":
                pr["head"]["repo"] = {}
            return raw
        return json.dumps(responses[key]).encode()

    return fetch(sample.policy, 12, 35, get)


def test_read_only_workflow_matches_two_files_and_separate_test_suites():
    data = fixture()
    assert len(data["changed"]) == 2 and len(data["rows"]) == 2
    assert data["github"]["tested"] == data["revision"]
    assert data["github"]["report_sha256"] == data["reportDigest"]
    assert data["github"]["mapping_sha256"] == data["mapDigest"]
    assert data["hard"] == [] and data["risks"] == ["CAT-34"]
    assert "old/original.ts" in fixture("rename")["hard"][0]
    assert "unsuccessful" in fixture("failed")["hard"][0]


@pytest.mark.parametrize(
    "problem",
    [
        "repo",
        "pr",
        "base",
        "tested",
        "attempt",
        "run",
        "mapping_sha256",
        "report_sha256",
        "fork",
        "missing",
        "wrong_workflow",
        "event",
        "draft",
        "extra",
        "expired",
        "digest",
        "drift",
        "ref_drift",
        "owner_drift",
    ],
)
def test_unverified_provenance_rejected(problem):
    with pytest.raises(ValueError):
        fixture(problem)


def cmd(kind, role="QA", reviewer="kelly", **kwargs):
    return Decision(
        previous=1,
        role=role,
        reviewer=reviewer,
        kind=kind,
        reason="Reviewed the report and inventory",
        **kwargs,
    )


def progress(count=5):
    events = [
        (
            1,
            NOW,
            {"kind": "Open", "reviewer": "local", "evidence": assess(packet("harbor"))},
        )
    ]
    for position, op in enumerate(
        [
            cmd(
                "Dependency",
                "Engineering",
                "pat",
                subject="inventory@2.4",
                available=True,
            ),
            cmd("Risk", subject="CAT-34", owner="retail", hours=2),
            cmd("Approve"),
            cmd("Approve", "Engineering", "pat"),
            cmd(
                "Dependency",
                "Engineering",
                "pat",
                subject="inventory@2.4",
                available=False,
            ),
        ],
        2,
    ):
        if position > count:
            break
        stamp = NOW + timedelta(minutes=position)
        entry = decision(LOCAL, project(events, stamp), op, stamp)
        events.append((position, stamp, entry))
    return events


def test_risk_expiry_is_exclusive_and_renewal_requires_fresh_signoff():
    events = progress()
    boundary = events[2][1] + timedelta(hours=2)
    assert project(events, boundary - timedelta(microseconds=1))["state"] == "Cleared"
    expired = project(events, boundary)
    assert expired["state"] == "Blocked" and expired["approvals"] == {}
    entry = decision(
        LOCAL,
        expired,
        cmd("Risk", subject="CAT-34", owner="retail", hours=12),
        boundary,
    )
    renewed = project([*events, (6, boundary, entry)], boundary)
    assert renewed["state"] == "Waiting" and renewed["approvals"] == {}


def test_historical_review_excludes_later_evidence_and_reconstructs_expired_risks():
    events = progress(6)
    now = NOW + timedelta(days=1)
    ticket = uuid4()
    earlier = render(ticket, LOCAL, events, now, at=events[4][1])
    assert earlier["state"] == "Cleared" and len(earlier["timeline"]) == 5
    assert earlier == render(ticket, LOCAL, events, now, position=5)
    assert render(ticket, LOCAL, events, now)["state"] == "Blocked"
    assert "Confirm inventory@2.4" in project(events, events[-1][1])["blocks"]
    with pytest.raises(HTTPException):
        render(ticket, LOCAL, events, now, at=NOW - timedelta(seconds=1))
    with pytest.raises(ValueError):
        render(ticket, LOCAL, events, now, at=now + timedelta(seconds=1))


def test_earlier_hold_and_later_run_preserve_the_original_evidence():
    events = progress()
    now = NOW + timedelta(minutes=10)
    cleared = project(events, now)
    hold = decision(LOCAL, cleared, cmd("Hold"), now)
    assert project([*events, (6, now, hold)], now)["state"] == "Blocked"
    changed = (
        packet("harbor")
        .report.replace('skipped="1"', 'errors="1"')
        .replace("<skipped/>", "<error/>")
    )
    next_report = decision(LOCAL, cleared, cmd("Evidence", report=changed), now)
    assert "report" not in next_report
    latest = project([*events, (6, now, next_report)], now)
    assert latest["state"] == "Blocked" and latest["risks"] == latest["approvals"] == {}
    assert cleared["evidence"]["reportDigest"] != latest["evidence"]["reportDigest"]


@pytest.mark.parametrize(
    ("event", "reason"),
    [
        (cmd("Approve", "Engineering", "KELLY"), "distinct"),
        (cmd("Approve"), "already"),
        (cmd("Risk", subject="CAT-21", owner="retail", hours=1), "advisory"),
        (cmd("Dependency", subject="inventory@2.4", available=True), "Engineering"),
        (
            cmd(
                "Dependency",
                "Engineering",
                "pat",
                subject="inventory@2.5",
                available=True,
            ),
            "Engineering",
        ),
        (cmd("Hold", subject="extra"), "details"),
    ],
)
def test_dual_signoff_and_nonwaivable_controls(event, reason):
    now = NOW + timedelta(minutes=5)
    with pytest.raises(ValueError, match=reason):
        decision(LOCAL, project(progress(4), now), event, now)
    with pytest.raises(ValueError, match="blocks"):
        decision(LOCAL, project(progress(1), now), cmd("Approve"), now)


@pytest.mark.parametrize(
    "actor",
    [
        Identity("sam", ("intake", "intake-qa")),
        Identity("kelly", ("intake", "intake-engineering")),
        Identity("kelly", ("intake-qa",)),
        Identity("kelly", ("intake", "intake-qa"), False),
    ],
)
def test_role_scopes_and_aliases_checked_on_server(actor):
    now = NOW + timedelta(minutes=5)
    with pytest.raises(HTTPException) as error:
        decision(actor, project(progress(3), now), cmd("Approve"), now)
    assert error.value.status_code == 403
    privileged = Identity("kelly", ("intake", "intake-qa"))
    assert decision(privileged, project(progress(3), now), cmd("Approve"), now)[
        "authenticated"
    ]


def test_bounded_acceptance_requires_a_valid_owner_and_lifetime():
    for hours in (0, 73, True):
        with pytest.raises(ValidationError):
            cmd("Risk", subject="CAT-34", owner="retail", hours=hours)
    with pytest.raises(ValueError):
        decode('{"test":"first","test":"second"}')


def test_log_cdata_is_ignored_but_free_text_cannot_claim_success():
    markup = '<testsuite tests="1"><testcase classname="case" name="example">{}</testcase></testsuite>'
    assert inventory(markup.format("<system-out><![CDATA[a < b]]></system-out>")) == {
        "case::example": "passed"
    }
    with pytest.raises(ValueError, match="free text"):
        inventory(markup.format("failed"))


def test_nonwaivable_skip_and_failure_remain_blocked():
    sample = packet("harbor")
    sample.policy.requirements[1].severity = "Critical"
    result = assess(sample)
    assert result["hard"] == ["CAT-34 has skipped evidence"] and not result["risks"]
    sample.policy.requirements[1].severity = "Advisory"
    sample.report = sample.report.replace('skipped="1"', 'failures="1"').replace(
        "<skipped/>", "<failure/>"
    )
    result = assess(sample)
    assert result["hard"] == ["CAT-34 has failure evidence"] and not result["risks"]
