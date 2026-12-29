"""Rehearse CI staging with the actual candidate collected by the full suite."""

import json
from datetime import datetime
from xml.etree import ElementTree as ET

import pytest
import yaml

from analysis_engine import ROOT
from artifacts import BROWSER_FILES, REQUIRED, pack, sha, unpack, validate
from github_import import fetch
from scripts import check_executions, ci_evidence, scorecard
from scripts import verification_contract as contract
from scripts.archive_privacy import LOG_NOTICE, TRACE_NOTICE, scan_archive
from tests.demo_commits14 import demo_commits
from tests.test_artifacts import github_fixture
from tests.verification_samples import store_results


@pytest.fixture
def candidate(tmp_path, bundle):
    return write_candidate(tmp_path, bundle, "a" * 40)


@pytest.fixture
def demo_candidate(tmp_path, bundle):
    base, head = demo_commits(tmp_path)
    run, env = write_candidate(tmp_path, bundle, head)
    return run, {**env, "DEMO_BASE": base}


def write_candidate(tmp_path, bundle, head):
    run = tmp_path / ".local/verification/one"
    run.mkdir(parents=True)
    info = json.loads(bundle["run.json"])
    info.update(head=head, tested=head, run="70", attempt="2")
    env = {
        "EVIDENCE_HEAD": head,
        "EVIDENCE_TESTED": head,
        "EVIDENCE_AFTER": str(int(datetime.fromisoformat(info["started"]).timestamp())),
        "GITHUB_RUN_ID": "70",
        "GITHUB_RUN_ATTEMPT": "2",
    }
    bundle["run.json"] = json.dumps(info).encode()
    store(run, pack(bundle), info["revision"])
    projection = contract.public_run(contract.inspect_results(run, "ci"), "ci")
    card = tmp_path / scorecard.RELATIVE
    card.parent.mkdir(parents=True)
    card.write_bytes(scorecard.encode(projection))
    (tmp_path / scorecard.CASES).write_bytes(
        contract.execution_document({"full": run}, card.read_bytes())
    )
    (tmp_path / "README.md").write_text(scorecard.section(projection))
    return run, env


def store(run, blob, revision):
    store_results(run, "ci", blob, revision)


def test_stage_anonymous_files_once_and_keep_the_original_private(candidate):
    run, env = candidate
    local = run.parents[1]
    original = (run / "evidence.zip").read_bytes()
    assert ci_evidence.stage(local, env) == sha(original)
    with pytest.raises(FileExistsError):
        ci_evidence.stage(local, env)
    assert not (local / "evidence.zip").exists()
    assert (run / "evidence.zip").read_bytes() == original
    assert {p.name for p in local.iterdir()} == {
        "verification",
        "public-summary.md",
        "public-summary.json",
        "public-cases.json",
        "check_executions.py",
    }
    summary = json.loads((local / "public-summary.json").read_bytes())
    assert summary["commit"] == env["EVIDENCE_HEAD"]
    assert summary["run_id"] == env["GITHUB_RUN_ID"]
    assert summary["attempt"] == env["GITHUB_RUN_ATTEMPT"]
    assert summary["runs"]["ci"]["passed"] == 8
    results = check_executions.verify(
        (local / "public-cases.json").read_bytes(),
        (local / "public-summary.json").read_bytes(),
        commit=env["EVIDENCE_HEAD"],
    )
    assert results["ci"]["passed"] == 8
    assert (local / "check_executions.py").read_bytes() == (
        ROOT / "scripts/check_executions.py"
    ).read_bytes()
    assert "private" not in json.dumps(summary).lower()
    assert (
        "Recovery runs in a separate job" in (local / "public-summary.md").read_text()
    )


