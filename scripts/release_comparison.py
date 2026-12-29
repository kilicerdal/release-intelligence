"""Compare verified, anonymous full runs and offline Chromium measurements."""

import argparse
import re
import sys
from pathlib import Path
from zipfile import BadZipFile, ZipFile

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from scripts import check_executions as records
from scripts.check_executions import digest, parse, read, require

ROOT = Path(__file__).resolve().parents[1]
V15 = "v15.0.0"
PREFIX = "Release-Intelligence-"
# The first two files match the corresponding entries in the published source ZIP.
# The lab runs on published HTML and source were retained separately.
HISTORY = {
    "coverage.json": "d811b490771a1a19fcb96c7de773c1413263d6dd051dfa2262d9f23877be5574",
    "verification.json": "3fdd757fddf9555489abac0001f8181950d44e45f3f04455674b759821b8ea55",
    "executions.json": "8a1309505c4d449a7a28bc20b47cf0dbbbef9b1ffff538f9214f345ac0a1452b",
    "performance.json": "52cf05acfd6098348e92a38ae41877054392a3c0aaa5fc457bd24d553dbcd868",
}
V15_MANIFEST = "a5e1337c7b8f928a4e412908d2d4a299d19aba65efe7db5dc8744429c88ab43e"
V15_HTML = "6516c36323c60f5ee6fcfbe1c9dedb954663b0122e5fd6805f9e79c06394241f"
METRICS = {
    "bytes": "Offline demo (bytes)",
    "gzipBytes": "Gzip (bytes)",
    "readyP75Ms": "Ready p75 (ms)",
    "interactionP95Ms": "Interaction p95 (ms)",
    "retainedHeapBytes": "Retained heap (bytes)",
    "heapGrowthBytes": "Heap growth (bytes)",
}


def number(value):
    require(type(value) is int and 0 <= value < 2**53, "Invalid measurement.")
    return value


def performance(raw, html_sha, size=None):
    if raw is None:
        return {"bytes": size}, None
    data = parse(raw)
    require(data["html_sha256"] == html_sha, "Timing report belongs to another demo.")
    measured = data["measurements"]
    records.exact_keys(measured, METRICS)
    for value in measured.values():
        number(value)
    require(
        measured["bytes"] > 0
        and 0 < measured["gzipBytes"] <= measured["bytes"]
        and (size is None or measured["bytes"] == size),
        "Demo size mismatch.",
    )
    for key, metric, count, index in (
        ("ready", "readyP75Ms", 5, 3),
        ("interaction", "interactionP95Ms", 36, 34),
    ):
        samples = data[key]
        require(
            isinstance(samples, list) and len(samples) == count, "Wrong sample count."
        )
        require(
            sorted(map(number, samples))[index] == measured[metric],
            "Percentile mismatch.",
        )
    start, end = number(data["before"]), number(data["after"])
    require(
        measured["retainedHeapBytes"] == end
        and measured["heapGrowthBytes"] == max(0, end - start),
        "Heap mismatch.",
    )
    viewport = data["viewport"]
    records.exact_keys(viewport, ["width", "height"])
    require(all(number(x) > 0 for x in viewport.values()), "Invalid viewport.")
    require(
        re.fullmatch(r"[a-z0-9_-]{1,24}", data["platform"])
        and re.fullmatch(r"[0-9.]{1,32}", data["browser"]),
        "Invalid measurement environment.",
    )
    return measured, {k: data[k] for k in ("browser", "platform", "viewport")}


