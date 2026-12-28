"""Recreate all three catalog commits and exercise the unmodified public entry points."""

import json
import sys

import pytest

from scripts import independent14 as catalog


def test_exhibition_catalog_from_raw_pytest_through_git_and_cli(
    tmp_path, monkeypatch, capsys
):
    output = tmp_path / "review"
    monkeypatch.setenv("GIT_DIR", str(tmp_path / "unrelated"))
    monkeypatch.setenv("GIT_INDEX_FILE", str(tmp_path / "unrelated-index"))
    monkeypatch.setenv("PYTEST_ADDOPTS", "--collect-only")
    monkeypatch.setattr(sys, "argv", ["catalog", "--output", str(output)])
    catalog.main()
    assert {p.name for p in tmp_path.iterdir()} == {"review"}
    assert {p.name for p in output.iterdir()} == {
        "project.json",
        "reviews.json",
        "policy.json",
    }
    for name in ("project.json", "reviews.json"):
        assert (output / name).read_bytes() == (catalog.FIXTURES / name).read_bytes()
    assert json.loads((output / "policy.json").read_bytes()) == json.loads(
        (catalog.FIXTURES / "map.json").read_bytes()
    )
    reviews = json.loads(capsys.readouterr().out)
    assert reviews["candidate"]["findings"][0]["tests"] == [catalog.BOUNDARY]
    assert reviews["repair"]["exitCode"] == 3
    assert reviews["repair"]["findings"] == []
    assert all(r["comparison"]["checkedAgainstGit"] for r in reviews.values())


def test_disposable_history_never_uses_an_existing_checkout(tmp_path):
    marker = tmp_path / "unchanged"
    marker.write_text("original")
    with pytest.raises(ValueError, match="empty"):
        catalog._collect(tmp_path)
    assert list(tmp_path.iterdir()) == [marker]
    assert marker.read_text() == "original"
