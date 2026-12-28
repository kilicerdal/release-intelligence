"""Offline checks of project intake, executable investigations and cited assistance."""

import hashlib
import io
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path
from zipfile import ZipFile

import httpx
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from assurance.counsel import assistant, compare, protocol
from assurance.field import ROOT, api, archive, lab, project
from assurance.history import gitstore
from assurance.rollout import cli


@pytest.mark.parametrize(
    "domain,observed,expected,count",
    [
        ("payments", [6000, 5000], [6000], 40),
        ("reservations", None, "H21", 20),
        ("claims", ["L1"], ["L1", "L2"], 20),
        ("library", True, False, 20),
        ("fulfillment", 1, 2, 40),
    ],
)
def test_benchmark_has_a_real_failure_and_clean_control_in_each_group(
    domain, observed, expected, count
):
    report = archive.verify()
    assert report["runs"] == 800
    group = next(row for row in report["domains"] if row["domain"] == domain)
    assert group["cases"] == group["repaired"] == 80
    assert group["detected"] == count
    assert group["controlPass"] == 80 - count
    assert len({json.dumps(lab.fixture(domain, i)[0]) for i in range(80)}) == 80
    case = archive.show(domain, 0)
    assert case["blocked"] and case["repaired"]
    assert json.dumps(case["candidate"]) == json.dumps(observed)
    assert (
        json.dumps(case["expected"])
        == json.dumps(case["repair"])
        == json.dumps(expected)
    )
    assert not lab.run(domain, 79)["blocked"]


def test_package_is_repeatable_self_contained_and_rejects_edited_observations(tmp_path):
    raw = archive.package()
    assert raw == archive.package()
    with ZipFile(io.BytesIO(raw)) as bundle:
        checksums = bundle.read("SHA256SUMS").decode().splitlines()
        assert set(bundle.namelist()) == {
            "results.json",
            "observations.json",
            "run.py",
            "repair.diff",
            "README.md",
            "LICENSE",
            "SHA256SUMS",
        }
        assert checksums == [
            f"{hashlib.sha256(bundle.read(name)).hexdigest()}  {name}"
            for name in sorted(set(bundle.namelist()) - {"SHA256SUMS"})
        ]
        assert b"+def repair(" in bundle.read("repair.diff")
        bundle.extractall(tmp_path)
    command = [sys.executable, "-I", "-S", str(tmp_path / "run.py"), "--verify"]
    run = subprocess.run(command, cwd=tmp_path, capture_output=True, check=True)
    assert json.loads(run.stdout) == lab.benchmark()
    file = tmp_path / "observations.json"
    saved = json.loads(file.read_bytes())
    saved["library"][0]["repair"] = 0  # Numeric zero must never compare equal to false.
    file.write_text(json.dumps(saved, indent=2) + "\n")
    rejected = subprocess.run(command, cwd=tmp_path, capture_output=True, check=False)
    assert rejected.returncode and b"Evidence differs" in rejected.stderr


@pytest.fixture
def client(monkeypatch):
    monkeypatch.delenv("RI_ACCESS_FILE", raising=False)
    monkeypatch.delenv("RI_ASSISTANT_PORT", raising=False)
    app = FastAPI()
    app.include_router(api.router)
    with TestClient(app) as test:
        yield test


def test_api_offline_end_to_end(client):
    assert client.get("/field/options").json() == {
        "model": False,
        "domains": list(lab.TRIALS),
    }
    chosen = {"domain": "library", "index": 0}
    row = client.post("/field/run", json=chosen).json()
    assert row["input"] == {"due": "2028-02-29", "returned": "2028-02-29"}
    result = client.post(
        "/field/ask", json={**chosen, "question": "How do I reproduce the bug?"}
    ).json()
    assert result["decision"] == "BLOCK"
    assert result["citations"][0]["proof"] == row
    assert {c["id"] for c in result["citations"]} == {"result", "cause", "test"}
    reply = client.get("/field/bundle.zip")
    assert reply.headers["cache-control"] == "no-store"
    assert reply.headers["content-type"] == "application/zip"
    assert reply.content == archive.package()


