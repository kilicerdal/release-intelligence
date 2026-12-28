"""Exercise the real collector output and simulate GitHub's read-only endpoints."""

import base64
import json

import pytest
from fastapi import HTTPException

import artifacts
import server
from analysis_engine import ROOT, SOURCE
from artifacts import REQUIRED, pack, sha, unpack, validate
from github_import import fetch


def test_capture(bundle, db):
    run, data = artifacts.persist(bundle)
    assert data["complete"]
    assert server.assessment(run)["status"] == "Needs review"
    contents = {
        a["name"]: server.download(run, a["name"]).body for a in data["artifacts"]
    }
    assert json.loads(contents.pop("manifest.json")) == {
        k: sha(v) for k, v in contents.items()
    }
    assert json.loads(contents.pop("assessment.json"))["status"] == "Needs review"
    assert contents.pop("snapshot.json") == artifacts.snapshot_content(data)
    assert data["seal"]["mode"] == "coverage"
    assert json.loads(contents.pop("telemetry.json"))[-1]["name"] == "release.assess"
    assert contents == bundle
    for t in data["tests"]:
        assert all(k in contents for k in t["artifacts"])
        if t["group"] == "Browser":
            assert artifacts.TASKS[t["name"]] + ".zip" in t["artifacts"]
    with pytest.raises(HTTPException, match="404"):
        server.download(-1, "settlement.png")


@pytest.mark.parametrize("damage", ["altered", "missing"])
def test_damaged_storage_blocks_decision(bundle, db, damage):
    run, _ = artifacts.persist(bundle)
    if damage == "altered":
        db.execute(
            "UPDATE artifacts SET content='wrong' WHERE analysis=%s AND name='api.xml'",
            (run,),
        )
    else:
        db.execute("DELETE FROM artifacts WHERE analysis=%s AND name='api.xml'", (run,))
    assert server.assessment(run)["status"] == "Insufficient evidence"
    with pytest.raises(HTTPException):
        server.download(run, "api.xml")
    with pytest.raises(HTTPException, match="409"):
        server.record(
            server.Decision(
                analysis=run,
                previous=0,
                reviewer="QA",
                outcome="Approve",
                rationale="Integrity check test",
            )
        )


def test_incomplete_trace(bundle):
    del bundle["payment.zip"]
    assert validate(bundle)["issues"] == ["Missing payment.zip"]


@pytest.mark.parametrize(
    "case",
    [
        "duplicate",
        "wrong_group",
        "exit",
        "counter",
        "stale",
        "diff",
        "empty",
        "entity",
        "trace",
        "unknown",
    ],
)
def test_invalid_bundles(bundle, case):
    info = json.loads(bundle["run.json"])
    if case == "duplicate":
        bundle["api.xml"] = bundle["api.xml"].replace(
            b"test_pending_payment", b"test_opening_balance"
        )
    if case == "wrong_group":
        bundle["api.xml"] = bundle["api.xml"].replace(b"tests.test_bank", b"other")
    if case == "exit":
        info["exit"]["Browser"] = 1
    if case == "counter":
        bundle["browser.xml"] = bundle["browser.xml"].replace(
            b'failures="0"', b'failures="1"', 1
        )
    if case == "stale":
        info["revision"] = "stale"
    if case == "diff":
        bundle["settlement.diff"] += b"unexpected"
    if case == "empty":
        bundle["browser.log"] = b""
    if case == "entity":
        bundle["api.xml"] = b"<!DOCTYPE test>" + bundle["api.xml"]
    if case == "trace":
        bundle["account.zip"] = pack({"random": b"not a trace"})
    if case == "unknown":
        bundle["../unrelated"] = b"extra"
    bundle["run.json"] = json.dumps(info).encode()
    with pytest.raises(ValueError):
        validate(bundle)


def test_archive_paths():
    with pytest.raises(ValueError):
        unpack(pack({"../anything": b"no"}), REQUIRED)


def encoded(obj):
    return json.dumps(obj).encode()


