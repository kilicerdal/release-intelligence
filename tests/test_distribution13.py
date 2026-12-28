"""Exercise the exact native setup contract, including an archive with lost modes."""

import stat
import subprocess
from pathlib import Path

import pytest

from scripts import clean_install, doctor, documentation, package_release

ROOT = Path(__file__).resolve().parents[1]


def test_setup_commands_match_the_files_in_the_checkout():
    inputs = {name: (ROOT / name).read_bytes() for name in documentation.INPUTS}
    documentation.setup((ROOT / "README.md").read_text(), inputs)
    for name in ("ri", "scripts/start.sh", "scripts/docker-demo.sh"):
        subprocess.run(["sh", "-n", name], cwd=ROOT, check=True, timeout=10)


@pytest.mark.parametrize(
    "change", ["duplicate", "missing", "python", "extra", "script", "command"]
)
def test_bad_setup_fails_before_any_installation(change):
    text = (ROOT / "README.md").read_text()
    files = {name: (ROOT / name).read_bytes() for name in documentation.INPUTS}
    if change == "duplicate":
        text += "\n### Native setup\n"
    elif change == "missing":
        del files["scripts/docker-demo.sh"]
    elif change == "script":
        text = text.replace("sh scripts/start.sh --seed", "sh scripts/old.sh")
    elif change == "command":
        text = text.replace("npm ci\n", "npm ci && echo unexpected\n")
    elif change == "python":
        text = text.replace("python3.13 -m venv", "python3.8 -m venv")
    else:
        text = text.replace("./ri doctor\n", "./ri doctor\nnpm install\n")
    with pytest.raises(ValueError, match="setup|Setup"):
        documentation.setup(text, files)


def test_sections_in_this_document_and_others():
    entries = {
        "README.md": b"## Welcome!\n[Jump](#welcome) [Test](docs/Details.md#try-it-1)\n",
        "docs/Details.md": (
            b"## Try `it`\n## Try it\n[Link](../README.md#wel%63ome)\n"
            b'## API &amp; SDK\n[Anchor](#api--sdk)\n<a id="stable"></a>\n[Named](#stable)\n'
            b"~~~text\n[example](unknown.md)\n~~~\n"
        ),
    }
    assert documentation.validate_links(entries) == (5, 5)


@pytest.mark.parametrize(
    "target",
    ["#old", "docs/case.md#renamed", "docs/case.md#sample", "docs/case.md#here-1"],
)
def test_missing_sections_and_fake_headings_are_rejected(target):
    entries = {
        "README.md": f"[Link]({target})".encode(),
        "docs/case.md": b"## Here\n```py\n# sample\n```\n",
    }
    with pytest.raises(ValueError, match="section"):
        package_release.check_links(entries)


@pytest.mark.parametrize("use_zip", [True, False])
def test_restore_only_launcher_execution(tmp_path, monkeypatch, use_zip):
    files = {
        name: (ROOT / name).read_bytes()
        for name in ("ri", "package.json", "scripts/start.sh")
    }
    source, _ = package_release.write_package(files, tmp_path, {"ri": 0o100755})
    work = tmp_path / "Review copy"
    clean_install.extract_without_modes(work, files, source if use_zip else None)
    monkeypatch.setattr(doctor, "ROOT", work)
    monkeypatch.setattr(doctor, "probe", lambda *args: "")

    def status():
        return next(
            r
            for r in doctor.inspect(isolated=True)["checks"]
            if r["name"] == "CLI launcher"
        )

    assert not status()["ok"] and documentation.NATIVE[0] in status()["next"]
    assert stat.S_IMODE((work / "ri").stat().st_mode) == 0o644
    clean_install.restore_launcher(work)
    assert status()["ok"]
    for path, body in files.items():
        assert (work / path).read_bytes() == body
        assert stat.S_IMODE((work / path).stat().st_mode) == (
            0o744 if path == "ri" else 0o644
        )


def test_refuse_to_fix_a_symlink(tmp_path):
    other = tmp_path / "other"
    other.write_bytes(b"")
    other.chmod(0o644)
    (tmp_path / "ri").symlink_to(other)
    with pytest.raises(ValueError, match="regular launcher"):
        clean_install.restore_launcher(tmp_path)
    assert stat.S_IMODE(other.stat().st_mode) == 0o644


def test_mismatched_archive_contents_never_run(tmp_path):
    source, _ = package_release.write_package({"ri": b"different"}, tmp_path)
    with pytest.raises(ValueError, match="Unexpected archive bytes"):
        clean_install.extract_without_modes(
            tmp_path / "scratch", {"ri": b"expected"}, source
        )
