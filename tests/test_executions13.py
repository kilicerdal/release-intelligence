"""Recount public executions from just the exported files in an isolated interpreter."""

import json
import subprocess
import sys
from hashlib import sha256
from pathlib import Path

import pytest

from scripts import check_executions as standalone
from scripts import scorecard
from scripts import verification_contract as contract
from tests.verification_samples import store_results


def sample(folder, mode):
    local = mode == "archive"
    modes = ("full", "quick") if local else (mode,)
    folders, runs = {}, {}
    for part in modes:
        path = folder / part
        path.mkdir()
        store_results(path, part)
        folders[part] = path
        runs[part] = contract.inspect_results(path, part)
    if mode == "full":
        out = scorecard.encode(contract.public_run(runs["full"], "full"))
    else:
        source = sha256(b"sample").hexdigest() if local else "4" * 40
        identity = {} if local else {"run_id": "70", "attempt": "2"}
        out = contract.public_documents(source, runs, **identity)[".json"]
    return contract.execution_document(folders, out), out


def invoke(folder, cases, report, *args):
    checker = folder / "check_executions.py"
    checker.write_bytes(Path(standalone.__file__).read_bytes())
    (folder / "cases.json").write_bytes(cases)
    (folder / "totals.json").write_bytes(report)
    return subprocess.run(
        [sys.executable, "-I", "-S", checker.name, "cases.json", "totals.json", *args],
        check=False,
        timeout=8,
        cwd=folder,
        capture_output=True,
        text=True,
    )


@pytest.mark.parametrize("mode", ["full", "archive", "ci"])
def test_isolated_recount_no_project_or_installed_packages(tmp_path, mode):
    cases, report = sample(tmp_path, mode)
    assert cases == contract.execution_document(
        {name: tmp_path / name for name in json.loads(cases)["runs"]}, report
    )
    for label in (
        b"private",
        b"site.spec",
        b"contracts.spec",
        b"boundary",
        b"hostname",
        b"TEST-",
        b"LegacyReceipt",
        b"time=",
    ):
        assert label not in cases
    dest = tmp_path / "fresh"
    dest.mkdir()
    flags = []
    if mode == "archive":
        (dest / "source.zip").write_bytes(b"sample")
        flags = ["--archive", "source.zip"]
    if mode == "ci":
        flags = ["--commit", "4" * 40]
    result = invoke(dest, cases, report, "--json", *flags)
    assert result.returncode == 0 and not result.stderr
    counts = json.loads(result.stdout)
    assert set(counts) == ({"full", "quick"} if mode == "archive" else {mode})
    primary = counts["ci" if mode == "ci" else "full"]
    assert primary["passed"] == 8
    assert primary["projects"] == {"api": 1, "chromium": 1, "firefox": 1, "webkit": 1}
    assert primary["suites"]["pytest"]["passed"] == 1
    assert primary["suites"]["java"]["passed"] == 3
    assert primary["suites"]["playwright"]["passed"] == 4
    if mode == "archive":
        assert counts["quick"]["passed"] == 1
        (dest / "source.zip").write_bytes(b"other")
        assert invoke(dest, cases, report, *flags).returncode == 1
    if mode == "ci":
        assert invoke(dest, cases, report, "--commit", "1" * 40).returncode == 1


@pytest.fixture()
def archive(tmp_path):
    cases, report = sample(tmp_path, "archive")
    return json.loads(cases), report


def substitute(rows):
    identity, outcome = rows.popitem()
    rows[("0" if identity[0] != "0" else "1") + identity[1:]] = outcome


@pytest.mark.parametrize("suite", contract.SUITES)
@pytest.mark.parametrize(
    "edit", ["removed", "replaced", "failed", "skipped", "error", "wrong-id", "untyped"]
)
def test_each_suite_rejects_dropped_or_substituted_execution(archive, suite, edit):
    cases, report = archive
    entries = cases["runs"]["full"][suite]
    if suite == "playwright":
        entries = entries["api"]
    if edit == "removed":
        entries.popitem()
    elif edit == "replaced":
        substitute(entries)
    elif edit == "wrong-id":
        entries["private_assertion_name"] = entries.popitem()[1]
    else:
        entries[next(iter(entries))] = True if edit == "untyped" else edit
    with pytest.raises(standalone.Mismatch):
        standalone.verify(contract.encoded(cases), report)


