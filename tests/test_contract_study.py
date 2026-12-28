"""Exercise the chronology, business labels and exact scoring of Dispatch."""

import json
import shutil
from collections import Counter

import pytest

from assurance.contract_study import __main__ as cli
from assurance.contract_study import fixtures, study
from assurance.signals import contracts


def test_replay_holds_back_labels_until_all_verdicts_are_checked(monkeypatch):
    events = []

    def observe_read(path, expected):
        events.append(path.name)
        return study.read(path, expected)

    def observe_predictions(packet, compare):
        assert len(packet) == 56
        for item in packet.values():
            assert set(item) == {"route", "direction", "before", "after"}
        output = study.predict(packet, compare)
        events.append("compared")
        return output

    monkeypatch.setattr(cli, "read", observe_read)
    monkeypatch.setattr(cli, "predict", observe_predictions)
    cases, key, output, report = cli.verify()
    assert events[-4:] == [
        "compared",
        "predictions.json",
        "answers.json",
        "report.json",
    ]
    assert report["errors"] == 0
    assert report["mismatches"] == {}
    assert report["policy_controls"] == {"total": 8, "exact_reviews": 8}
    for row in report["comparisons"].values():
        assert row["breaks"] == row["direct_breaks"] == 12
        assert row["compatible"] == row["direct_clears"] == 12
        assert (
            row["review_flags"]
            == row["strict_misses"]
            == row["strict_false_alarms"]
            == 0
        )
    assert cases.keys() == key.keys() == output.keys()


def test_source_fingerprints_match_the_frozen_rc2_checker():
    archived = json.loads(
        (study.ROOT / "evaluation/independent/current/manifest.json").read_bytes()
    )
    current = study.source_identity()
    assert archived["comparator_sha256"] == {
        f: current["sha256"][f] for f in study.CHECKER
    }
    assert archived["jsonschema"] == current["jsonschema"]


def test_every_family_challenges_both_directions_and_both_verdicts():
    cases, key = fixtures.records()
    groups = Counter()
    for code, item in cases.items():
        answer = key[code]
        if answer["expected"] == "Review":
            continue
        groups[item["route"], item["direction"], answer["expected"]] += 1
        assert not set(answer["excluded"]).intersection(answer["rejected"])
        assert bool(answer["rejected"]) == (answer["expected"] == "Breaking")
    assert len({row[0] for row in groups}) == 12
    assert len(groups) == 48 and set(groups.values()) == {1}


def test_direct_match_requires_one_finding_even_when_strict_mode_flags_a_break():
    cases, key = fixtures.records()
    predictions = {code: [answer["expected"]] for code, answer in key.items()}
    predictions["1465069a047d"] = ["Breaking", "Review"]
    predictions["17fe01aa7d64"] = ["Review"]
    predictions["6298937669df"] = []
    results = study.score(cases, predictions, key)
    assert not results["passed"]
    assert len(results["mismatches"]) == 3
    response = results["comparisons"]["response"]
    assert response["strict_misses"] == 0 and response["direct_breaks"] == 11
    request = results["comparisons"]["request"]
    assert request["strict_false_alarms"] == request["strict_misses"] == 1
    assert request["direct_clears"] == request["direct_breaks"] == 11


def test_policy_controls_are_separate_and_required():
    cases, key = fixtures.records()
    predictions = {code: [answer["expected"]] for code, answer in key.items()}
    control = next(k for k in key if key[k]["expected"] == "Review")
    predictions[control] = ["Compatible"]
    report = study.score(cases, predictions, key)
    assert not report["passed"]
    assert report["policy_controls"]["exact_reviews"] == 7
    assert all(row["direct_clears"] == 12 for row in report["comparisons"].values())
    predictions.pop(control)
    with pytest.raises(ValueError, match="Mismatched"):
        study.score(cases, predictions, key)


def test_comparison_errors_and_unknown_verdicts_cannot_earn_credit():
    cases, key = fixtures.records()

    def broken(before, after):
        if "requestBody" in next(iter(before["paths"].values()))["post"]:
            raise ValueError("Malformed input")
        return [{"kind": "Unknown"}]

    report = study.score(cases, study.predict(cases, broken), key)
    assert not report["passed"]
    assert report["errors"] == len(report["mismatches"]) == 56
    assert report["policy_controls"]["exact_reviews"] == 0


@pytest.mark.parametrize(
    "file",
    [
        "seal",
        "protocol",
        "cases",
        "answers",
        "predicted",
        "predictions",
        "scored",
        "report",
    ],
)
def test_reject_any_edited_study_record(tmp_path, file):
    copied = shutil.copytree(study.ARCHIVE, tmp_path / "edited")
    (copied / f"{file}.json").write_bytes(b"{}")
    with pytest.raises(ValueError, match=file):
        cli.verify(copied)


def test_reject_validator_drift_before_comparing(monkeypatch):
    monkeypatch.setattr(study, "version", lambda _: "unregistered")
    monkeypatch.setattr(cli, "predict", lambda *args: pytest.fail("Should not compare"))
    with pytest.raises(ValueError, match="frozen checker"):
        cli.verify()


def test_disagreement_stops_replay_before_regenerating_the_key(monkeypatch):
    monkeypatch.setattr(
        contracts, "compare", lambda before, after: [{"kind": "Compatible"}]
    )
    monkeypatch.setattr(
        fixtures, "records", lambda: pytest.fail("Should not regenerate")
    )
    with pytest.raises(ValueError, match="Replay verdicts differ"):
        cli.verify()


def test_export_actual_response_contracts_and_refuse_overwrite(tmp_path, capsys):
    target = tmp_path / "specs"
    args = ["show", "1465069a047d", "--out", str(target)]
    cli.main(args)
    detail = json.loads(capsys.readouterr().out)
    assert detail["answer"]["excluded"] == [0]
    assert detail["answer"]["rejected"] == [1]
    before, after = [
        json.loads((target / f"{rev}.json").read_bytes()) for rev in ("before", "after")
    ]
    post = after["paths"]["/dispatch/temperature"]["post"]
    assert "requestBody" not in post
    assert post["responses"]["200"]["content"]["application/json"]["schema"][
        "enum"
    ] == [-8, 4, -4]
    assert [r["kind"] for r in contracts.compare(before, after)] == ["Breaking"]
    (target / "before.json").write_bytes(b"preserve")
    with pytest.raises(SystemExit) as error:
        cli.main(args)
    assert (
        error.value.code == 1 and (target / "before.json").read_bytes() == b"preserve"
    )
