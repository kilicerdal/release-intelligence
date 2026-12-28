"""Small, generated controls for the local evidence integrity dashboard."""

import io
import struct
import zipfile
import zlib

from scripts.attachment_integrity import PNG, screenshot, trace_archive

from .junit import parse


def _chunk(tag, payload):
    return (
        struct.pack(">I", len(payload))
        + tag
        + payload
        + struct.pack(">I", zlib.crc32(tag + payload))
    )


def sample_png():
    header = struct.pack(">IIBBBBB", 2, 2, 8, 2, 0, 0, 0)
    row = b"\0\x12\x85\x73\xff\xff\xff"
    return (
        PNG
        + _chunk(b"IHDR", header)
        + _chunk(b"IDAT", zlib.compress(row * 2))
        + _chunk(b"IEND", b"")
    )


def sample_trace(*, complete=True):
    body = io.BytesIO()
    events = b'{"type":"context-options"}\n{"type":"before","callId":"check"}\n'
    if complete:
        events += b'{"type":"after","callId":"check"}\n'
    with zipfile.ZipFile(body, "w") as archive:
        archive.writestr("test.trace", events)
        archive.writestr("sample.network", b'{"type":"resource-snapshot"}\n')
    return body.getvalue()


def controls():
    rows = []

    def check(kind, title, value, expected, preview, why, action):
        accepted = True
        reason = "Structure verified"
        try:
            if kind == "JUnit":
                parse(value)
            elif kind == "PNG":
                screenshot(value)
            else:
                trace_archive(value, projected=False)
        except ValueError as exc:
            accepted = False
            reason = str(exc)
        rows.append(
            {
                "kind": kind,
                "title": title,
                "expected": expected,
                "accepted": accepted,
                "preview": preview,
                "reason": reason,
                "why": why,
                "action": action,
            }
        )

    xml = '<testsuite tests="1" failures="0">\n  <testcase classname="Cart" name="total"/>\n</testsuite>'
    conflict = xml.replace('failures="0"', 'failures="0" Failures="1"')
    hidden = xml.replace(
        "/>", ">\n    <system-out><failure/></system-out>\n  </testcase>"
    )
    check(
        "JUnit",
        "Conflicting counters",
        conflict,
        False,
        conflict,
        "Two spellings of the failure count tell different stories. Reading only the lowercase field would hide the conflict.",
        "Export a fresh report with one lowercase counter per outcome. Check each total against the case list.",
    )
    check(
        "JUnit",
        "Hidden failure",
        hidden,
        False,
        hidden,
        "A failure sits inside a log element. A reader that discards logs could count this case as passed.",
        "Place each outcome directly inside its test case and keep log content as plain text.",
    )
    check(
        "JUnit",
        "Consistent report",
        xml,
        True,
        xml,
        "One named test has no failure, error or skip. Both suite totals agree with the case.",
        "Continue to mapping and confirm the test covers the changed requirement.",
    )
    image = sample_png()
    damaged = image[:-1] + bytes([image[-1] ^ 1])
    check(
        "PNG",
        "Header only",
        image[:8],
        False,
        "PNG signature · 8 bytes\nNo header, pixels or end marker",
        "The signature identifies the format but the file ends before the first image chunk.",
        "Capture a new screenshot and wait for the write to finish before packaging it.",
    )
    check(
        "PNG",
        "Checksum mismatch",
        damaged,
        False,
        "IHDR → IDAT → IEND\nLast checksum bit changed",
        "The end marker no longer matches its stored checksum. The file may have changed in transit.",
        "Retrieve the original capture and compare its digest before importing again.",
    )
    check(
        "PNG",
        "Complete image",
        image,
        True,
        "IHDR → IDAT → IEND\n2 × 2 pixels · RGB",
        "Every chunk is intact and the decompressed rows match the declared dimensions.",
        "Review the screenshot content and its association with the test.",
    )
    trace = sample_trace()
    check(
        "Trace",
        "Interrupted call",
        sample_trace(complete=False),
        False,
        "context-options → before(check)\nMissing after(check)",
        "The ZIP is readable, but the recorded action ends without a result.",
        "Let the test finish, close the trace recorder and collect the new archive.",
    )
    check(
        "Trace",
        "Truncated archive",
        trace[:-1],
        False,
        "test.trace + sample.network\nLast ZIP byte removed",
        "The archive ends before its directory record is complete.",
        "Finish the transfer and compare the archive with the original before retrying.",
    )
    check(
        "Trace",
        "Paired call",
        trace,
        True,
        "context-options → before(check) → after(check)",
        "The archive contains a network entry and a complete test call.",
        "Compare observed routes with the expected browser activity.",
    )
    return rows
