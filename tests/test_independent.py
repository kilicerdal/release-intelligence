"""Check the externally labelled study separately from its comparator."""

import json
import shutil
from collections import Counter

import pytest

from assurance import independent as study
from scripts import independent as cli


def test_offline_replay_and_answer_key_join(monkeypatch):
    read = study.read_locked
    events = []

    def record_read(path, lock):
        events.append(path.name)
        return read(path, lock)

    def record_predictions(inputs, *, baseline=None):
        assert all(set(g) == {"schema", "values"} for gs in inputs.values() for g in gs)
        result = study.predict(inputs, baseline=baseline)
        events.append("original" if baseline else "current")
        return result

    monkeypatch.setattr(cli, "predict", record_predictions)
    monkeypatch.setattr(cli, "read_locked", record_read)
    report = cli.verify()
    assert events.index("original") < events.index("labels.json")
    assert events.index("current") < events.index("labels.json")
    assert events.count("labels.json") == 1
    assert report["cases"] == 186
    assert report["defects"] == 102
    assert report["paired_disagreements"] == 0
    for mode in study.MODES:
        assert report[mode] == {
            "tp": 102,
            "tn": 84,
            "fp": 0,
            "fn": 0,
            "errors": 0,
            "review_only": 0,
        }
        totals = Counter()
        for row in report["families"].values():
            totals.update(row[mode])
        assert totals == report[mode]


def test_every_corrected_verdict_matches_the_original_answer_key():
    predictions = json.loads((study.DATA / "current/predictions.json").read_bytes())
    labels = json.loads((study.DATA / "labels.json").read_bytes())
    assert predictions.keys() == labels.keys()
    for case, valid in labels.items():
        expected = "clear" if valid else "breaking"
        assert predictions[case] == {"primary": expected, "paired": expected}, case


def test_strict_policy_does_not_hide_severity():
    predictions = json.loads((study.DATA / "predictions.json").read_bytes())
    labels = json.loads((study.DATA / "labels.json").read_bytes())
    assert sum(r["primary"] != r["paired"] for r in predictions.values()) == 44
    for mode, expected in (("primary", (91, 58)), ("paired", (89, 16))):
        breaking = Counter(
            labels[k] for k, v in predictions.items() if v[mode] == "breaking"
        )
        assert (breaking[False], breaking[True]) == expected


@pytest.mark.parametrize(
    "file",
    [
        "inputs",
        "labels",
        "predictions",
        "report",
        "blobs",
        "protocol",
        "current/manifest",
        "current/predictions",
        "current/report",
    ],
)
def test_drift_rejected(file, tmp_path, monkeypatch):
    shutil.copytree(study.DATA, tmp_path, dirs_exist_ok=True)
    monkeypatch.setattr(cli, "DATA", tmp_path)
    (tmp_path / f"{file}.json").write_text("{}")
    with pytest.raises(ValueError, match=file):
        cli.verify()


def test_changed_comparator_or_upstream_file_invalidates_replay(tmp_path, monkeypatch):
    with pytest.raises(ValueError, match="Upstream file differs"):
        study.project(lambda name: b"[]")
    source = tmp_path / "contracts.py"
    source.write_text("# Different rule")
    monkeypatch.setattr(study.contracts, "__file__", str(source))
    with pytest.raises(ValueError, match="comparator"):
        cli.verify()


def test_baseline_is_authenticated_before_import(tmp_path, monkeypatch):
    shutil.copytree(study.DATA, tmp_path, dirs_exist_ok=True)
    monkeypatch.setattr(cli, "DATA", tmp_path)
    (tmp_path / "baseline.py").write_text("raise AssertionError('invalid source')\n")
    with pytest.raises(ValueError, match="Archived comparator"):
        cli.verify()


def test_current_validator_version_is_checked(monkeypatch):
    monkeypatch.setattr(cli, "version", lambda _: "unexpected")
    with pytest.raises(ValueError, match="validator"):
        cli.verify()


def test_regenerate_produces_identical_reports_and_refuses_overwrite(tmp_path):
    dest = tmp_path / "replay"
    assert cli.main(["regenerate", "--out", str(dest)]) == 0
    for name in ("manifest.json", "predictions.json", "report.json"):
        assert (dest / name).read_bytes() == (
            study.DATA / "current" / name
        ).read_bytes()
    (dest / "report.json").write_text("keep")
    with pytest.raises(FileExistsError):
        cli.verify(out=dest)
    assert (dest / "report.json").read_text() == "keep"


@pytest.mark.parametrize("mode", study.MODES)
@pytest.mark.parametrize("replacement", ["review", "clear", "error"])
def test_regeneration_rejects_a_single_downgraded_break(
    mode, replacement, monkeypatch, tmp_path
):
    def change_prediction(inputs, *, baseline=None):
        predictions = study.predict(inputs, baseline=baseline)
        if baseline is None:
            assert predictions["maxLength/1/3"][mode] == "breaking"
            predictions["maxLength/1/3"][mode] = replacement
        return predictions

    monkeypatch.setattr(cli, "predict", change_prediction)
    dest = tmp_path / "replay"
    with pytest.raises(ValueError, match=f"regression outcome for {mode}"):
        cli.verify(out=dest)
    assert not dest.exists()


def test_a_break_cannot_mask_a_review_in_the_current_run(monkeypatch):
    def mixed(old, new):
        return [{"kind": "Review"}, {"kind": "Breaking"}]

    assert study.screen({}, {}, baseline=mixed) == "breaking"
    monkeypatch.setattr(study.contracts, "compare", mixed)
    with pytest.raises(ValueError, match="review alongside"):
        study.screen({}, {})


def test_scoring_clears_errors_and_missing_labels():
    predictions = {
        "test/1/1": {"primary": "clear", "paired": "breaking"},
        "test/1/2": {"primary": "clear", "paired": "review"},
        "test/1/3": {"primary": "error", "paired": "error"},
    }
    with pytest.raises(ValueError, match="label set"):
        study.score(predictions, {})
    with pytest.raises(ValueError, match="boolean"):
        study.score(predictions, dict.fromkeys(predictions, 1))
    result = study.score(predictions, dict(zip(predictions, (True, False, False))))
    assert result["primary"] == {
        "tp": 0,
        "tn": 1,
        "fp": 0,
        "fn": 1,
        "errors": 1,
        "review_only": 0,
    }
    assert result["paired"] == {
        "tp": 1,
        "tn": 0,
        "fp": 1,
        "fn": 0,
        "errors": 1,
        "review_only": 1,
    }
    assert result["paired_disagreements"] == 2


def test_singleton_keeps_real_value_and_separates_booleans_from_numbers():
    for value, kind in (
        (True, "boolean"),
        (1.0, "integer"),
        (1.25, "number"),
        (None, "null"),
    ):
        schema = study.singleton(value)
        assert schema["enum"][0] is value
        assert schema["type"] == kind
    assert study.singleton("😀")["maxLength"] == 1
    assert study.singleton({"field": 0})["required"] == ["field"]
