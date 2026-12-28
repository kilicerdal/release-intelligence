"""Complete attachment checks, isolated from collector and database state."""

import io
import struct
import zipfile
import zlib

import pytest
from fastapi.testclient import TestClient

from assurance.intake.integrity import _chunk, sample_png, sample_trace
from scripts.attachment_integrity import PNG, TRACE_NOTICE, screenshot, trace_archive
from server import app


def image(
    *, width=1, height=1, color=2, interlace=0, data=b"\0RGB", encoded=None, extra=b""
):
    header = struct.pack(">IIBBBBB", width, height, 8, color, 0, 0, interlace)
    pixels = zlib.compress(data) if encoded is None else encoded
    return (
        PNG
        + _chunk(b"IHDR", header)
        + extra
        + _chunk(b"IDAT", pixels[:1])
        + _chunk(b"IDAT", pixels[1:])
        + _chunk(b"IEND", b"")
    )


def test_complete_png_supports_split_streams_and_transparency():
    assert screenshot(sample_png()) == (2, 2)
    assert screenshot(image()) == (1, 1)
    assert screenshot(image(color=6, data=b"\x04RGBA")) == (1, 1)


@pytest.mark.parametrize(
    "bad",
    [
        PNG,
        sample_png()[:-1],
        sample_png() + b"x",
        sample_png()[:-1] + b"\0",
        PNG + _chunk(b"IEND", b""),
        image(width=0),
        image(height=8193),
        image(width=4096, height=4096),
        image(interlace=1),
        image(color=3),
        image(data=b"\x05RGB"),
        image(data=b"\0RG"),
        image(data=b"\0RGBA"),
        image(encoded=b"!broken"),
        image(encoded=zlib.compress(b"\0RGB")[:-1]),
        image(encoded=zlib.compress(b"\0RGB") * 2),
        image(encoded=zlib.compress(bytes(1024**2))),
        image(extra=_chunk(b"IHDR", b"")),
        image(extra=_chunk(b"tEXt", b"metadata")),
    ],
    ids=lambda body: "png-" + str(len(body)),
)
def test_strict_png_validation(bad):
    with pytest.raises(ValueError):
        screenshot(bad)


def archive(entries):
    data = io.BytesIO()
    with zipfile.ZipFile(data, "w") as output:
        for name, value in entries.items():
            output.writestr(name, value)
    return data.getvalue()


NETWORK = {"routes.network": b'{"type":"resource-snapshot"}\n'}
NORMAL = archive({"test.trace": TRACE_NOTICE, **NETWORK})


def test_two_trace_formats_are_distinct():
    trace_archive(sample_trace(), projected=False)
    trace_archive(NORMAL, projected=True)
    for blob, flag in [(sample_trace(), True), (NORMAL, False)]:
        with pytest.raises(ValueError):
            trace_archive(blob, projected=flag)


@pytest.mark.parametrize(
    "bad",
    [
        sample_trace()[:-1],
        sample_trace() + b"x",
        sample_trace(complete=False),
        sample_trace().replace(b"resource-snapshot", b"resource-snapsho_"),
        sample_trace().replace(b"context-options", b"context-OPTIONs"),
        archive(NETWORK),
        archive({"test.trace": b"{}"}),
        *[
            archive({"test.trace": raw, **NETWORK})
            for raw in (
                b"",
                b"invalid",
                b"[]",
                b'{"type":"context-options"}\n',
                b'{"type":"context-options"}\n{"type":"after","callId":"a"}\n',
            )
        ],
    ],
    ids=lambda body: "trace-" + str(len(body)),
)
def test_rejects_corrupt_native_trace(bad):
    with pytest.raises(ValueError):
        trace_archive(bad, projected=False)


@pytest.mark.parametrize(
    "changes",
    [
        {"test.trace": TRACE_NOTICE[:-1]},
        {"routes.network": b""},
        {"extra": b"smuggled"},
    ],
)
def test_projected_trace_has_exact_notice_and_inventory(changes):
    with pytest.raises(ValueError):
        trace_archive(
            archive({"test.trace": TRACE_NOTICE, **NETWORK, **changes}), projected=True
        )


def test_integrity_examples_exercise_actual_readers(monkeypatch):
    client = TestClient(app)
    response = client.get("/intake/integrity")
    assert response.status_code == 200
    assert response.headers["cache-control"] == "private, no-store"
    rows = response.json()
    assert len(rows) == 9
    assert all(item["expected"] == item["accepted"] for item in rows)
    assert sum(r["accepted"] for r in rows) == 3
    monkeypatch.setattr("assurance.intake.integrity.parse", lambda _: None)
    rerun = client.get("/intake/integrity").json()
    assert rerun[0]["accepted"] and not rerun[0]["expected"]
