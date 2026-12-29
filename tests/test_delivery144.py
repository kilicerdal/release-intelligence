"""Connect the executive and film claims to the validated receipts."""

import re
from pathlib import Path

import pytest

from scripts import brief144, brief156, kit_review, launch_bundle

SHOW = Path(__file__).resolve().parents[1] / "showcase"


def film():
    return (SHOW / "Release-Intelligence-v14.4.md").read_text()


def test_release_brief_and_walkthrough_share_the_three_methods():
    summary = brief144.facts()
    script = launch_bundle.transcript(film()).decode()
    assert len(re.findall(r"^0[01]:\d\d · ", script, re.MULTILINE)) == 15
    for name in ("qwen", "agreement", "control"):
        row = summary["methods"][name]
        assert str(row["correct"]) + "/120" in script
    assert (
        "Unsafe approvals · " + str(summary["methods"]["qwen"]["falsePass"]) in script
    )
    assert "10,001 purchase amounts" in script
    assert "501 grams" in script
    assert kit_review.references(script, "Transcript.txt", kit_review.FILES) == set()


@pytest.mark.parametrize("value", ["00:00", "00:09", "00:16"])
def test_wrong_timecode_is_rejected(value):
    with pytest.raises(ValueError, match="eight-second"):
        launch_bundle.transcript(film().replace("00:08 ·", value + " ·"))


def test_single_page_brief_is_bundled_and_referenced():
    assert launch_bundle.FILES["Case-study.pdf"] == "showcase/" + brief156.OUT.name
    assert brief156.OUT.stem == kit_review.MEDIA
    assert launch_bundle.FILES["Release-review.pdf"] == kit_review.PUBLICATION
    assert launch_bundle.FILES["Portfolio.pdf"] == kit_review.PORTFOLIO
    assert kit_review.PORTFOLIO == "app/portfolio/Portfolio.pdf"
    assert brief156.OUT.read_bytes() != brief144.OUT.read_bytes()
    before, after = brief156.facts()
    transcript = launch_bundle.transcript(
        (SHOW / (kit_review.MEDIA + ".md")).read_text()
    ).decode()
    for row in (before, after):
        assert row["rows"][-1]["balance"] in transcript
    assert after["settled"] in transcript
    assert (
        kit_review.references(transcript, "Transcript.txt", kit_review.FILES) == set()
    )
    assert {
        "Case-study.pdf",
        "Portfolio.pdf",
        "Release-review.pdf",
    } <= kit_review.references(launch_bundle.START, "START-HERE.txt", kit_review.FILES)
    raw = brief156.OUT.read_bytes()
    assert raw.startswith(b"%PDF-") and raw.rstrip().endswith(b"%%EOF")
    assert len(re.findall(rb"/Type\s*/Page\b", raw)) == 1
    assert b"Erdal Kilic" in raw
    with pytest.raises(ValueError, match="reference"):
        kit_review.references(
            launch_bundle.START.replace("Case-study.pdf", "Brief.pdf"),
            "START-HERE.txt",
            kit_review.FILES,
        )