@pytest.mark.parametrize("case", ["changed", "missing", "duplicate"])
def test_private_reports_gate_both_archive_and_public_summaries(candidate, case):
    run, env = candidate
    local = run.parents[1]
    if case == "changed":
        path = run / "engineering.json"
        path.write_bytes(path.read_bytes() + b"\n")
    elif case == "missing":
        (run / "mutations.xml").unlink()
    else:
        path = run / "accessibility.json"
        rows = json.loads(path.read_bytes())
        rows[0] = rows[1]
        path.write_text(json.dumps(rows))
        manifest = run / "summary.json"
        data = json.loads(manifest.read_bytes())
        data["checks"]["accessibility"]["report_sha256"] = sha(path.read_bytes())
        manifest.write_text(json.dumps(data))
    with pytest.raises(ci_evidence.EvidenceError, match="matching reports"):
        ci_evidence.stage(local, env)
    assert not (local / "evidence.zip").exists()
    assert not list(local.glob("public-summary.*"))


@pytest.mark.parametrize(
    "stage", ["doctor", "adjudication", "suites-live", "pytest", "java", "playwright"]
)
def test_candidate_without_a_required_check_cannot_stage(candidate, stage):
    run, env = candidate
    manifest = run / "summary.json"
    data = json.loads(manifest.read_text())
    del data["checks"][stage]
    manifest.write_text(json.dumps(data))
    with pytest.raises(ci_evidence.EvidenceError):
        ci_evidence.stage(run.parents[1], env)
    assert not (run.parents[1] / "evidence.zip").exists()
    assert not (run.parents[1] / "public-summary.md").exists()


@pytest.mark.parametrize(
    "case",
    ["missing", "empty", "ambiguous", "linked", "replaced", "failed", "wrong_mode"],
)
def test_missing_or_uncertain_evidence_never_stages(candidate, case):
    run, env = candidate
    path = run / "evidence.zip"
    if case == "missing":
        path.unlink()
    elif case == "empty":
        path.write_bytes(b"")
    elif case == "ambiguous":
        other = run.with_name("two")
        other.mkdir()
        (other / path.name).write_bytes(path.read_bytes())
    elif case == "linked":
        path.symlink_to(path.rename(run / "other.zip"))
    elif case == "replaced":
        # A valid ZIP can carry a changed comment without altering its tests.
        path.write_bytes(path.read_bytes() + b"changed")
    else:
        summary = run / "summary.json"
        info = json.loads(summary.read_text())
        info.update({"passed": False} if case == "failed" else {"mode": "full"})
        summary.write_text(json.dumps(info))
    with pytest.raises(ci_evidence.EvidenceError):
        ci_evidence.stage(run.parents[1], env)
    assert not (run.parents[1] / "evidence.zip").exists()


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("head", "b" * 40),
        ("tested", "b" * 40),
        ("attempt", "1"),
        ("run", "71"),
        ("probe", True),
        ("revision", "0" * 64),
        ("started", "2000-01-01T00:00:00+00:00"),
        ("ended", "2999-01-01T00:00:00+00:00"),
    ],
)
def test_matching_digest_cannot_excuse_wrong_provenance(
    candidate, bundle, field, value
):
    run, env = candidate
    info = json.loads(bundle["run.json"])
    bundle["run.json"] = json.dumps({**info, field: value}).encode()
    store(run, pack(bundle), info["revision"])
    with pytest.raises(ci_evidence.EvidenceError):
        ci_evidence.stage(run.parents[1], env)
    assert not (run.parents[1] / "evidence.zip").exists()


@pytest.mark.parametrize("case", ["checkout", "trace", "source", "failed_test"])
def test_candidate_must_be_complete_and_pass(candidate, bundle, case):
    run, env = candidate
    info = json.loads(bundle["run.json"])
    if case == "checkout":
        env["EVIDENCE_TESTED"] = "f" * 40
    elif case == "trace":
        del bundle["payment.zip"]
    elif case == "source":
        bundle["test-sources.json"] += b"changed"
    elif case == "failed_test":
        report = ET.fromstring(bundle["api.xml"])
        suite = report.find("testsuite")
        suite.set("failures", "1")
        ET.SubElement(suite.find("testcase"), "failure")
        bundle["api.xml"] = ET.tostring(report)
        info["exit"]["API"] = 1
        bundle["run.json"] = json.dumps(info).encode()
    store(run, pack(bundle), info["revision"])
    with pytest.raises(ValueError):
        ci_evidence.stage(run.parents[1], env)
    assert not (run.parents[1] / "evidence.zip").exists()


