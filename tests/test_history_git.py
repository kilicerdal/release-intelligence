"""Check Git boundaries, ambiguous inputs, replay bytes and merge combinations."""

import hashlib
import json
import subprocess
import sys
import zipfile

import pytest

from assurance.history import gitstore, investigation, merge, probe, verify
from assurance.history.__main__ import main

SIMPLE = {"kind": "json", "path": "src/rule.json", "key": "ok", "expected": True}
RUNNER = {"kind": "python", "path": "src/rule.json", "signature": "RULE-10"}
TRUSTED = b"""import json,sys
from pathlib import Path
passed=json.loads(Path(sys.argv[1]).read_bytes())['ok']
print('PASS' if passed else 'RULE-10')
raise SystemExit(0 if passed else 1)
"""


def chain(tmp_path, values):
    records = []
    for i, value in enumerate(values):
        changes = {"seq.txt": str(i).encode()}
        if value is not None:
            data = (
                value
                if isinstance(value, bytes)
                else json.dumps({"ok": value}).encode()
            )
            changes[SIMPLE["path"]] = data
        records.append(("main", i, changes))
    return gitstore.build(tmp_path / "sample repo", records)


def test_full_experiment_reproduces_archive_and_line_intervention():
    result = verify()
    found = result["bisect"]
    assert found["status"] == "FOUND" and found["count"] == 100
    assert found["culpritIndex"] == 73 and found["prefixChecks"] == 71
    assert found["line"] == 3
    assert found["before"] == '"graceCents": 0,'
    assert found["after"] == '"graceCents": 1,'
    assert len(found["steps"]) <= 11
    assert [step["commit"] for step in found["steps"][-2:]] == [
        found["parent"],
        found["firstBad"],
    ]
    assert len(found["causalChanges"]) == 1
    assert "revision" not in found["before"]


@pytest.mark.parametrize(
    ("length", "position"), [(2, 2), (3, 2), (7, 7), (10, 4), (13, 8)]
)
def test_investigation_works_beyond_fixed_demo_and_leaves_git_unchanged(
    tmp_path, length, position
):
    repo = chain(tmp_path, [i < position for i in range(1, length + 1)])
    original = {p: p.read_bytes() for p in repo.rglob("*") if p.is_file()}
    start = f"main~{length - 1}"
    result = investigation.investigate(repo, start, "main", SIMPLE)[0]
    assert result["culpritIndex"] == position
    assert result["firstBad"] == gitstore.resolve(repo, f"main~{length - position}")
    assert {p: p.read_bytes() for p in repo.rglob("*") if p.is_file()} == original


@pytest.mark.parametrize(
    "values",
    [
        [None, True, False],
        [True, b"bad", False],
        [True, b'{"ok":true,"ok":false}', False],
        [True, b"\x00", False],
        [True, b'{"other":false}', False],
        [True, True],
        [False, False],
        [True, False, True, True, True, False],
        [True, b"1" * (gitstore.MAX_FILE + 1), False],
    ],
)
def test_invalid_ranges_or_unbuildable_history_do_not_accuse_any_commit(
    tmp_path, values
):
    repo = chain(tmp_path, values)
    outcome = investigation.investigate(repo, f"main~{len(values) - 1}", "main", SIMPLE)
    result = outcome[0]
    assert result["status"] == "UNRESOLVED"
    assert "firstBad" not in result and "line" not in result
    assert len(result["range"]) == 2
    with pytest.raises(ValueError, match="unconfirmed"):
        investigation.pack(outcome, SIMPLE, tmp_path / "unsafe.zip")


def test_trusted_runner_real_output_and_reexecution_consent(tmp_path):
    repo = chain(tmp_path, [True, False])
    with pytest.raises(ValueError, match="explicit runner"):
        investigation.investigate(repo, "main~1", "main", RUNNER)
    result = investigation.investigate(repo, "main~1", "main", RUNNER, TRUSTED)
    assert result[0]["status"] == "FOUND"
    destination = tmp_path / "record.zip"
    investigation.pack(result, RUNNER, destination, TRUSTED)
    extracted = tmp_path / "extracted"
    with zipfile.ZipFile(destination) as package:
        package.extractall(extracted)
    command = [sys.executable, "-I", "-B", str(extracted / "replay.py")]
    untrusted = subprocess.run(command, capture_output=True, check=False)
    assert untrusted.returncode == 2 and b"--trust-runner" in untrusted.stderr
    trusted = subprocess.run(
        [*command, "--trust-runner"], capture_output=True, check=True
    )
    assert b"PASS" in trusted.stdout and b"BLOCK" in trusted.stdout


def test_invalid_runner_signature_and_crash_are_not_regressions():
    assert (
        probe.assess(RUNNER, b"{}\n", b"print('WRONG'); raise SystemExit(1)")
        == "UNRESOLVED"
    )
    assert (
        probe.assess(RUNNER, b"{}\n", b"raise RuntimeError('build error')")
        == "UNRESOLVED"
    )
    assert (
        probe.assess(RUNNER, b"{}\n", b"print('PASS'); raise SystemExit(1)")
        == "UNRESOLVED"
    )
    assert probe.assess(RUNNER, b"{}\n", b"print('RULE-10')") == "UNRESOLVED"