def github_fixture(bundle, case, *, head="a" * 40, base="b" * 40):
    info = json.loads(bundle["run.json"])
    info.update(
        head=head, tested=head, attempt="1" if case == "old_attempt" else "2", run="70"
    )
    bundle["run.json"] = encoded(info)
    archive = pack({"evidence.zip": pack(bundle)})
    pr = {
        "number": 42,
        "state": "open",
        "draft": False,
        "changed_files": 2 if case == "scope" else 1,
        "head": {
            "sha": head,
            "ref": "ri-demo/retry",
            "repo": {"full_name": "example/demo"},
        },
        "base": {
            "sha": base,
            "ref": "ri-demo/baseline",
            "repo": {"full_name": "example/demo"},
        },
        "title": "Retry test",
    }
    run = {
        "id": 70,
        "repository": {"full_name": "example/demo"},
        "head_repository": {"full_name": "example/demo"},
        "head_branch": pr["head"]["ref"],
        "event": "pull_request",
        "head_sha": base if case == "stale" else head,
        "status": "completed",
        "path": ".github/workflows/evidence.yml",
        "run_attempt": 2,
        "conclusion": "failure" if case == "failed" else "success",
        "pull_requests": [{"number": 42, "head": pr["head"], "base": pr["base"]}],
    }
    item = {
        "id": 33,
        "name": "release-evidence-2",
        "size_in_bytes": len(archive),
        "expired": case == "expired",
        "digest": "sha256:" + sha(archive) if case != "digest" else "broken",
    }
    calls = []

    def get(path):
        path = path.removeprefix("repos/example/demo/")
        calls.append(path)
        if case == "force_push" and path == "pulls/42" and calls.count(path) > 1:
            return encoded({**pr, "head": {"sha": base}})
        if path.startswith("contents/"):
            source = SOURCE if path.endswith(head) else "demo/settlement.before"
            body = (ROOT / source).read_bytes() if case != "source" else b"other"
            return encoded({"content": base64.b64encode(body).decode()})
        return {
            "pulls/42": encoded(pr),
            "actions/runs/70": encoded(run),
            "pulls/42/files": encoded([{"filename": SOURCE, "status": "modified"}]),
            "actions/runs/70/artifacts?name=release-evidence-2": encoded(
                {"total_count": 1, "artifacts": [item]}
            ),
            "actions/artifacts/33/zip": archive,
        }[path]

    return get


@pytest.mark.parametrize(
    "case",
    ["stale", "scope", "expired", "digest", "source", "force_push", "old_attempt"],
)
def test_reject_github(bundle, case):
    with pytest.raises(ValueError):
        fetch("example/demo", 42, 70, github_fixture(bundle, case))


@pytest.mark.parametrize("case", ["success", "failed"])
def test_github_import(bundle, db, case):
    run, _ = artifacts.persist(
        *fetch("example/demo", 42, 70, github_fixture(bundle, case))
    )
    report = server.assessment(run)
    assert report["github"]["number"] == 42
    assert report["green"] == (case == "success")
    assert json.loads(server.download(run, "workflow.json").body)["id"] == 70


@pytest.mark.parametrize(
    "issue",
    [
        "duplicate_probe",
        "duplicate_observation",
        "empty_map",
        "nonfinite",
        "reversed",
        "missing_offset",
        "bool_exit",
        "float_version",
        "extra_exit",
    ],
)
def test_corrupt_metadata_cannot_relabel_a_collected_run(bundle, issue):
    meta = json.loads(bundle["run.json"])
    match issue:
        case "duplicate_probe":
            bundle["run.json"] = b'{"probe":true,' + encoded(meta)[1:]
        case "duplicate_observation":
            key = "api-requests.json"
            duplicate = next(iter(json.loads(bundle[key])))
            bundle[key] = encoded({duplicate: []})[:-1] + b"," + bundle[key][1:]
        case "empty_map":
            calls = json.loads(bundle["api-requests.json"])
            calls[next(iter(calls))] = {}
            bundle["api-requests.json"] = encoded(calls)
        case "nonfinite":
            meta["unusable"] = float("nan")
        case "reversed":
            meta["started"] = "2999-01-01T00:00:00+00:00"
        case "missing_offset":
            meta["started"] = "2001-01-01T00:00:00"
        case "bool_exit":
            meta["exit"]["API"] = False
        case "float_version":
            meta["version"] = 2.0
        case "extra_exit":
            meta["exit"]["extra"] = 0
    if issue != "duplicate_probe":
        bundle["run.json"] = encoded(meta)
    with pytest.raises(ValueError):
        validate(bundle)


@pytest.mark.parametrize(
    "name,damage",
    [
        ("settlement.png", "signature"),
        ("settlement.png", "truncated"),
        ("settlement.png", "checksum"),
        ("payment.zip", "truncated"),
        ("account.zip", "broken-recording"),
    ],
)
def test_collected_attachment_corruption_is_rejected(bundle, name, damage):
    from assurance.intake.integrity import sample_trace

    raw = bundle[name]
    bundle[name] = {
        "signature": raw[:8],
        "truncated": raw[:-1],
        "checksum": raw[:-1] + bytes([raw[-1] ^ 1]),
        "broken-recording": sample_trace(complete=False),
    }[damage]
    with pytest.raises(ValueError, match="PNG|trace"):
        validate(bundle)