@pytest.mark.parametrize(
    "extra",
    [
        {"index": -1},
        {"index": 80},
        {"index": True},
        {"index": "1"},
        {"domain": "custom"},
        {"question": "  "},
        {"question": "a\nb"},
        {"question": "x" * 321},
        {"model": 1},
        {"path": "./user-project"},
    ],
)
def test_ask_rejects_unbounded_or_ambiguous_requests(client, extra):
    body = {"domain": "claims", "index": 1, "question": "why", **extra}
    assert client.post("/field/ask", json=body).status_code == 422


def test_project_scope_applies_to_all_field_routes(client, monkeypatch, tmp_path):
    policy = tmp_path / "roles.json"
    policy.write_text(
        json.dumps(
            {
                "reader": {
                    "digest": hashlib.sha256(b"sample").hexdigest(),
                    "projects": ["other"],
                    "role": "reader",
                }
            }
        )
    )
    monkeypatch.setenv("RI_ACCESS_FILE", str(policy))
    for path in ["run", "ask", "options", "bundle.zip"]:
        method = client.get if path in {"options", "bundle.zip"} else client.post
        assert method(f"/field/{path}").status_code == 401
        assert method(f"/field/{path}", auth=("reader", "sample")).status_code == 403


@pytest.mark.parametrize("missing", [False, True])
def test_drift_stops_replay_and_answers(client, monkeypatch, tmp_path, missing):
    monkeypatch.setattr(archive, "DATA", tmp_path)
    if not missing:
        (tmp_path / "benchmark.json").write_text("{}")
    assert client.get("/field/bundle.zip").status_code == 503
    body = {"domain": "payments", "index": 0}
    assert client.post("/field/run", json=body).status_code == 503
    assert (
        client.post("/field/ask", json={**body, "question": "why"}).status_code == 503
    )


@pytest.fixture
def repository(tmp_path, monkeypatch):
    repo = gitstore.build(
        tmp_path / "demo project",
        [
            ("main", 0, {"cost.py": b"old\n"}),
            ("main", 1, {"cost.py": b"committed\nnew\n", "image": b"\0binary"}),
            ("main", 2, {"cost.py": b"fixed\n"}),
        ],
    )
    for key in os.environ.copy():
        if key.startswith("GIT_"):
            monkeypatch.delenv(key)
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", os.devnull)
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")
    monkeypatch.chdir(repo)
    Path("report.xml").write_text(
        '<testsuite tests="1"><testcase classname="Cost" name="exact">'
        "<failure>private details</failure><system-out>private log</system-out>"
        "</testcase></testsuite>"
    )
    return repo


def test_onboard_cli_exports_all_directions_and_only_selected_evidence(repository):
    command = [
        str(ROOT / "ri"),
        "onboard",
        "--name",
        "lab/demo",
        "--ref",
        "main~2",
        "--ref",
        "main~1",
        "--ref",
        "main",
        "--junit",
        "main~1",
        "report.xml",
    ]
    before = {p: p.read_bytes() for p in repository.rglob("*") if p.is_file()}
    reply = subprocess.run(command, capture_output=True, check=True)
    result = json.loads(reply.stdout)
    assert result["revisions"] == 3 and result["comparisons"] == 6
    assert result["patches"] is False
    output = Path(result["output"])
    assert output.parent == Path(".local") and not output.stat().st_mode & 0o077
    raw = output.read_bytes()
    assert b"private" not in raw and b"committed" not in raw
    data = json.loads(raw)
    assert data["repo"] == "lab/demo" and data["schema"] == "ri-project-1"
    assert [row["tests"] for row in data["revisions"]] == [
        {},
        {"Cost::exact": "failure"},
        {},
    ]
    ids = [gitstore.resolve(repository, ref) for ref in ("main~2", "main~1", "main")]
    assert [row["id"] for row in data["revisions"]] == ids
    directions = {(pair["base"], pair["head"]): pair["files"] for pair in data["pairs"]}
    assert set(directions) == {(x, y) for x in ids for y in ids if x != y}
    assert directions[ids[0], ids[1]] == [
        {"path": "cost.py", "added": 2, "removed": 1, "patch": ""},
        {"path": "image", "added": None, "removed": None, "patch": ""},
    ]
    assert directions[ids[1], ids[0]][0]["removed"] == 2
    assert before == {
        p: p.read_bytes()
        for p in repository.rglob("*")
        if p.is_file() and ".local" not in p.relative_to(repository).parts
    }