def verify_coverage_source(archive, tag, data):
    """Compare scoped code and tests in the verified ZIP without extracting it."""
    prefix = PREFIX + tag + "/"
    expected = {**data["sourceFiles"], **data["testFiles"]}
    with ZipFile(archive) as source:
        seen = set()
        for entry in source.infolist():
            if not entry.filename.startswith(prefix):
                continue
            name = entry.filename[len(prefix) :]
            if not re.fullmatch(
                r"(?:assurance/(?:intake|rollout)/.+|tests/test_(?:intake|rollout[^/]*))\.py",
                name,
            ):
                continue
            require(
                name not in seen
                and name in expected
                and entry.file_size <= records.LIMIT,
                "Coverage scope differs from the supplied source.",
            )
            with source.open(entry) as stream:
                body = stream.read(records.LIMIT + 1)
            require(
                len(body) == entry.file_size and digest(body) == expected[name],
                "Coverage file contents changed.",
            )
            seen.add(name)
    require(seen == set(expected), "Coverage source files are missing.")


def checked_coverage(raw, tag, archive, summary):
    from scripts.measure_coverage import validate

    data = validate(parse(raw), root=ROOT if archive is None and tag != V15 else None)
    require(data["tag"] == tag, "Coverage belongs to another release.")
    if archive is None and tag != V15:
        require(data["sourceZipSha256"] is None, "Expected a checkout measurement.")
    if archive is not None:
        require(
            data["sourceZipSha256"] in (None, summary["archive_sha256"]),
            "Coverage belongs to another source archive.",
        )
        verify_coverage_source(archive, tag, data)
    return data


def snapshot(
    tag,
    provenance,
    summary,
    cases,
    html_sha,
    timing,
    *,
    size=None,
    archive=None,
    coverage=None,
):
    counts = records.verify(cases, summary, archive=archive)["full"]
    data = parse(summary)
    if archive is None:
        require(data["version"] == PREFIX + tag, "Wrong scorecard version.")
        full = data["full"]
    else:
        full = data["runs"]["full"]
    stages = full["stages"]
    require(
        isinstance(stages, list)
        and stages
        and len(stages) == len(set(stages))
        and all(re.fullmatch(r"[a-z][a-z0-9-]{0,70}", name) for name in stages),
        "Invalid verification stages.",
    )
    verified = parse(cases)["runs"]["full"]
    ids = {name: set(verified[name]) for name in ("pytest", "java")}
    ids.update({k: set(v) for k, v in verified["playwright"].items()})
    measured, environment = performance(timing, html_sha, size)
    return {
        "tag": tag,
        "source": provenance,
        "html_sha256": html_sha,
        "summary_sha256": digest(summary),
        "performance_sha256": digest(timing) if timing else None,
        "coverage_sha256": digest(coverage) if coverage else None,
        "coverage": checked_coverage(coverage, tag, archive, data)
        if coverage is not None
        else None,
        "passed": counts["passed"],
        "ids": ids,
        "stages": set(stages),
        "dashboard": number(full["dashboard"]),
        "portable": number(full["portable"]),
        "metrics": measured,
        "environment": environment,
    }


def historical(name):
    raw = read(ROOT / "evaluation/v15.0" / name)
    require(digest(raw) == HISTORY[name], "Changed v15.0.0 evidence.")
    return raw


def baseline():
    return snapshot(
        V15,
        "published release",
        historical("verification.json"),
        historical("executions.json"),
        V15_HTML,
        historical("performance.json"),
        coverage=historical("coverage.json"),
    )


def candidate():
    tag = parse(read(ROOT / "app/release.json"))["tag"]
    require(re.fullmatch(r"v[0-9]+\.[0-9]+\.[0-9]+", tag), "Unexpected release tag.")
    folder = ROOT / "evaluation" / tag.rsplit(".", 1)[0]
    html = read(ROOT / "demo/interactive/index.html")
    return snapshot(
        tag,
        "candidate snapshot",
        read(folder / "verification.json"),
        read(folder / "executions.json"),
        digest(html),
        read(folder / "performance.json"),
        coverage=read(folder / "coverage.json"),
        size=len(html),
    )


