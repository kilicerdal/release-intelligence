"""Publication rules cover sensitive filenames even if someone stages one explicitly."""

import os
import zipfile

import pytest

from scripts import package_release as release
from scripts.package_release import RELEASE, check_links, validate, write_package


@pytest.mark.parametrize(
    "name",
    [
        ".env.test",
        "nested/client.key",
        "demo/ops.pem",
        "cache/.local/demo",
        "next-env.d.ts",
        "../out",
        "example/target/report.xml",
        "SHA256SUMS",
    ],
)
def test_private_inputs(name):
    with pytest.raises(ValueError):
        validate(name, b"harmless placeholder")


def test_check_links_and_content():
    validate("guide.md", b"public instructions")
    with pytest.raises(ValueError):
        validate("guide.md", b"-----BEGIN " + b"PRIVATE KEY-----")
    with pytest.raises(ValueError):
        check_links({"README.md": b"[Guide](docs/missing.md)"})


def test_repeatable_package(tmp_path):
    tree = {"readme.md": b"one", "demo.sh": b"two"}
    path, original = write_package(tree, tmp_path)
    assert write_package(tree, tmp_path)[1] == original
    with zipfile.ZipFile(path) as archive:
        assert archive.read(RELEASE + "/readme.md") == tree["readme.md"]
        assert len(archive.read(RELEASE + "/SHA256SUMS").splitlines()) == 2
    with zipfile.ZipFile(path, "a") as archive:
        archive.comment = b"unexpected archive metadata"
    with pytest.raises(ValueError, match="Archive checksum differs"):
        release.verify_package(tree, {}, path)


@pytest.fixture
def repo(tmp_path, monkeypatch):
    root = tmp_path / "release test"
    root.mkdir()
    for key in list(os.environ):
        if key.startswith("GIT_"):
            monkeypatch.delenv(key)
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", os.devnull)
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "true")
    monkeypatch.setattr(release, "ROOT", root.resolve())
    release.git("init", "-q")
    (root / "demo.sh").write_bytes(b"echo hello\n")
    from assurance.intake.integrity import sample_png

    (root / "file with spaces.png").write_bytes(sample_png())
    (root / "file with spaces.png").chmod(0o755)
    (root / ".gitignore").write_text(".env*\n")
    (root / ".env.local").write_text("placeholder")
    return root


def test_preview_and_alternate_index_produce_same_archive(repo, tmp_path, monkeypatch):
    with pytest.raises(ValueError, match="No staged"):
        release.candidate(staged=True)
    before = set((repo / ".git/objects").rglob("*"))
    entries, modes = release.candidate(preview=True)
    assert modes == {
        ".gitignore": 0o100644,
        "demo.sh": 0o100644,
        "file with spaces.png": 0o100755,
    }
    assert not (repo / ".git/index").exists()
    assert before == set((repo / ".git/objects").rglob("*"))
    path, expected = write_package(entries, tmp_path, modes)
    monkeypatch.setenv("GIT_INDEX_FILE", str(tmp_path / "other-index"))
    release.git("add", "--all")
    staged, staged_modes = release.candidate(staged=True)
    assert not (repo / ".git/index").exists()
    assert release.verify_package(staged, staged_modes, path) == expected
    assert write_package(staged, tmp_path, staged_modes)[1] == expected


def test_index_rejects_omitted_files_deleted_files_and_unstaged_bytes(repo):
    release.git("add", "demo.sh")
    index = repo / ".git/index"
    old = index.read_bytes()
    release.candidate(preview=True)
    assert index.read_bytes() == old
    with pytest.raises(ValueError, match="Missing from index"):
        release.candidate(staged=True)
    release.git("add", "--all")
    (repo / "demo.sh").write_bytes(b"echo world\n")
    with pytest.raises(ValueError, match="Index content"):
        release.candidate(staged=True)
    (repo / "demo.sh").unlink()
    with pytest.raises(ValueError, match="regular file"):
        release.candidate(staged=True)


def test_index_inspects_the_blob_even_if_worktree_was_cleaned(repo):
    (repo / "demo.sh").write_bytes(b"-----BEGIN " + b"PRIVATE KEY-----")
    release.git("add", "--all")
    (repo / "demo.sh").write_bytes(b"echo hello\n")
    with pytest.raises(ValueError, match="credentials"):
        release.candidate(staged=True)


def test_staged_intent_is_not_a_blob(repo):
    release.git("add", "--all")
    (repo / "empty").touch()
    release.git("add", "--intent-to-add", "empty")
    with pytest.raises(ValueError, match="intent-to-add"):
        release.candidate(staged=True)


def test_index_preserves_mode_and_blocks_non_regular_entries(repo):
    release.git("add", "--all")
    release.git("update-index", "--chmod=+x", "demo.sh")
    with pytest.raises(ValueError, match="mode differs"):
        release.candidate(staged=True)
    (repo / "link").symlink_to("demo.sh")
    release.git("add", "link")
    with pytest.raises(ValueError, match="non-regular"):
        release.read_index()


@pytest.mark.parametrize("change", ["add", "remove", "edit", "chmod"])
def test_verified_index_must_still_match_the_reviewed_archive(repo, tmp_path, change):
    entries, modes = release.candidate(preview=True)
    path, _ = write_package(entries, tmp_path, modes)
    script = repo / "demo.sh"
    if change == "add":
        (repo / "surprise").touch()
    elif change == "remove":
        script.unlink()
    elif change == "edit":
        script.write_bytes(b"echo other\n")
    else:
        script.chmod(0o755)
    release.git("add", "--all")
    with pytest.raises(ValueError, match="Archive"):
        release.verify_package(*release.candidate(staged=True), path)
