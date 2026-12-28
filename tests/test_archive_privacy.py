"""Inspect recipient bytes, including renamed inner archives."""

import io
import stat
import zipfile

import pytest

from scripts import archive_privacy as privacy


def archive(name, content, *others, comment=b""):
    stream = io.BytesIO()
    with zipfile.ZipFile(stream, "w", compression=zipfile.ZIP_DEFLATED) as output:
        output.writestr(name, content)
        for member, body in others:
            output.writestr(member, body)
        output.comment = comment
    return stream.getvalue()


def test_realistic_source_and_nested_fixture_allowances(tmp_path):
    inner = archive(
        "review/compose.yaml",
        b"postgresql:" + b"//reviewer:$" + b"{RI_DB_PASSWORD}@db",
        ("sample.txt", b"reviewer@example.invalid"),
    )
    candidate = tmp_path / "candidate.zip"
    candidate.write_bytes(archive("Source.zip", inner, ("README.md", b"Read me")))
    report = privacy.scan_archive(candidate)
    assert report == privacy.scan_archive(candidate.read_bytes())
    assert report["depth"] == report["archives"] == 2
    assert report["files"] == 4
    assert report["bytes"] > len(inner)


@pytest.mark.parametrize(
    "body",
    [
        b"/Us" + b"ers/fixture/private",
        b"/ho" + b"me/runner/work",
        b"/private/" + b"var/folders/fixture/run",
        b"C:" + b"\\Users\\fixture\\profile",
        rb"\u002fUs" + rb"ers\/fixture\/private",
        b"host" + b'name="fixture-desktop"',
        b"computer" + b"name=fixture",
        b"Trace" + b"back (most recent call last)",
        b"<system-" + b"err>fixture</system-err>",
        b"author" + b"@private.invalid",
        b"ghp_" + b"a" * 36,
        b"sk-proj-" + b"x" * 40,
        b"Bearer " + b"x" * 40,
        b"-----BEGIN RSA " + b"PRIVATE KEY-----",
        b'{"api_' + b'key":"fixture-value"}',
        b"redis:" + b"//fixture:secret@localhost",
        b"\x89PNG\r\n\x1a\n" + b"AKIA" + b"X" * 16,
    ],
)
def test_private_data_inside_renamed_archive_rejected_without_echo(body):
    name = "image.png" if body.startswith(b"\x89") else "report.txt"
    with pytest.raises(ValueError) as error:
        privacy.scan_archive(archive("inner.dat", archive(name, body)))
    assert "fixture" not in str(error.value)
    assert "inner.dat" not in str(error.value)


@pytest.mark.parametrize(
    "name",
    [
        ".env.production",
        "settings/credentials.json",
        ".local/cache.xml",
        "test-results/pass.xml",
        "report.log",
        "session.har",
        "keys.pem",
        "trace.zip",
        "account.trace",
        "test.trace",
        "routes.network",
        "api.log",
        "/report.txt",
        "../report.txt",
        "folder\\report.txt",
        "a//report.txt",
        "report. ",
        "fixture" + "@private.invalid",
    ],
)
def test_nested_private_names_checked_even_when_content_is_a_zip(name):
    for body in (b"fixture", archive("plain.txt", b"plain")):
        with pytest.raises(ValueError):
            privacy.scan_archive(archive("inner.zip", archive(name, body)))


def test_only_fixed_importer_notices_allowed():
    for name, notice in [
        ("test.trace", privacy.TRACE_NOTICE),
        ("api.log", privacy.LOG_NOTICE),
        ("browser.log", privacy.LOG_NOTICE),
    ]:
        assert privacy.scan_archive(archive(name, notice))["files"] == 1
        with pytest.raises(ValueError):
            privacy.scan_archive(archive(name, notice + b"extra"))


def test_malformed_envelopes_links_aliases_and_metadata_rejected():
    link = zipfile.ZipInfo("file")
    link.create_system = 3
    link.external_attr = (stat.S_IFLNK | 0o777) << 16
    for candidate in (
        archive(link, b"target"),
        archive("one", b"first", ("ONE", b"second")),
        archive("file", b"hello", comment=b"unexpected"),
        archive("file", b"hello") + b"unexpected",
        archive("report.zip", b"not zipped"),
        archive("report.png", b"text"),
        archive("report.txt", b"\x00binary"),
        archive("report.txt", b"\xff"),
    ):
        with pytest.raises(ValueError):
            privacy.scan_archive(candidate)


@pytest.mark.parametrize(
    ("field", "limit"),
    [
        ("MAX_DEPTH", 1),
        ("MAX_ARCHIVES", 1),
        ("MAX_FILES", 2),
        ("MAX_TOTAL", 50_000),
        ("MAX_ARCHIVE", 50_000),
    ],
)
def test_one_budget_for_every_nested_member(monkeypatch, field, limit):
    payload = archive("expanded.txt", b"0" * 100_000)
    candidate = archive("a.zip", payload, ("b.zip", payload))
    assert len(candidate) < 1000
    monkeypatch.setattr(privacy, field, limit)
    with pytest.raises(ValueError):
        privacy.scan_archive(candidate)