def assets(folder):
    """Read only the evidence we compare. Never run a downloaded checker."""
    raw = read(folder / "SHA256SUMS")
    hashes = {}
    for row in raw.decode().splitlines():
        match = re.fullmatch(r"([a-f0-9]{64})  ([A-Za-z0-9][A-Za-z0-9_.-]+)", row)
        require(
            match and match[2] not in hashes, "Malformed or duplicate release entry."
        )
        hashes[match[2]] = match[1]
    demos = [
        m
        for f in hashes
        if (
            m := re.fullmatch(
                r"Release-Intelligence-(v[0-9]+\.[0-9]+\.[0-9]+)\.html", f
            )
        )
    ]
    require(len(demos) == 1, "Expected one versioned demo.")
    tag = demos[0][1]
    if tag == V15:
        require(
            digest(raw) == V15_MANIFEST, "This is not the published v15.0.0 manifest."
        )

    def verified(name):
        body = read(folder / name)
        require(
            len(body) <= records.LIMIT and hashes.get(name) == digest(body),
            "Attachment mismatch.",
        )
        return body

    html = verified(demos[0][0])
    summary = verified("Archive-results.json")
    archive = PREFIX + tag + ".zip"
    require(
        archive in hashes and hashes[archive] == parse(summary)["archive_sha256"],
        "Archive identity mismatch.",
    )
    timing = (
        historical("performance.json")
        if tag == V15
        else (verified("Performance.json") if "Performance.json" in hashes else None)
    )
    result = snapshot(
        tag,
        "supplied release files",
        summary,
        verified("Cases.json"),
        digest(html),
        timing,
        size=len(html),
        archive=folder / archive,
        coverage=verified("Coverage.json") if "Coverage.json" in hashes else None,
    )
    result["manifest_sha256"] = digest(raw)
    return result


def difference(a, b):
    return {
        "before": a,
        "after": b,
        "delta": b - a if a is not None and b is not None else None,
    }


def members(a, b):
    return {
        **difference(len(a), len(b)),
        "added": sorted(b - a),
        "retired": sorted(a - b),
        "retained": len(a & b),
    }


def guide_cases(tag):
    """Recognize the versioned input parameters of test_instructions150."""
    edition = tag.rsplit(".", 1)[0]
    guide = edition.upper().replace(".", "") + ".md"
    page = "docs/" + guide
    pairs = [
        ("docs/ENGINEERING129.md", guide, "V134.md"),
        ("docs/PUBLICATION.md", PREFIX + tag, PREFIX + "v14.4.0-rc.1"),
        (
            "README.md",
            f"evaluation/{edition}/verification.json",
            "evaluation/v14.4/verification.json",
        ),
        (
            "docs/VERIFICATION11.md",
            f"evaluation/{edition}/executions.json",
            "evaluation/v14.4/executions.json",
        ),
        (page, "scripts/check_executions.py", "scripts/previous.py"),
        (page, "archive=.local/releases/", "archive=.old/releases/"),
        (page, tag, "v14.4.0-rc.1"),
    ]
    return {
        digest(
            records.canonical(
                [
                    "",
                    "pytest",
                    "tests.test_instructions150",
                    "test_stale_instruction_is_rejected[" + "-".join(parts) + "]",
                ]
            )
        )
        for parts in pairs
    }


def coverage_change(first, second):
    def profile(data):
        if data is None:
            return None
        return {
            key: data[key]
            for key in ("schema", "instrument", "version", "testsSha256", "testsPassed")
        }

    before, after = profile(first), profile(second)
    matched = bool(
        first
        and second
        and before == after
        and first["sourceFiles"].keys() == second["sourceFiles"].keys()
    )
    result = {
        "matched": matched,
        "before": before,
        "after": after,
        "same_source": first["scopeSha256"] == second["scopeSha256"]
        if first and second
        else None,
    }
    for key in ("lines", "branches"):
        left = first["totals"][key] if first else None
        right = second["totals"][key] if second else None
        points = None
        if matched and left["percent"] is not None and right["percent"] is not None:
            points = round(right["percent"] - left["percent"], 2)
        result[key] = {"before": left, "after": right, "percentage_points": points}
    return result


