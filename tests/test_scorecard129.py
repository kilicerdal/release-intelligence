"""Check the marked README block, host-neutral scorecard and CI publication boundary."""

import json

import pytest

from scripts import ci_evidence, scorecard
from scripts import verification_contract as contract
from tests.verification_samples import store_results


@pytest.fixture
def result(tmp_path):
    folder = tmp_path / "reports"
    folder.mkdir()
    store_results(folder, "ci")
    return contract.public_run(contract.inspect_results(folder, "ci"), "ci")


def test_complete_ci_projects_same_suites_as_local_but_keeps_recovery_separate(
    result, tmp_path
):
    full = tmp_path / "full"
    full.mkdir()
    store_results(full, "full")
    local = contract.public_run(contract.inspect_results(full, "full"), "full")
    assert "recovery" not in result["stages"] and "recovery" in local["stages"]
    assert scorecard.encode(result) == scorecard.encode(local)
    label = scorecard.section(local)
    assert "test executions passed" in label
    scorecard.verify("Heading\n" + label + "\nLinks", scorecard.encode(local), result)


@pytest.mark.parametrize(
    "mutation",
    [
        "missing",
        "repeated",
        "unmarked",
        "stale",
        "extra",
        "reversed",
        "buried",
        "detached",
        "joined",
    ],
)
def test_only_exact_public_section_matches(result, mutation):
    data = scorecard.encode(result)
    label = scorecard.section(result)
    line = scorecard.headline(result)
    wrong = label.replace("**8 ", "**987,654 ")
    cases = {
        "missing": "",
        "repeated": label + "\n" + label,
        "unmarked": line,
        "stale": wrong,
        "extra": label.replace(line, line + "\nDifferent claim"),
        "reversed": scorecard.END + "\n" + line + "\n" + scorecard.START,
        "buried": wrong + "\n" + line,
        "detached": label.replace(line, "") + "\n" + line,
        "joined": "unrelated" + label,
    }
    with pytest.raises(ValueError, match="README"):
        scorecard.verify(cases[mutation], data, result)


@pytest.mark.parametrize("suite", contract.SUITES)
def test_replacing_one_test_at_equal_count_prevents_publication(result, suite):
    body = json.loads(scorecard.encode(result))
    body["full"]["suites"][suite]["inventory_sha256"] = "0" * 64
    with pytest.raises(ValueError, match="fingerprints"):
        scorecard.verify(scorecard.section(result), contract.encoded(body), result)


@pytest.mark.parametrize(
    "bad",
    [
        "readme",
        "digest",
        "missing",
        "symlink",
        "version",
        "stages",
        "additional",
        "case-count",
    ],
)
def test_ci_rejects_claim_drift_before_writing_anything(
    tmp_path, monkeypatch, result, bad
):
    projection = json.loads(scorecard.encode(result))
    readme = tmp_path / "README.md"
    card = tmp_path / scorecard.RELATIVE
    card.parent.mkdir(parents=True)
    readme.write_text(scorecard.section(result))
    local = tmp_path / ".local"
    local.mkdir()
    if bad == "readme":
        readme.write_text("stale headline\n" + scorecard.headline(result))
    if bad == "digest":
        projection["full"]["suites"]["java"]["inventory_sha256"] = "a" * 64
    if bad == "version":
        projection["version"] = "old"
    if bad == "stages":
        projection["full"]["stages"].pop()
    if bad == "additional":
        projection["other"] = True
    if bad == "case-count":
        projection["full"]["passed"] += 1
    card.write_bytes(contract.encoded(projection))
    if bad == "missing":
        card.unlink()
    if bad == "symlink":
        moved = card.rename(tmp_path / "moved")
        card.symlink_to(moved)
    monkeypatch.setattr(
        ci_evidence,
        "verify_run",
        lambda *_: (b"blob", contract.inspect_results(tmp_path / "reports", "ci")),
    )
    with pytest.raises(ci_evidence.EvidenceError):
        ci_evidence.stage(local, {"EVIDENCE_HEAD": "a" * 40})
    assert not list(local.iterdir())
