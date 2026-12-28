"""Validate the bounded PNG and Playwright formats used by this project."""

import io
import json
import stat
import struct
import zipfile
import zlib
from pathlib import PurePosixPath

PNG = b"\x89PNG\r\n\x1a\n"
TRACE_NOTICE = b'{"format":"ri-normalized-calls-1","rawTraceIncluded":false}\n'
MAX_ATTACHMENT = 32 * 1024**2
MAX_PIXELS = 8_388_608
MAX_SIDE = 8192
MAX_CHUNKS = 4096
METADATA = {b"sRGB": 1, b"gAMA": 4, b"cHRM": 32, b"pHYs": 9}


def require(valid, reason):
    if not valid:
        raise ValueError(reason)


def screenshot(body):
    """Read a non-interlaced 8-bit RGB or RGBA screenshot without rendering it."""
    require(body.startswith(PNG), "Missing PNG signature")
    require(len(body) <= MAX_ATTACHMENT, "PNG exceeds the attachment limit")
    pos, chunks = len(PNG), 0
    width = height = stride = 0
    compressed = bytearray()
    seen = set()
    while True:
        chunks += 1
        require(chunks <= MAX_CHUNKS, "Too many PNG chunks")
        require(pos + 12 <= len(body), "Truncated PNG chunk")
        size, tag = struct.unpack_from(">I4s", body, pos)
        end = pos + 8 + size
        require(end + 4 <= len(body), "Truncated PNG payload")
        actual = zlib.crc32(memoryview(body)[pos + 4 : end])
        require(
            actual == struct.unpack_from(">I", body, end)[0], "PNG checksum mismatch"
        )
        data = memoryview(body)[pos + 8 : end]
        pos = end + 4
        if chunks == 1:
            require(tag == b"IHDR" and size == 13, "Missing or malformed PNG header")
            width, height, depth, color, compression, filtering, interlace = (
                struct.unpack(">IIBBBBB", data)
            )
            require(
                0 < width <= MAX_SIDE
                and 0 < height <= MAX_SIDE
                and width * height <= MAX_PIXELS,
                "Unsupported PNG dimensions",
            )
            require(
                depth == 8
                and color in (2, 6)
                and not (compression or filtering or interlace),
                "Expected a non-interlaced 8-bit RGB or RGBA screenshot",
            )
            stride = width * (3 if color == 2 else 4) + 1
        elif tag in METADATA:
            require(
                tag not in seen and b"IDAT" not in seen and size == METADATA[tag],
                "Invalid PNG metadata",
            )
        elif tag == b"IDAT":
            compressed.extend(data)
        elif tag == b"IEND":
            require(
                size == 0 and pos == len(body) and compressed,
                "Incomplete PNG or trailing data",
            )
            break
        else:
            raise ValueError("Unexpected PNG chunk")
        seen.add(tag)

    expected = stride * height
    inflater = zlib.decompressobj()
    try:
        pixels = inflater.decompress(compressed, expected + 1)
    except zlib.error:
        raise ValueError("Damaged PNG image stream") from None
    require(
        inflater.eof
        and not inflater.unconsumed_tail
        and not inflater.unused_data
        and len(pixels) == expected,
        "PNG image stream disagrees with its dimensions",
    )
    require(
        all(pixels[i] <= 4 for i in range(0, expected, stride)),
        "Invalid PNG row filter",
    )
    return width, height


def _events(body, *, primary):
    """A ZIP can have valid CRCs while containing an interrupted test recording."""
    require(body and body.count(b"\n") < 20_000, "Missing or excessive trace events")
    active, ended = set(), set()
    for index, row in enumerate(body.splitlines()):
        event = json.loads(row)
        require(
            isinstance(event, dict) and isinstance(event.get("type"), str),
            "Invalid trace event",
        )
        kind = event["type"]
        require((index == 0) == (kind == "context-options"), "Invalid trace context")
        if kind in ("before", "after"):
            key = event.get("callId")
            require(
                isinstance(key, str) and key and key not in ended,
                "Invalid trace call ID",
            )
            if kind == "before":
                require(key not in active, "Repeated trace call")
                active.add(key)
            else:
                require(key in active, "Unmatched trace result")
                active.remove(key)
                ended.add(key)
    require(not active and (not primary or ended), "Incomplete trace calls")


def trace_archive(body, *, projected):
    """Check the complete archive before observations are read from network entries."""
    require(
        len(body) <= MAX_ATTACHMENT
        and body.startswith(b"PK\x03\x04")
        and body[-22:-18] == b"PK\x05\x06"
        and body[-2:] == b"\0\0",
        "Truncated or malformed trace archive",
    )
    require(
        int.from_bytes(body[-12:-10], "little") <= 1024
        and int.from_bytes(body[-10:-6], "little") <= 1024**2,
        "Excessive trace directory",
    )
    try:
        with zipfile.ZipFile(io.BytesIO(body)) as archive:
            items = archive.infolist()
            names = set(archive.namelist())
            require(
                len(names) == len(items) <= 1024
                and "test.trace" in names
                and sum(i.file_size for i in items) <= MAX_ATTACHMENT
                and any(i.filename.endswith(".network") and i.file_size for i in items),
                "Incomplete trace inventory",
            )
            if projected:
                require(
                    names == {"test.trace", "routes.network"},
                    "Unexpected synthetic trace inventory",
                )
            for entry in items:
                name = entry.filename
                path = PurePosixPath(name)
                require(
                    name.isprintable()
                    and "\\" not in name
                    and ":" not in name
                    and path.parts
                    and str(path) == name == entry.orig_filename
                    and ".." not in path.parts
                    and not path.is_absolute()
                    and stat.S_IFMT(entry.external_attr >> 16) in (0, stat.S_IFREG)
                    and entry.compress_type
                    in (zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED)
                    and not entry.flag_bits & 1,
                    "Invalid trace member",
                )
                raw = archive.read(entry)
                if name.endswith(".png"):
                    screenshot(raw)
                elif name.endswith(".trace"):
                    if projected:
                        require(
                            raw == TRACE_NOTICE, "Unexpected synthetic trace notice"
                        )
                    else:
                        _events(raw, primary=name == "test.trace")
    except (
        zipfile.BadZipFile,
        EOFError,
        RuntimeError,
        RecursionError,
        zlib.error,
        UnicodeError,
        json.JSONDecodeError,
    ):
        raise ValueError("Unreadable browser trace") from None