def compare(a, b):
    require(a["tag"] != b["tag"], "Select different release versions.")
    compatible = a["environment"] is not None and a["environment"] == b["environment"]
    metrics = {}
    for key in METRICS:
        row = difference(a["metrics"].get(key), b["metrics"].get(key))
        if not compatible and key not in ("bytes", "gzipBytes"):
            row["delta"] = None
        metrics[key] = row

    def identity(item):
        return {
            k: v
            for k, v in item.items()
            if k
            in (
                "tag",
                "source",
                "summary_sha256",
                "html_sha256",
                "manifest_sha256",
                "performance_sha256",
                "coverage_sha256",
                "environment",
            )
        }

    cases = {key: members(a["ids"][key], b["ids"][key]) for key in a["ids"]}
    # Only attribute identities present in the verified membership changes.
    guide = {
        side: len(guide_cases(item["tag"]).intersection(cases["pytest"][side]))
        for side, item in [("added", b), ("retired", a)]
    }
    return {
        "schema": "ri-comparison-1",
        "before": identity(a),
        "after": identity(b),
        "coverage": coverage_change(a["coverage"], b["coverage"]),
        "checks": {
            name: difference(a[name], b[name])
            for name in ("passed", "dashboard", "portable")
        },
        "stages": members(a["stages"], b["stages"]),
        "cases": cases,
        "release_guide_ids": guide,
        "metrics": metrics,
        "same_lab_profile": compatible,
    }


def number_text(value):
    return "unavailable" if value is None else f"{value:,}"


def delta(value):
    return "—" if value is None else f"{value:+,}" if value else "0"


def coverage_table(data, heading):
    def cell(value):
        if value is None:
            return "unavailable"
        pct = value["percent"]
        label = f"{pct:.2f}%" if pct is not None else "undefined"
        return f"{value['covered']:,} / {value['executable']:,} ({label})"

    rows = [
        "",
        "## Python coverage · selected modules",
        "",
        "A separate local experiment measures `assurance/intake` and `assurance/rollout` with `tests/test_intake.py` and `tests/test_rollout*.py`. The results apply only to these modules. The experiment ran independently of GitHub Actions.",
        "",
        *heading,
    ]
    for key in ("lines", "branches"):
        values = data[key]
        points = values["percentage_points"]
        change = "—" if points is None else f"{points:+.2f} pp" if points else "0.00 pp"
        rows.append(
            f"| {key.capitalize()} | {cell(values['before'])} | {cell(values['after'])} | {change} |"
        )
    if data["matched"]:
        before = data["before"]
        rows += [
            "",
            f"Both runs used coverage.py {before['version']} and the same {before['testsPassed']:,} tests. Changes are percentage points (pp).",
        ]
        if data["same_source"]:
            rows += [
                "",
                "The measured source files have identical contents in both releases.",
            ]
    else:
        rows += [
            "",
            "Coverage change unavailable. A measurement is missing or its scope, tests or instrumentation differs.",
        ]
    return rows


