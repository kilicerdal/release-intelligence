"""Check public distribution without relying on local receipts or network."""

from hashlib import sha256
from io import BytesIO
from zipfile import ZipFile

import pytest

from scripts import launch_bundle as launch
from scripts import scorecard
from scripts import verification_contract as contract
from tests.verification_samples import store_results


@pytest.fixture
def full(tmp_path):
    store_results(tmp_path, "full")
    return contract.inspect_results(tmp_path, "full")


def archive_for(tmp_path, full, *, headline=None, card=None):
    archive = tmp_path / (launch.RELEASE + ".zip")
    files = {path: b"demo" for path in launch.FILES.values()}
    files.update(
        {
            "README.md": headline
            or scorecard.section(contract.public_run(full, "full")).encode(),
            scorecard.RELATIVE.as_posix(): card or launch.card(full),
            scorecard.CASES.as_posix(): contract.execution_document(
                {"full": tmp_path}, launch.card(full)
            ),
            "showcase/Release-Intelligence-v14.4.md": "".join(
                f"\n## {n // 60:02}:{n % 60:02} · chapter\n\ntext"
                for n in range(0, 120, 8)
            ).encode(),
            launch.kit_review.INTRO: "".join(
                f"\n## 00:{s:02} · Test\n\nIllustration\n" for s in range(0, 30, 5)
            ).encode(),
            "private-log.txt": b"should never appear as an outer asset",
        }
    )
    with ZipFile(archive, "w") as z:
        for name, body in files.items():
            z.writestr(launch.RELEASE + "/" + name, body)
    quick = tmp_path / "quick"
    quick.mkdir()
    store_results(quick, "quick")
    docs = contract.public_documents(
        sha256(archive.read_bytes()).hexdigest(),
        {"full": full, "quick": contract.inspect_results(quick, "quick")},
    )
    docs[".cases"] = contract.execution_document(
        {"full": tmp_path, "quick": quick}, docs[".json"]
    )
    return archive, docs


def test_explicit_asset_set_and_every_checksum(tmp_path, full):
    archive, docs = archive_for(tmp_path, full)
    assets = launch.collect(archive, full, docs)
    assert set(assets) == {
        "Start.html",
        "Cover.png",
        "Case-study.pdf",
        "Introduction.mp4",
        "Introduction.txt",
        "Demonstration.mp4",
        "Transcript.txt",
        "Verification.json",
        "Verification.md",
        "Archive-results.json",
        "Cases.json",
        "check_executions.py",
        archive.name,
        archive.name + ".sha256",
        "START-HERE.txt",
        "Sample-review.json",
        "LICENSE",
    }
    assert b"private_case" not in assets["Verification.json"]
    assert b"private_case" not in assets["Cases.json"]
    assert b"chmod u+x ./ri" in assets["START-HERE.txt"]
    assert (
        b"check_executions.py Cases.json Archive-results.json --archive"
        in assets["START-HERE.txt"]
    )
    assert assets["Transcript.txt"].count(b"chapter") == 15
    raw = launch.package(assets)
    assert raw == launch.package(dict(reversed(list(assets.items()))))
    with ZipFile(BytesIO(raw)) as z:
        assert z.testzip() is None and len(z.infolist()) == len(assets) + 1
        manifest = z.read(launch.RELEASE + "/SHA256SUMS").decode().splitlines()
        assert len(manifest) == len(assets)
        for line in manifest:
            checksum, name = line.split("  ", 1)
            assert checksum == sha256(z.read(launch.RELEASE + "/" + name)).hexdigest()


@pytest.mark.parametrize("problem", ["headline", "card", "identity", "cases"])
def test_reject_a_stale_public_claim(tmp_path, full, problem):
    archive, docs = archive_for(
        tmp_path,
        full,
        **({problem: b"unverified"} if problem in ("headline", "card") else {}),
    )
    if problem == "identity":
        docs[".json"] = contract.encoded({"archive_sha256": "9" * 64})
    if problem == "cases":
        docs[".cases"] = docs[".cases"].replace(b'"passed"', b'"skipped"', 1)
    with pytest.raises(ValueError):
        launch.collect(archive, full, docs)


@pytest.mark.parametrize(
    "name", ["../demo", "nested/item", "one\\two", "bad\nline", "SHA256SUMS", ".."]
)
def test_reject_unsafe_names(name):
    with pytest.raises(ValueError):
        launch.package({name: b"demo"})


def test_short_transcript_rejected():
    with pytest.raises(ValueError):
        launch.transcript("# Film\n## Scene 1")


def test_scorecard_refresh_recounts_the_full_run_in_two_files(
    tmp_path, full, monkeypatch, capsys
):
    path = tmp_path / scorecard.RELATIVE
    monkeypatch.setattr(launch, "CARD", path)
    launch.refresh(tmp_path)
    assert capsys.readouterr().out.strip() == launch.headline(full)
    assert path.read_bytes() == launch.card(full)
    assert (tmp_path / scorecard.CASES).read_bytes() == contract.execution_document(
        {"full": tmp_path}, path.read_bytes()
    )
