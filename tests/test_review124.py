"""The CLI verifies stored payments without the dashboard, network or database."""

import json
from hashlib import sha256
from pathlib import Path

import pytest

from scripts import check_review as check

SAMPLE = Path(__file__).resolve().parents[1] / "evaluation/v12.4/review.json"


def raw(doc):
    return json.dumps(doc).encode()


@pytest.mark.parametrize("percent", [1, 5, 10, 25, 50, 100])
@pytest.mark.parametrize("comparison", ["SAME_ORDER", "SEPARATE_ORDERS"])
@pytest.mark.parametrize("added", [True, False])
def test_all_guided_states_are_verifiable(percent, comparison, added):
    receipt = check.reconstruct(percent, comparison, added)
    result = check.verify(raw(receipt))
    assert result["verification"] == "VERIFIED"
    assert result["totalCredits"] == ("FAIL" if added else "OMITTED")
    assert result["exposurePercent"] == percent and result["comparison"] == comparison
    assert result["candidateDecision"] == "BLOCK"
    assert (
        result["checksum"]
        != check.reconstruct(percent, comparison, not added)["checksum"]
    )


def test_sample_and_earlier_receipts(tmp_path, capsys):
    assert check.main([str(SAMPLE), "--json"]) == 0
    result = json.loads(capsys.readouterr().out)
    assert result["exposurePercent"] == 5 and result["totalCredits"] == "FAIL"
    old = tmp_path / "old.json"
    old.write_bytes(raw(check.reconstruct(100, None, None)))
    assert check.main([str(old), "--json"]) == 2
    limited = json.loads(capsys.readouterr().out)
    assert limited["verification"] == "LIMITED" and limited["totalCredits"] == "UNKNOWN"
    assert limited["checksum"] is None and limited["comparison"] is None
    assert check.main([str(tmp_path)]) == 1
    assert check.main([str(tmp_path / "missing")]) == 1


@pytest.mark.parametrize(
    "alter",
    [
        lambda d: d.update(candidateDecision="READY"),
        lambda d: d.update(format="ri-guided-review-3"),
        lambda d: d.update(extra=True),
        lambda d: d["git"]["branches"].reverse(),
        lambda d: d["git"]["branches"][1].update(status="BLOCK"),
        lambda d: d["assertion"]["trace"].update(original=11000),
        lambda d: d["live"]["cases"].reverse(),
        lambda d: d["live"]["cases"][0].update(case=False),
        lambda d: d["live"]["cases"][2].update(fingerprint="a" * 64),
        lambda d: d["live"]["cases"][1]["repair"].reverse(),
        lambda d: d["exposure"]["checkpoint"].update(differences=0),
        lambda d: d["review"]["checks"][1].update(outcome="FAIL"),
        lambda d: d["review"]["checks"][3].update(selected=False),
        lambda d: d["review"].update(outcome="PASS"),
        lambda d: d["review"].update(comparison="FRESH"),
        lambda d: d["review"].update(exposurePercent=100),
        lambda d: d["review"].update(replayEngine="POSTGRES"),
        lambda d: d["review"]["checks"].pop(),
    ],
)
def test_resealed_inconsistencies_are_rejected(alter):
    doc = json.loads(SAMPLE.read_bytes())
    alter(doc)
    del doc["checksum"]
    doc["checksum"] = sha256(check.canonical(doc)).hexdigest()
    with pytest.raises(ValueError):
        check.verify(raw(doc))


def test_rejects_changed_choices_even_when_evidence_is_valid():
    doc = json.loads(SAMPLE.read_bytes())
    doc["review"]["comparison"] = "SEPARATE_ORDERS"
    with pytest.raises(ValueError):
        check.verify(raw(doc))


@pytest.mark.parametrize(
    "invalid",
    [
        b"",
        b"{",
        b"[]",
        b"null",
        b"true",
        b"\xff",
        b"[]" * 19000,
        b"[" * 4096 + b"]" * 4096,
        b'{"x":NaN}',
    ],
)
def test_size_and_format_limits(invalid):
    with pytest.raises(ValueError):
        check.verify(invalid)


def test_duplicate_and_non_integer_substitutions():
    data = SAMPLE.read_bytes()
    for old, new in [
        (b'"format":', b'"for\\u006dat":"ignore","format":'),
        (b"10000", b"1e4"),
        (b"10000", b"10000.0"),
    ]:
        assert old in data
        with pytest.raises(ValueError):
            check.verify(data.replace(old, new, 1))