@pytest.mark.parametrize(
    "issue",
    [
        "counts",
        "boolean",
        "extra",
        "quick",
        "missing",
        "mixed",
        "substitute",
        "matrix",
        "total",
    ],
)
def test_even_relinked_summaries_cannot_hide_disagreement(archive, issue):
    cases, raw = archive
    report = json.loads(raw)
    browser = cases["runs"]["full"]["playwright"]
    full = report["runs"]["full"]
    if issue == "counts":
        full["suites"]["pytest"]["passed"] += 1
    if issue == "boolean":
        full["projects"]["api"] = True
    if issue == "total":
        full["passed"] += 1
    if issue == "extra":
        cases["runs"]["full"]["log"] = "private log"
    if issue == "missing":
        del cases["runs"]["quick"]
        del report["runs"]["quick"]
    if issue == "matrix":
        full["projects"]["webkit"] = 2
    if issue in {"mixed", "substitute"}:
        if issue == "mixed":
            browser["api"] = browser["chromium"]
        else:
            substitute(browser["firefox"])
        full["suites"]["playwright"]["inventory_sha256"] = contract.fingerprint(browser)
    if issue == "quick":
        rows = cases["runs"]["quick"]["pytest"]
        substitute(rows)
        report["runs"]["quick"]["suites"]["pytest"]["inventory_sha256"] = (
            contract.fingerprint(rows)
        )
    report = contract.encoded(report)
    cases["summary_sha256"] = sha256(report).hexdigest()
    with pytest.raises(standalone.Mismatch):
        standalone.verify(contract.encoded(cases), report)


def test_ambiguous_or_stale_files_do_not_echo_input_on_failure(tmp_path, archive):
    cases, report = archive
    original = contract.encoded(cases)
    token = next(iter(cases["runs"]["full"]["pytest"]))
    entry = f'"{token}": "passed"'.encode()
    repeated = original.replace(entry, entry + b", " + entry, 1)
    with pytest.raises(standalone.Mismatch, match="Duplicate"):
        standalone.verify(repeated, report)
    with pytest.raises(standalone.Mismatch, match="different summary"):
        standalone.verify(original, report + b"\n")
    failed = invoke(tmp_path, b'{"private_input":', report)
    assert failed.returncode == 1 and not failed.stdout
    assert "INVALID" in failed.stderr
    assert "private_input" not in failed.stderr and "Traceback" not in failed.stderr


def test_recount_rejects_symlinks_and_oversized_inputs(tmp_path, archive):
    cases, report = archive
    source = tmp_path / "source.zip"
    source.write_bytes(b"sample")
    (tmp_path / "alias.zip").symlink_to(source)
    assert (
        invoke(
            tmp_path, contract.encoded(cases), report, "--archive", "alias.zip"
        ).returncode
        == 1
    )
    with pytest.raises(standalone.Mismatch, match="length"):
        standalone.parse(b"x" * (standalone.LIMIT + 1))


def test_text_recount_and_boundaries(capsys, tmp_path, archive):
    cases, report = archive
    raw, summary = tmp_path / "cases", tmp_path / "report"
    raw.write_bytes(contract.encoded(cases))
    summary.write_bytes(report)
    assert standalone.main([str(raw), str(summary)]) == 0
    out, err = capsys.readouterr()
    assert not err and "full · 8 executions" in out and "quick · 1 execution ·" in out
    assert "overlap" in out and "No proof of authorship" in out


def test_non_browser_hostnames_are_private_and_do_not_change_identity(tmp_path):
    cases, report = sample(tmp_path, "full")
    path = tmp_path / "full/pytest.xml"
    path.write_text(
        path.read_text().replace(
            'name="pytest"', 'name="pytest" hostname="private-host"'
        )
    )
    assert contract.execution_document({"full": path.parent}, report) == cases
    with pytest.raises(ValueError, match="project"):
        contract.case_inventory(
            "playwright", {("private-host", "s", "c", "t"): "passed"}
        )