def test_patch_opt_in_keeps_direction_and_binary_boundaries(repository):
    data = project.snapshot("lab/demo", ["main~2", "main~1"], [], True)
    forward, reverse = [pair["files"] for pair in data["pairs"]]
    assert "-old\n+committed\n+new" in forward[0]["patch"]
    assert "-committed\n-new\n+old" in reverse[0]["patch"]
    assert forward[1]["patch"] == reverse[1]["patch"] == ""


@pytest.mark.parametrize(
    "extra",
    [
        ["--ref", "HEAD"],
        ["--ref", "main~1", "--junit", "other", "report.xml"],
        ["--ref", "missing"],
        [
            "--ref",
            "main~1",
            "--junit",
            "main",
            "report.xml",
            "--junit",
            "main",
            "report.xml",
        ],
        ["--ref", "main:cost.py"],
        ["--ref", "main~1", "--junit", "main", "link.xml"],
    ],
)
def test_onboard_cli_rejects_ambiguous_or_bad_refs_and_reports(repository, extra):
    Path("link.xml").symlink_to("report.xml")
    with pytest.raises(SystemExit) as error:
        cli.main(["onboard", "--name", "lab/demo", "--ref", "main", *extra])
    assert error.value.code == 2 and not Path(".local").exists()


def test_onboard_rejects_large_snapshots_and_redirected_output(repository, monkeypatch):
    Path(".local").symlink_to(repository.parent, target_is_directory=True)
    with pytest.raises(SystemExit) as error:
        cli.main(["onboard", "--name", "lab/demo", "--ref", "main", "--ref", "main~1"])
    assert error.value.code == 2
    assert not list(repository.parent.glob("project-*.json"))
    monkeypatch.setattr(project, "MAX_SIZE", 10)
    with pytest.raises(ValueError, match="4 MB"):
        project.snapshot("lab/demo", ["main", "main~1"], [])


def test_rollout_claims_stay_scoped_to_the_actual_payment_case():
    result = assistant.answer("payments", 0, "exposure and recovery", False)
    citations = result["citations"]
    assert {row["id"] for row in citations} == {"result", "exposure", "recovery"}
    assert (
        result["digest"]
        == hashlib.sha256(json.dumps(citations, sort_keys=True).encode()).hexdigest()
    )
    for domain, case in [("payments", 1), ("library", 0)]:
        unknown = assistant.answer(domain, case, "exposure and recovery", False)
        assert unknown["decision"] == "UNKNOWN" and unknown["citations"] == []
    assert assistant.answer("claims", 1, "verdict", False)["decision"] == "MATCH"


@pytest.mark.parametrize(
    "plan",
    [
        {"decision": "MATCH", "citations": ["result"]},
        {"decision": "BLOCK", "citations": []},
        {"decision": "BLOCK", "citations": ["unknown"]},
        {"decision": "BLOCK", "citations": ["fix", "fix"]},
        {"decision": "BLOCK", "citations": ["test"], "statement": "trust me"},
    ],
)
def test_untrusted_model_plans_cannot_change_the_replay(monkeypatch, plan):
    monkeypatch.setattr(assistant, "local_plan", lambda *_: plan)
    reference = assistant.answer("library", 0, "fix", False)
    result = assistant.answer("library", 0, "fix", True)
    assert result["warning"]
    assert {**result, "warning": ""} == reference


@pytest.mark.parametrize(
    "scenario", ["valid", "array", "remote", "stale", "incomplete", "duplicate"]
)
def test_model_request_is_local_pinned_and_fails_closed(monkeypatch, scenario):
    monkeypatch.setenv("RI_ASSISTANT_PORT", "11510")
    model = assistant.MODEL
    pinned = json.loads((protocol.DATA / "start.json").read_bytes())["models"][model]
    calls = []

    def transport(request):
        assert request.url.host == "127.0.0.1" and request.url.port == 11510
        calls.append(request.url.path)
        if request.url.path == "/api/tags":
            record = {
                "name": model,
                "digest": "stale" if scenario == "stale" else pinned,
            }
            if scenario == "remote":
                record["remote_host"] = "example.invalid"
            return httpx.Response(200, json={"models": [record]})
        assert request.url.path == "/api/chat" and request.method == "POST"
        payload = json.loads(request.content)
        assert payload["model"] == model and payload["stream"] is False
        content = '{"decision":"BLOCK","citations":["fix"]}'
        if scenario == "duplicate":
            content = '{"decision":"MATCH","decision":"BLOCK","citations":["fix"]}'
        body = {
            "model": model,
            "message": {"content": content},
            "done": scenario != "incomplete",
            "done_reason": "stop",
        }
        return httpx.Response(200, json=[] if scenario == "array" else body)

    real_client = httpx.Client

    def offline(**options):
        assert options["trust_env"] is False
        return real_client(transport=httpx.MockTransport(transport), **options)

    monkeypatch.setattr(httpx, "Client", offline)
    result = assistant.answer("claims", 0, "test", True)
    assert calls == (
        ["/api/tags"] if scenario in {"remote", "stale"} else ["/api/tags", "/api/chat"]
    )
    assert result["decision"] == "BLOCK"
    if scenario == "valid":
        assert result["method"] == model and not result["warning"]
        assert [c["id"] for c in result["citations"]] == ["result", "fix"]
    else:
        assert result["method"] == "Evidence search" and result["warning"]
        assert [c["id"] for c in result["citations"]] == ["result", "test"]


