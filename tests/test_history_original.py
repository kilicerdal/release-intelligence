"""The recorded historical panel counts every input, including ambiguous evidence."""

from copy import deepcopy

import pytest

from assurance.history import historical
from assurance.history.probe import decode


def data():
    return tuple(
        decode((historical.DATA / name).read_bytes())
        for name in ("protocol.json", "observed.json")
    )


def test_archive_has_three_complete_historical_comparisons():
    observed = historical.run()
    assert observed["repo"] == "kilicerdal/eai-engineering"
    assert len(observed["cases"]) == 3
    assert (
        observed["falseApprovals"]
        == observed["falseRejections"]
        == observed["unresolved"]
        == 0
    )
    identities = set()
    for case in observed["cases"]:
        assert [r["role"] for r in case["checks"]] == ["before", "repair", "control"]
        assert [r["status"] for r in case["checks"]] == ["BLOCK", "PASS", "PASS"]
        for row in case["checks"]:
            assert len(row["commit"]) == 40 and row["original"]
            identities.add(row["commit"])
    assert len(identities) == 9


def test_archive_rejects_changed_source_without_executing_browser(
    tmp_path, monkeypatch
):
    fake = tmp_path / "observed.json"
    fake.write_bytes(b"[]")
    monkeypatch.setattr(historical, "PINS", {fake: "0" * 64})
    with pytest.raises(ValueError, match="Changed historical"):
        historical.run(live=True)


def test_omission_substitution_or_reordering_invalidates_evidence():
    spec, observations = data()
    duplicate = deepcopy(observations)
    duplicate[5] = observations[4]
    for wrong in [observations[:-1], observations[::-1], duplicate]:
        with pytest.raises(ValueError):
            historical.score(spec, wrong)


def test_unresolved_and_wrong_decisions_have_separate_denominators():
    spec, rows = data()
    rows[0]["status"] = "PASS"
    rows[1]["status"] = "BLOCK"
    rows[2]["status"] = "BUILD_FAILED"
    result = historical.score(spec, rows)
    assert (
        result["falseApprovals"]
        == result["falseRejections"]
        == result["unresolved"]
        == 1
    )
    assert sum(len(c["checks"]) for c in result["cases"]) == 9
