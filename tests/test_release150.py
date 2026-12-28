"""Exercise both sides of the hosted handoff without contacting GitHub."""

import json
import subprocess

import pytest

from scripts import check_executions, ci_evidence, pages_gate
from scripts import verification_contract as contract
from tests.test_executions13 import invoke, sample
from tests.test_launch import workflow

COMMIT = "4" * 40
ENV = {
    "EVIDENCE_HEAD": COMMIT,
    "EVIDENCE_TESTED": COMMIT,
    "GITHUB_RUN_ID": "70",
    "GITHUB_RUN_ATTEMPT": "2",
}
RECOVERY = {"passed": True, "checks": {"recovery": {"report_sha256": "1" * 64}}}


@pytest.mark.parametrize(
    "key,value",
    [
        ("EVIDENCE_HEAD", "3" * 40),
        ("EVIDENCE_TESTED", "wrong"),
        ("GITHUB_RUN_ID", "0"),
        ("GITHUB_RUN_ID", "1\n"),
        ("GITHUB_RUN_ATTEMPT", "-2"),
        ("GITHUB_RUN_ATTEMPT", True),
    ],
)
def test_unverified_recovery_identity_rejected(key, value):
    with pytest.raises(ValueError):
        ci_evidence.recovery_receipt(RECOVERY, {**ENV, key: value})


def test_match_downloaded_files_in_standalone_checker(tmp_path):
    cases, report = sample(tmp_path, "ci")
    receipt = tmp_path / "public-recovery.json"
    receipt.write_bytes(ci_evidence.recovery_receipt(RECOVERY, ENV))
    args = [
        "--commit",
        COMMIT,
        "--run-id",
        "70",
        "--attempt",
        "2",
        "--recovery",
        receipt.name,
    ]
    result = invoke(tmp_path, cases, report, *args)
    assert result.returncode == 0 and "Recovery passed" in result.stdout
    assert invoke(tmp_path, cases, report, *args, "--attempt", "3").returncode == 1
    assert invoke(tmp_path, cases, report, *args, "--run-id", "71").returncode == 1
    assert invoke(tmp_path, cases, report, "--attempt", "2").returncode == 2


@pytest.mark.parametrize(
    "key,value",
    [
        ("run_id", "71"),
        ("run_id", 70),
        ("attempt", "3"),
        ("commit", "b" * 40),
        ("mode", "ci"),
        ("schema", "unknown"),
        ("passed", False),
        ("passed", 1),
        ("report_sha256", "bad"),
        ("unexpected", True),
    ],
)
def test_recovery_from_another_run_or_corrupt_copy_rejected(tmp_path, key, value):
    cases, report = sample(tmp_path, "ci")
    record = json.loads(ci_evidence.recovery_receipt(RECOVERY, ENV))
    record[key] = value
    with pytest.raises(check_executions.Mismatch):
        check_executions.verify(cases, report, recovery=contract.encoded(record))


def test_previous_ci_totals_still_recount_but_cannot_claim_recovery(tmp_path):
    cases, summary = sample(tmp_path, "ci")
    old = json.loads(summary)
    old["schema"] = "ri-verification-1"
    del old["run_id"], old["attempt"]
    report = contract.encoded(old)
    ledger = contract.encoded(
        {**json.loads(cases), "summary_sha256": check_executions.digest(report)}
    )
    assert check_executions.verify(ledger, report)["ci"]["passed"] == 8
    with pytest.raises(check_executions.Mismatch, match="workflow-bound"):
        check_executions.verify(
            ledger, report, recovery=ci_evidence.recovery_receipt(RECOVERY, ENV)
        )


def test_receipt_matches_downloaded_files_before_showing_links():
    jobs = workflow("evidence")["jobs"]
    assert (
        jobs["recovery"]["env"]["EVIDENCE_HEAD"]
        == jobs["verify"]["env"]["EVIDENCE_HEAD"]
    )
    steps = jobs["receipt"]["steps"]
    assert [
        step["with"]["name"]
        for step in steps
        if step.get("uses", "").startswith("actions/download-artifact@")
    ] == [
        "verification-${{ github.run_attempt }}",
        "recovery-${{ github.run_attempt }}",
    ]
    command = steps[-2]["run"]
    for fragment in (
        "python3 -I -S scripts/check_executions.py",
        "primary/public-cases.json",
        "primary/public-summary.json",
        "--recovery",
        "recovery/public-recovery.json",
        '--commit "$GITHUB_SHA"',
        '--run-id "$GITHUB_RUN_ID"',
        '--attempt "$GITHUB_RUN_ATTEMPT"',
    ):
        assert fragment in command
    subprocess.run(["bash", "-n"], input=command, text=True, check=True)