@pytest.mark.parametrize("blob", [b"private trace", pack({"run.json": b"private log"})])
def test_malformed_evidence_fails_without_printing_contents(
    candidate, blob, monkeypatch, capsys
):
    run, env = candidate
    store(run, blob, "0" * 64)
    for key, value in env.items():
        monkeypatch.setenv(key, value)
    monkeypatch.setattr(ci_evidence, "ROOT", run.parents[2])
    with pytest.raises(SystemExit, match="^Invalid candidate evidence or CI workspace"):
        ci_evidence.main()
    assert capsys.readouterr() == ("", "")
    assert not (run.parents[1] / "evidence.zip").exists()


def test_workflow_requires_validated_archive_and_upload():
    path = ROOT / ".github/workflows/evidence.yml"
    steps = yaml.safe_load(path.read_text())["jobs"]["verify"]["steps"]
    upload = next(
        step
        for step in steps
        if step.get("with", {}).get("name")
        == "release-evidence-${{ github.run_attempt }}"
    )
    fetch = steps[0]["with"]["fetch-depth"]
    assert "vars.RI_DEMO_EVIDENCE_HEAD == github.event.pull_request.head.sha" in fetch
    assert "&& '0' || '1'" in fetch
    tests, gate = steps[steps.index(upload) - 2 : steps.index(upload)]
    assert tests["id"] == "tests"
    assert tests["run"].splitlines() == [
        'export EVIDENCE_TESTED="$(git rev-parse HEAD)"',
        'export EVIDENCE_AFTER="$(date -u +%s)"',
        'echo "after=$EVIDENCE_AFTER" >> "$GITHUB_OUTPUT"',
        "sh verify.sh ci",
    ]
    assert not tests.get("continue-on-error") and "if" not in tests
    assert gate["run"].splitlines() == [
        'export EVIDENCE_TESTED="$(git rev-parse HEAD)"',
        ".venv/bin/python -m scripts.ci_evidence",
    ]
    assert gate["env"]["EVIDENCE_AFTER"] == "${{ steps.tests.outputs.after }}"
    assert not gate.get("continue-on-error") and "if" not in gate
    assert gate["env"]["RI_DEMO_EVIDENCE_HEAD"] == "${{ vars.RI_DEMO_EVIDENCE_HEAD }}"
    assert gate["id"] == "checked"
    assert not upload.get("continue-on-error")
    assert upload["if"].split(" && ") == [
        "success()",
        "steps.checked.outputs.demo == 'true'",
        "github.event_name == 'pull_request'",
        "github.event.pull_request.head.repo.full_name == github.repository",
        "github.event.pull_request.base.repo.full_name == github.repository",
        "github.head_ref == 'ri-demo/retry'",
        "github.base_ref == 'ri-demo/baseline'",
        "github.event.pull_request.state == 'open'",
        "github.event.pull_request.draft == false",
        "github.event.pull_request.changed_files == 1",
        "vars.RI_DEMO_EVIDENCE_HEAD == github.event.pull_request.head.sha",
    ]
    assert upload["with"]["retention-days"] == 1
    assert upload["with"]["path"] == ".local/evidence.zip"
    assert upload["with"]["if-no-files-found"] == "error"
    assert upload["with"]["include-hidden-files"] is True
    verification = next(
        s
        for s in steps
        if s.get("with", {}).get("name") == "verification-${{ github.run_attempt }}"
    )
    paths = verification["with"]["path"].splitlines()
    assert verification["if"] == "success()"
    assert paths == [
        ".local/public-summary.json",
        ".local/public-summary.md",
        ".local/public-cases.json",
        ".local/check_executions.py",
    ]
    assert sum("evidence.zip" in s.get("with", {}).get("path", "") for s in steps) == 1


def test_changed_public_case_records_rejected_before_writing(candidate, tmp_path):
    run, env = candidate
    data = tmp_path / scorecard.CASES
    data.write_bytes(data.read_bytes().replace(b'"passed"', b'"failed"', 1))
    with pytest.raises(ci_evidence.EvidenceError, match="execution records"):
        ci_evidence.stage(run.parents[1], env)
    assert {p.name for p in run.parents[1].iterdir()} == {"verification"}