def test_sealed_study_recomputes_every_pair_and_rejects_changed_receipts(tmp_path):
    report = compare.verify()
    assert report == json.loads((protocol.DATA / "report.json").read_bytes())
    assert len(report["panels"]) == 8 and sum(p["n"] for p in report["panels"]) == 288
    assert len(report["pairs"]) == 12
    for pair in report["pairs"]:
        left, right = [report["panels"][pair[key]] for key in ("left", "right")]
        assert right["exact"] - left["exact"] == len(pair["gains"]) - len(
            pair["losses"]
        )
        assert pair["recommend"] == bool(
            pair["gains"]
            and not (
                pair["losses"]
                or pair["newUnsafe"]
                or pair["newInvalid"]
                or right["falseApprovals"]
            )
        )
    folder = shutil.copytree(protocol.DATA, tmp_path / "study")
    replies = folder / "model-1.json"
    replies.write_bytes(replies.read_bytes() + b"\n")
    with pytest.raises(ValueError, match="hash mismatch"):
        compare.verify(folder)


def test_pairing_requires_shared_order_and_receipts():
    rows = [{"id": "a"}, {"id": "b"}]
    with pytest.raises(ValueError, match="Different receipts"):
        compare.compare({"rows": rows}, {"rows": rows[::-1]}, "Evidence")


def test_contradiction_guard_records_residual_false_approvals():
    trial = {
        "row": {"id": "case", "observed": 20, "asserted": True},
        "answer": {"action": "HOLD", "expected": 19, "cite": "case"},
        "completeTarget": "HOLD",
        "family": "example",
    }

    def grade(expected):
        value = {"action": "PASS", "expected": expected, "cite": "case"}
        return compare.grade(
            trial, {"response": json.dumps(value), "done": True, "reason": "stop"}
        )

    # One PASS contradicts its own calculation. The other consistently miscalculates.
    summary = compare.summarize([grade(19), grade(20)])
    assert summary["falseApprovals"] == 2
    assert summary["prevented"] == summary["remaining"] == 1
    assert (
        protocol.guard(
            {"id": "case", "observed": 20},
            {"action": "PASS", "expected": 20, "cite": "case"},
        )
        == "REVIEW"
    )


def test_changed_recovery_evidence_cannot_support_a_claim(tmp_path, monkeypatch):
    reports = tmp_path / "evaluation"
    stored = reports / "v8.0"
    stored.mkdir(parents=True)
    (stored / "rollout.json").write_text('{"candidate":{"rollbackRemaining":0}}')
    monkeypatch.setattr(assistant, "DATA", reports / "v10/counsel")
    with pytest.raises(ValueError, match="incident has changed"):
        assistant.answer("payments", 0, "How many corrections?", False)


def test_java_investigation_download_matches_cli_and_fails_closed(client, monkeypatch):
    from scripts import regression129

    reply = client.get("/field/regression.zip")
    assert reply.status_code == 200
    assert reply.content == regression129.package()
    assert reply.headers["cache-control"] == "no-store"
    assert reply.headers["content-type"] == "application/zip"
    assert "LOAN-14-investigation.zip" in reply.headers["content-disposition"]

    def changed():
        raise ValueError("private diagnostic")

    monkeypatch.setattr(regression129, "package", changed)
    rejected = client.get("/field/regression.zip")
    assert rejected.status_code == 503
    assert "private" not in rejected.text