PREVIEW = {
    "APPROVED_COMMIT": COMMIT,
    "GITHUB_SHA": COMMIT,
    "GITHUB_REPOSITORY": "example/demo",
    "GITHUB_REF": "refs/heads/main",
    "EVIDENCE_RUN_ID": "70",
    "APPROVED_SHA256": "1" * 64,
    "HTML_SHA256": "1" * 64,
}
SUCCESS = {
    "id": 70,
    "event": "push",
    "path": ".github/workflows/evidence.yml",
    "head_sha": COMMIT,
    "head_branch": "main",
    "status": "completed",
    "conclusion": "success",
    "run_attempt": 2,
    "repository": {"full_name": "example/demo"},
    "head_repository": {"full_name": "example/demo"},
}
BRANCH = {"name": "main", "commit": {"sha": COMMIT}}


def test_approval_checks_the_named_run_then_current_main(monkeypatch):
    reads = []

    def fake(command, **kw):
        assert command[:-1] == [
            "gh",
            "api",
            "--hostname",
            "github.com",
            "--method",
            "GET",
        ]
        assert kw["timeout"] == 30 and kw["check"] and kw["capture_output"]
        reads.append(command[-1])
        return subprocess.CompletedProcess(
            command, 0, json.dumps(SUCCESS if len(reads) == 1 else BRANCH).encode()
        )

    monkeypatch.setattr(pages_gate.subprocess, "run", fake)
    assert pages_gate.authorize(PREVIEW) == 2
    assert reads == [
        "repos/example/demo/actions/runs/70",
        "repos/example/demo/branches/main",
    ]


@pytest.mark.parametrize(
    "key,value",
    [
        ("APPROVED_SHA256", ""),
        ("APPROVED_SHA256", "2" * 64),
        ("HTML_SHA256", ""),
        ("APPROVED_COMMIT", ""),
        ("APPROVED_COMMIT", "b" * 40),
        ("GITHUB_SHA", "c" * 40),
        ("GITHUB_REF", "refs/heads/other"),
        ("GITHUB_REPOSITORY", "unexpected/../path"),
        ("EVIDENCE_RUN_ID", "0"),
        ("EVIDENCE_RUN_ID", "70?skip=true"),
    ],
)
def test_preview_is_not_authority_to_publish(key, value):
    with pytest.raises(ValueError):
        pages_gate.authorize(
            {**PREVIEW, key: value}, lambda _: pytest.fail("No request allowed")
        )


@pytest.mark.parametrize(
    "key,value",
    [
        ("event", "workflow_dispatch"),
        ("event", "pull_request"),
        ("head_branch", "feature"),
        ("id", 71),
        ("head_sha", "5" * 40),
        ("conclusion", "failure"),
        ("status", "in_progress"),
        ("repository", None),
        ("head_repository", {"full_name": "another/demo"}),
        ("path", ".github/workflows/pages.yml"),
        ("run_attempt", False),
    ],
)
def test_only_the_successful_reviewed_main_push_can_authorize(key, value):
    with pytest.raises(ValueError, match="successful"):
        pages_gate.authorize(PREVIEW, lambda _: {**SUCCESS, key: value})


def test_main_moving_after_review_requires_another_rehearsal():
    with pytest.raises(ValueError, match="Main has changed"):
        pages_gate.authorize(
            PREVIEW,
            lambda path: (
                SUCCESS if "runs/" in path else {**BRANCH, "commit": {"sha": "7" * 40}}
            ),
        )


def test_pages_requires_read_only_authorization_without_passing_inputs_to_shell():
    doc = workflow("pages")
    dispatch = doc[True]["workflow_dispatch"]["inputs"]
    for field in ("approved_commit", "approved_sha256", "evidence_run_id"):
        assert (
            dispatch[field]["type"] == "string" and dispatch[field]["required"] is False
        )
    jobs = doc["jobs"]
    gate = jobs["authorize"]
    assert gate["needs"] == "build" and gate["if"] == jobs["deploy"]["if"]
    assert gate["permissions"] == {"contents": "read", "actions": "read"}
    assert "authorize" in jobs["deploy"]["needs"]
    assert (
        jobs["build"]["outputs"]["html_sha256"]
        == "${{ steps.verified.outputs.sha256 }}"
    )
    step = gate["steps"][-1]
    assert step["env"] == {
        "GH_TOKEN": "${{ github.token }}",
        "APPROVED_COMMIT": "${{ inputs.approved_commit }}",
        "APPROVED_SHA256": "${{ inputs.approved_sha256 }}",
        "EVIDENCE_RUN_ID": "${{ inputs.evidence_run_id }}",
        "HTML_SHA256": "${{ needs.build.outputs.html_sha256 }}",
    }
    assert step["run"] == "python3 -I -S scripts/pages_gate.py"
    assert not step.get("continue-on-error") and not gate.get("continue-on-error")