def markdown(report=None):
    if report is None:
        report = compare(baseline(), candidate())
    left, right = report["before"], report["after"]
    old, new = left["tag"], right["tag"]
    heading = [f"| Measure | {old} | {new} | Change |", "| --- | ---: | ---: | ---: |"]

    def row(label, data):
        return f"| {label} | {number_text(data['before'])} | {number_text(data['after'])} | {delta(data['delta'])} |"

    lines = [
        f"# Release comparison · {old} → {new}",
        "",
        f"**{old}** · {left['source']}  →  **{new}** · {right['source']}",
        "",
        "## What ran",
        "",
        *heading,
        row("Passing executions", report["checks"]["passed"]),
        row("Verification stages", report["stages"]),
        row("Dashboard accessibility views", report["checks"]["dashboard"]),
        row("Offline accessibility views", report["checks"]["portable"]),
        "",
        "These are full-run counts. Quick tests overlap and are excluded.",
        "",
        "| Test inventory | Before | After | Added | Retired |",
        "| --- | ---: | ---: | ---: | ---: |",
    ]
    for key, cases in report["cases"].items():
        label = {"pytest": "Python", "api": "Playwright API", "webkit": "WebKit"}.get(
            key, key.capitalize()
        )
        lines.append(
            f"| {label} | {cases['before']:,} | {cases['after']:,} | {len(cases['added'])} | {len(cases['retired'])} |"
        )
    lines.extend(
        [
            "",
            "An ID appearing or disappearing can reflect a renamed or reparameterized test. The JSON report lists every changed anonymous ID by suite and browser.",
        ]
    )
    guide = report["release_guide_ids"]
    if guide["added"] or guide["retired"]:
        lines += [
            "",
            f"Versioned release instructions account for {guide['added']} added and {guide['retired']} retired Python IDs. These checks reject stale commands, links and version strings.",
        ]
    for label in ("added", "retired"):
        lines.append(
            f"\nStages {label} · " + (", ".join(report["stages"][label]) or "none")
        )
    lines.extend(coverage_table(report["coverage"], heading))
    if any(item["tag"] == V15 and item["coverage_sha256"] for item in (left, right)):
        lines += [
            "",
            "The v15.0.0 coverage measurement was made retrospectively on the published source ZIP.",
        ]
    lines.extend(["", "## Offline demo", "", *heading])
    for key, label in METRICS.items():
        lines.append(row(label, report["metrics"][key]))
    lines += [
        "",
        "The lab measures five loads and 36 interactions in Chromium. Timing and heap changes appear only for matching browser versions, platforms and viewports. These observations cannot predict production latency.",
    ]
    if report["same_lab_profile"]:
        lab = left["environment"]
        viewport = lab["viewport"]
        lines += [
            "",
            f"Shared profile · Chromium {lab['browser']} · {lab['platform']} · {viewport['width']} × {viewport['height']}",
        ]
    else:
        lines += [
            "",
            "**Timing comparison unavailable.** A lab report is missing or the recorded profiles differ.",
        ]
    lines += ["", "## Evidence", ""]
    for item in (left, right):
        lines.extend(
            [
                f"- {item['tag']} HTML SHA-256 · `{item['html_sha256']}`",
                f"- {item['tag']} verification SHA-256 · `{item['summary_sha256']}`",
            ]
        )
        if item["performance_sha256"]:
            lines.append(
                f"- {item['tag']} performance SHA-256 · `{item['performance_sha256']}`"
            )
        if item["coverage_sha256"]:
            lines.append(
                f"- {item['tag']} coverage SHA-256 · `{item['coverage_sha256']}`"
            )
    if any(r["tag"] == V15 for r in (left, right)):
        lines += [
            "",
            "The v15.0.0 lab report was retained separately and matches the published HTML digest.",
        ]
    lines += [
        "",
        "These checks establish consistency of local files. They cannot authenticate a publisher or confirm deployment.",
    ]
    return "\n".join(lines) + "\n"


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--published",
        nargs=2,
        type=Path,
        metavar=("BEFORE", "AFTER"),
        help="Compare two local release download directories",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Include anonymous case changes and lab identities",
    )
    args = parser.parse_args(argv)
    try:
        report = (
            compare(*(assets(d) for d in args.published))
            if args.published
            else compare(baseline(), candidate())
        )
        print(
            records.canonical(report).decode() if args.json else markdown(report),
            end="",
        )
    except (
        ValueError,
        KeyError,
        TypeError,
        OSError,
        RecursionError,
        BadZipFile,
        RuntimeError,
    ):
        parser.exit(
            1,
            "Comparison failed. Check the manifests, full-run inventories and measurement records.\n",
        )


if __name__ == "__main__":
    main()