def test_workflow_rechecks_recovery_before_upload():
    path = ROOT / ".github/workflows/evidence.yml"
    steps = yaml.safe_load(path.read_text())["jobs"]["recovery"]["steps"]
    upload = next(
        step
        for step in steps
        if step.get("with", {}).get("name") == "recovery-${{ github.run_attempt }}"
    )
    tests, gate = steps[steps.index(upload) - 2 : steps.index(upload)]
    assert tests["id"] == "tests"
    assert tests["run"].splitlines() == [
        'export EVIDENCE_TESTED="$(git rev-parse HEAD)"',
        "sh verify.sh recovery",
    ]
    assert not tests.get("continue-on-error") and "if" not in tests
    assert gate["id"] == "checked"
    assert gate["run"].splitlines() == [
        'export EVIDENCE_TESTED="$(git rev-parse HEAD)"',
        ".venv/bin/python -m scripts.ci_evidence --recovery",
    ]
    assert not gate.get("continue-on-error") and "if" not in gate
    assert upload["if"] == "success()"
    assert upload["with"]["path"] == ".local/public-recovery.json"


def test_no_other_successful_upload_can_expand_the_allowed_files():
    path = ROOT / ".github/workflows/evidence.yml"
    jobs = yaml.safe_load(path.read_text())["jobs"]
    uploads = [
        (job, step.get("if"), step["with"]["path"].splitlines())
        for job, config in jobs.items()
        for step in config["steps"]
        if step.get("uses", "").startswith("actions/upload-artifact@")
        and step.get("if") != "failure()"
    ]
    assert len(uploads) == 3
    assert [paths for _, condition, paths in uploads if condition == "success()"] == [
        [
            ".local/public-summary.json",
            ".local/public-summary.md",
            ".local/public-cases.json",
            ".local/check_executions.py",
        ],
        [".local/public-recovery.json"],
    ]


def demo_settings(tmp_path, env, issue=None):
    repo = "example/demo"
    head = env["EVIDENCE_HEAD"]
    pr = {
        "state": "open",
        "draft": False,
        "changed_files": 1,
        "head": {"sha": head, "ref": "ri-demo/retry", "repo": {"full_name": repo}},
        "base": {
            "sha": env.get("DEMO_BASE", "c" * 40),
            "ref": "ri-demo/baseline",
            "repo": {"full_name": repo},
        },
    }
    if issue in ("draft", "state", "changed_files"):
        pr[issue] = {"draft": True, "state": "closed", "changed_files": 2}[issue]
    if issue in ("head", "base"):
        pr[issue]["repo"]["full_name"] = "different/checkout"
    if issue == "branch":
        pr["head"]["ref"] = "ordinary"
    if issue == "target":
        pr["base"]["ref"] = "main"
    if issue == "missing_base":
        del pr["base"]["sha"]
    if issue == "wrong_ref":
        pr["base"]["sha"] = "HEAD~1"
    if issue == "unknown_base":
        pr["base"]["sha"] = "b" * 40
    if issue == "new_head":
        pr["head"]["sha"] = "b" * 40
    event = tmp_path / "event.json"
    event.write_text(
        json.dumps({"pull_request": pr}) if issue != "invalid" else "!invalid"
    )
    return {
        **env,
        "GITHUB_REPOSITORY": repo,
        "GITHUB_EVENT_PATH": str(event),
        "GITHUB_EVENT_NAME": issue
        if issue in ("push", "workflow_dispatch")
        else "pull_request",
        "RI_DEMO_EVIDENCE_HEAD": {"no_opt_in": "", "wrong_sha": "f" * 40}.get(
            issue, head
        ),
    }


