"""Rehearse the candidate's real Git attributes and packaged references."""

from pathlib import Path

import pytest

from scripts import clean_install, clone_review, kit_review, launch_bundle, scorecard
from scripts.package_release import RELEASE

ROOT = Path(__file__).resolve().parents[1]


def test_local_clone_keeps_byte_sensitive_files_with_autocrlf(tmp_path):
    env = clean_install.clean_env(tmp_path)
    env.update(
        GIT_CONFIG_NOSYSTEM="1", GIT_ALLOW_PROTOCOL="file", GIT_ATTR_NOSYSTEM="1"
    )
    names = [
        ".gitattributes",
        "ri",
        "verify.sh",
        str(scorecard.RELATIVE),
        str(scorecard.CASES),
        "demo/interactive/index.html",
    ]
    files = {n: (ROOT / n).read_bytes() for n in names}
    files["sample.png"] = b"image\\r\\n\\x00binary\\r\\n".decode(
        "unicode_escape"
    ).encode()
    modes = {n: 0o100644 for n in files}
    modes["ri"] = 0o100755
    clone = clone_review.clone(tmp_path, env, files, modes)
    assert (clone / "ri").stat().st_mode & 0o100
    (clone / "ri").chmod(0o644)
    with pytest.raises(ValueError, match="mode differs"):
        clone_review.check_tree(clone, env, files, modes)
    (clone / "ri").chmod(0o755)
    (clone / scorecard.RELATIVE).write_bytes(b"other")
    with pytest.raises(ValueError, match="bytes differ"):
        clone_review.check_tree(clone, env, files, modes)


def test_actual_start_instructions_reference_packaged_files():
    found = kit_review.references(
        launch_bundle.START, "START-HERE.txt", kit_review.FILES
    )
    assert {
        RELEASE + ".zip",
        "Start.html",
        "Introduction.mp4",
        "Release-review.pdf",
        "Portfolio.pdf",
        "Performance.json",
        "Coverage.json",
        "Release-comparison.md",
        "check_executions.py",
        "Archive-results.json",
    } <= found


def test_kit_converts_source_markdown_to_self_contained_transcript():
    s = kit_review.introduction((ROOT / kit_review.INTRO).read_text()).decode()
    assert "](" not in s and s.count("00:") == 7
    assert kit_review.references(s, "Introduction.txt", kit_review.FILES) == {
        "Introduction.mp4",
        kit_review.INVESTIGATION,
    }


@pytest.mark.parametrize(
    "old,new", [("00:20", "00:10"), ("00:20", "00:21"), ("## 00:15", "### 00:15")]
)
def test_incomplete_or_reordered_scenes_fail(old, new):
    with pytest.raises(ValueError, match="six complete"):
        kit_review.introduction((ROOT / kit_review.INTRO).read_text().replace(old, new))


@pytest.mark.parametrize(
    "bad",
    [
        "Release-Intelligence-v13-intro.mp4",
        "../docs/REGRESSION129.md",
        "[watch](Introduction.mp4)",
        "case/Start.html",
        "START.html",
        "Other.zip",
        "https://example.invalid/file",
    ],
)
def test_kit_fails_unresolvable_reference(bad):
    with pytest.raises(ValueError, match="reference"):
        kit_review.references(
            launch_bundle.START.replace("Start.html", bad),
            "START-HERE.txt",
            kit_review.FILES,
        )


def test_review_instructions_match_the_active_scorecard():
    text = (ROOT / "docs/VERIFY.md").read_text()
    assert "(V160.md#rebuild-the-candidate)" in text
    assert RELEASE + ".zip" in text
    assert str(scorecard.RELATIVE) in (ROOT / "README.md").read_text()
    guide = (ROOT / "docs/V160.md").read_text()
    assert "Select all 18 files" in guide
    assert "24 files" in guide


def test_unrecognized_binary_prevents_publication(tmp_path):
    from scripts.package_release import write_package

    with pytest.raises(ValueError, match="binary"):
        write_package({"unrecognized": b"\x00\n\xff"}, tmp_path)
    assert not list(tmp_path.glob("*.zip"))