def test_flaky_runner_cannot_claim_a_commit(tmp_path, monkeypatch):
    repo = chain(tmp_path, [True, False])
    answers = iter(["PASS", "PASS", "BLOCK", "PASS"])
    monkeypatch.setattr(probe, "assess", lambda *_: next(answers))
    result = investigation.investigate(repo, "main~1", "main", SIMPLE)[0]
    assert result["status"] == "UNRESOLVED" and "firstBad" not in result


@pytest.mark.parametrize(
    "bad",
    [
        "../elsewhere",
        "./source",
        "a//b",
        "/absolute",
        "--flag",
        "src/../file",
        "src\nother",
        "a/.git/config",
    ],
)
def test_probe_rejects_unsafe_or_ambiguous_source_names(bad):
    with pytest.raises(ValueError):
        probe.validate({**SIMPLE, "path": bad})


def test_invalid_git_refs_and_inputs_fail_early(tmp_path):
    repo = chain(tmp_path, [True, False])
    for name in ("--bad", "--help", "a\nmain", ":HEAD"):
        with pytest.raises(ValueError, match="revision"):
            gitstore.resolve(repo, name)
    with pytest.raises(ValueError):
        gitstore.history(repo, "main", "main")
    with pytest.raises(ValueError):
        gitstore.history(repo, "main", "main~1")
    with pytest.raises(ValueError):
        probe.validate({**SIMPLE, "unexpected": "field"})
    assert probe.assess(SIMPLE, b'{"ok":1}') == "BLOCK"
    assert probe.assess(SIMPLE, b'{"ok":true}') == "PASS"


def test_cli_exit_three_preserves_uncertainty_without_writing_a_bundle(
    tmp_path, capsys
):
    repo = chain(tmp_path, [True, True])
    path = tmp_path / "probe.json"
    path.write_text(json.dumps(SIMPLE))
    out = tmp_path / "uncertain.zip"
    with pytest.raises(SystemExit) as stop:
        main(
            [
                "investigate",
                "--repo",
                str(repo),
                "--probe",
                str(path),
                "--good",
                "main~1",
                "--bad",
                "main",
                "--out",
                str(out),
            ]
        )
    assert stop.value.code == 3
    assert json.loads(capsys.readouterr().out)["status"] == "UNRESOLVED"
    assert not out.exists()


def test_repeatable_private_bundle_detects_changed_input(tmp_path):
    outcome = investigation.demo(tmp_path / "demo")
    first = tmp_path / "one.zip"
    digest = investigation.pack(outcome, investigation.DEMO, first)
    second = tmp_path / "two.zip"
    assert digest == investigation.pack(outcome, investigation.DEMO, second)
    assert first.read_bytes() == second.read_bytes()
    with pytest.raises(FileExistsError):
        investigation.pack(outcome, investigation.DEMO, first)
    assert hashlib.sha256(first.read_bytes()).hexdigest() == digest
    with zipfile.ZipFile(first) as archive:
        archive.extractall(tmp_path)
    command = [sys.executable, "-I", "-B", str(tmp_path / "replay.py")]
    result = subprocess.run(command, capture_output=True, text=True, check=True)
    assert result.stdout.splitlines() == [
        outcome[0]["parent"] + " PASS",
        outcome[0]["firstBad"] + " BLOCK",
    ]
    (tmp_path / "passing.txt").write_bytes(outcome[2])
    fail = subprocess.run(command, capture_output=True, check=False)
    assert fail.returncode != 0 and b"Changed bundle file" in fail.stderr


def test_two_green_branches_and_a_real_merge_have_different_results(tmp_path):
    repo = tmp_path / "merge"
    data = merge.experiment(repo)
    main_branch, wallet, portal, combined = data["branches"]
    assert [r["status"] for r in data["branches"]] == ["PASS", "PASS", "PASS", "BLOCK"]
    assert [r["actual"] for r in data["branches"]] == [0, 6000, 5000, 11000]
    assert gitstore.resolve(repo, combined["commit"] + "^1") == wallet["commit"]
    assert gitstore.resolve(repo, combined["commit"] + "^2") == portal["commit"]
    assert (
        gitstore.resolve(repo, "wallet^")
        == gitstore.resolve(repo, "portal^")
        == main_branch["commit"]
    )
    assert [row["status"] for row in data["flags"]] == ["PASS", "PASS", "PASS", "BLOCK"]
    assert all(row["guarded"]["status"] == "PASS" for row in data["flags"])
    assert len({plan["order"] for plan in data["deployments"]}) == 6
    for plan in data["deployments"]:
        risky = plan["order"].endswith("guard")
        assert plan["status"] == ("BLOCK" if risky else "PASS")
        assert plan["excessCents"] == (1000 if risky else 0)
        assert plan["states"][-1]["status"] == "PASS"