@pytest.mark.parametrize(
    "issue",
    [
        "push",
        "workflow_dispatch",
        "no_opt_in",
        "wrong_sha",
        "new_head",
        "draft",
        "state",
        "changed_files",
        "head",
        "base",
        "branch",
        "target",
        "invalid",
        "missing_base",
        "wrong_ref",
        "unknown_base",
    ],
)
def test_ignored_opt_in_never_stages_a_demo(demo_candidate, tmp_path, issue):
    run, env = demo_candidate
    settings = demo_settings(tmp_path, env, issue)
    assert not ci_evidence.demo_enabled(settings, tmp_path)
    ci_evidence.stage(run.parents[1], settings)
    assert not (run.parents[1] / "evidence.zip").exists()
    assert (run.parents[1] / "public-cases.json").is_file()


@pytest.mark.parametrize("approved", [True, False])
def test_workflow_output_matches_what_was_actually_staged(
    demo_candidate, tmp_path, monkeypatch, approved
):
    run, env = demo_candidate
    output = tmp_path / "step-output"
    settings = demo_settings(tmp_path, env, None if approved else "no_opt_in")
    for key, value in settings.items():
        monkeypatch.setenv(key, value)
    monkeypatch.setenv("GITHUB_OUTPUT", str(output))
    monkeypatch.setattr(ci_evidence, "ROOT", tmp_path)
    ci_evidence.main()
    assert output.read_text() == ("demo=true\n" if approved else "demo=false\n")
    assert (run.parents[1] / "evidence.zip").is_file() is approved


def test_approved_synthetic_import_preserves_outcomes_without_runner_data(
    demo_candidate, tmp_path
):
    run, env = demo_candidate
    original = (run / "evidence.zip").read_bytes()
    settings = demo_settings(tmp_path, env)
    assert ci_evidence.demo_enabled(settings, tmp_path)
    ci_evidence.stage(run.parents[1], settings)
    projected = (run.parents[1] / "evidence.zip").read_bytes()
    assert projected != original and scan_archive(projected)["archives"] == 4
    files = unpack(projected, REQUIRED | BROWSER_FILES)
    assert files["api.log"] == files["browser.log"] == LOG_NOTICE
    assert b"hostname" not in files["api.xml"] + files["browser.xml"]
    for name in ("account.zip", "payment.zip", "settlement.zip"):
        assert (
            unpack(files[name], {"test.trace", "routes.network"})["test.trace"]
            == TRACE_NOTICE
        )
    assert json.loads(files["run.json"])["projection"] == "normalized-synthetic-calls-1"
    imported, metadata = fetch(
        "example/demo",
        42,
        70,
        github_fixture(
            files, "success", head=env["EVIDENCE_HEAD"], base=env["DEMO_BASE"]
        ),
    )
    assert metadata["head"] == env["EVIDENCE_HEAD"]
    old = validate(unpack(original, REQUIRED | BROWSER_FILES))
    new = validate(imported)
    assert new["complete"] and len(new["tests"]) == 9
    assert [t["calls"] for t in old["tests"]] == [t["calls"] for t in new["tests"]]


def test_unsafe_demo_aborts_before_publishing_any_output(
    demo_candidate, tmp_path, monkeypatch
):
    run, env = demo_candidate
    monkeypatch.setattr(
        ci_evidence, "demo_archive", lambda _: pack({"trace.zip": b"unsafe"})
    )
    with pytest.raises(ValueError):
        ci_evidence.stage(run.parents[1], demo_settings(tmp_path, env))
    assert {p.name for p in run.parents[1].iterdir()} == {"verification"}


@pytest.mark.parametrize(
    "issue",
    [
        "wrong_base",
        "wrong_provider",
        "unrelated",
        "extra",
        "removed",
        "link",
        "stale_checkout",
    ],
)
def test_synthetic_opt_in_checks_the_actual_commits(tmp_path, bundle, issue):
    base, head = demo_commits(tmp_path, issue)
    run, env = write_candidate(tmp_path, bundle, head)
    settings = demo_settings(tmp_path, {**env, "DEMO_BASE": base})
    assert not ci_evidence.demo_enabled(settings, tmp_path)
    ci_evidence.stage(run.parents[1], settings)
    assert (run.parents[1] / "public-cases.json").is_file()
    assert not (run.parents[1] / "evidence.zip").exists()
