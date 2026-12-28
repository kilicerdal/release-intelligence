"""Local decisions, Git impact review and offline editor annotations."""

import argparse
import json
import os
import re
import subprocess
import tempfile
from pathlib import Path

from ..field.packet import MAX_RESULTS, ProjectPacket
from ..intake.evidence import MAX_CASES, Packet, assess, decode
from . import GRAPH, VERSIONS, paths, replay
from .policy import decision, enforcement_code
from .selection import measure


def changes(base, head):
    from ..field.project import git, revision

    a, b = revision(base), revision(head)
    options = [
        "--no-ext-diff",
        "--no-textconv",
        "--no-renames",
        "--no-color",
        "--ignore-submodules=none",
    ]
    paths = git("diff", *options, "--name-only", "-z", a, b, "--").split("\0")[:-1]
    if not 0 < len(paths) <= 200:
        raise ValueError("Expected 1–200 changed paths")
    lines = {}
    for path in paths:
        diff = git("diff", *options, "-U0", a, b, "--", ":(literal)" + path)
        match = re.search(r"^@@ .*?\+(\d+)", diff, re.MULTILINE)
        lines[path] = max(int(match[1]), 1) if match else 1
    return a, b, lines


def diagnostics(states, title, requirement, path, line, severity):
    """Keep each actionable state with its own test IDs, including in large reports."""
    labels = {
        "missing": ("missing test", "missing tests"),
        "failure": ("failed assertion", "failed assertions"),
        "skipped": ("skipped test", "skipped tests"),
        "error": ("execution error", "execution errors"),
    }
    for outcome, nouns in labels.items():
        tests = [case for case, state in states.items() if state == outcome]
        for start in range(0, len(tests), MAX_CASES):
            group = tests[start : start + MAX_CASES]
            count = len(group)
            yield {
                "path": path,
                "line": line,
                "severity": severity,
                "message": f"{title} · {count} {nouns[count != 1]}",
                "requirement": requirement,
                "tests": group,
            }


def impact(packet, lines):
    data = assess(
        packet,
        max_cases=MAX_RESULTS if isinstance(packet, ProjectPacket) else MAX_CASES,
    )
    findings = []
    for path in packet.changed:
        rows = [r for r in data["rows"] if path in r["affected"]]
        if not rows:
            findings.append(
                {
                    "path": path,
                    "line": lines.get(path, 1),
                    "severity": "error",
                    "message": "Changed file has no requirement mapping",
                    "requirement": "UNMAPPED",
                    "tests": [],
                }
            )
        for row in rows:
            findings.extend(
                diagnostics(
                    row["states"],
                    row["title"],
                    row["key"],
                    path,
                    lines.get(path, 1),
                    "warning" if row["status"] == "Risk" else "error",
                )
            )
    assigned = {test for row in data["rows"] for test in row["states"]}
    outside = {
        test: data["tests"][test]
        for test in sorted(data["tests"])
        if test not in assigned
    }
    # Failures outside the active map have no attributable source location.
    findings.extend(
        diagnostics(
            outside, "Outside the active map", "UNASSIGNED", None, None, "error"
        )
    )
    return {
        "revision": packet.revision,
        "decision": decision(bool(data["hard"]), bool(data["risks"]), simulated=False),
        "evidence": "Imported JUnit, execution identity unverified",
        "findings": findings,
        "blockers": data["hard"],
        "mapDigest": data["mapDigest"],
        "reportDigest": data["reportDigest"],
    }


def review(args):
    if (args.base is None) != (args.head is None) or args.base == "" or args.head == "":
        raise ValueError("Supply both --base and --head")
    if args.packet:
        size = args.packet.stat().st_size
        if size > 6_000_000:
            raise ValueError("Packet too large")
        data = decode(args.packet.read_text())
        if isinstance(data, dict) and "schema" in data:
            packet = ProjectPacket.model_validate(data)
        else:
            if size > 1_500_000:
                raise ValueError("Packet too large")
            packet = Packet.model_validate(data)
        lines = {}
        if args.head:
            base, head, lines = changes(args.base, args.head)
            if isinstance(packet, ProjectPacket):
                packet.comparison.verify_git(base, head, lines, packet.changed)
            else:
                if packet.revision != head:
                    raise ValueError("Packet revision does not match the resolved head")
                packet = Packet.model_validate(
                    {**packet.model_dump(), "changed": list(lines)}
                )
        result = impact(packet, lines)
        if isinstance(packet, ProjectPacket):
            result["comparison"] = {
                **packet.comparison.model_dump(),
                "changed": packet.changed,
                "checkedAgainstGit": bool(args.head),
            }
        return result
    if (args.base, args.head) not in [
        (None, None),
        ("main", "candidate"),
        ("main", "repair"),
    ]:
        raise ValueError("For Git revisions, supply --packet with mapped evidence")
    version = args.head or "candidate"
    data = replay(version)
    incidents = data["incidents"]
    cap_only = all(i["centDelta"] and "referenceCorrect" not in i for i in incidents)
    source = Path(__file__).with_name("__init__.py")
    line = next(
        i
        for i, s in enumerate(source.read_text().splitlines(), 1)
        if 'if version == "candidate" and order.concurrent' in s
    )
    return {
        "revision": version,
        "evidence": "10,000 synthetic orders checked against an independent refund contract",
        "decision": decision(bool(incidents), review=False, simulated=True),
        "findings": [
            {
                "path": "assurance/rollout/__init__.py",
                "line": line,
                "severity": "error",
                "requirement": "PAYMENT-482",
                "message": f"{len(incidents)} orders exceeded their refund caps. Recheck remaining funds at write time."
                if cap_only
                else f"{len(incidents)} orders failed the refund contract. Compare both builds against the expected responses and ordered credits.",
                "tests": ["conservation", "concurrent"]
                if cap_only
                else ["serial", "concurrent"],
            }
        ]
        if incidents
        else [],
        "firstDivergence": data["firstDivergence"],
        "excess_cents": data["rollbackRemaining"],
        "shortfall_cents": sum(i.get("shortfallCents") or 0 for i in incidents),
        "unpriced_orders": sum(i.get("shortfallCents", 0) is None for i in incidents),
        "reference_failures": sum(
            not i.get("referenceCorrect", True) for i in incidents
        ),
        "release_failures": sum(not i.get("releaseCorrect", False) for i in incidents),
    }


def local_write(name, content):
    directory = Path(".local")
    if directory.is_symlink():
        raise ValueError("Use a regular .local directory")
    directory.mkdir(exist_ok=True, mode=0o700)
    with tempfile.NamedTemporaryFile(
        mode="wb" if isinstance(content, bytes) else "w", dir=directory, delete=False
    ) as file:
        file.write(content)
    target = directory / name
    os.replace(file.name, target)
    return str(target)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    cmd = parser.add_subparsers(dest="mode", required=True)
    doctor = cmd.add_parser("doctor", help="Inspect local verification prerequisites")
    for flag in ("--json", "--check", "--full", "--isolated"):
        doctor.add_argument(flag, action="store_true")
    onboard_cmd = cmd.add_parser(
        "onboard", help="Prepare a local project for the graphical investigation wizard"
    )
    onboard_cmd.add_argument("--name", required=True, metavar="OWNER/PROJECT")
    onboard_cmd.add_argument(
        "--ref",
        action="append",
        required=True,
        help="Local ref. Repeat two to six times.",
    )
    onboard_cmd.add_argument(
        "--junit", nargs=2, action="append", default=[], metavar=("REF", "XML")
    )
    onboard_cmd.add_argument(
        "--include-patch",
        action="store_true",
        help="Include source differences in the private file",
    )
    for name in ("analyze", "annotate"):
        tool = cmd.add_parser(
            name, help="Review a synthetic comparison or a mapped JUnit packet"
        )
        tool.add_argument("--base")
        tool.add_argument("--head")
        tool.add_argument("--packet", type=Path)
        tool.add_argument(
            "--enforce",
            action="store_true",
            help="Exit 1 for a block, 2 for invalid input and 3 for review or unverified execution",
        )
    cmd.add_parser(
        "metrics", help="Measure the synthetic releases and qualify regression tests"
    )
    for name in ("investigate", "reproduce"):
        tool = cmd.add_parser(name)
        tool.add_argument(
            "target", choices=("PAYMENT-482", "FAILURE-104", "refund-race")
        )
    cmd.add_parser("verify").add_argument(
        "--repair", choices=["PAYMENT-482"], required=True
    )
    cmd.add_parser("explain").add_argument(
        "--decision", choices=["BLOCK"], required=True
    )
    shadow = cmd.add_parser("shadow")
    shadow.add_argument("--select", default="receipt,individual,serial")
    shadow.add_argument("--version", choices=VERSIONS, default="candidate")
    cmd.add_parser("promote").add_argument(
        "--case", type=int, choices=range(1, 9), default=1
    )
    args = parser.parse_args(argv)
    try:
        match args.mode:
            case "doctor":
                from scripts.doctor import main as diagnose

                flags = [
                    "--" + name
                    for name in ("json", "check", "full", "isolated")
                    if getattr(args, name)
                ]
                raise SystemExit(diagnose(flags))
            case "onboard":
                from ..field.project import onboard

                result = onboard(args)
            case "analyze" | "annotate":
                result = review(args)
                if args.enforce:
                    result["exitCode"] = enforcement_code(result["decision"])
                if args.mode == "annotate":
                    body = json.dumps(result, indent=2, ensure_ascii=False) + "\n"
                    if len(body.encode()) > 2_000_000:
                        raise ValueError(
                            "Editor report exceeds 2 MB. Use analyze to retain every finding."
                        )
                    result["output"] = local_write("ri-review.json", body)
            case "metrics":
                from .qualification import metrics

                result = metrics()
            case "shadow":
                result = measure(args.select.split(","), args.version)
            case "promote":
                from .qualification import validate_regression

                source, validation = validate_regression(args.case)
                result = {
                    "validation": validation,
                    "output": local_write(f"test_refund_{args.case}.py", source),
                }
            case "explain":
                candidate = replay()
                if not candidate["incidents"]:
                    raise ValueError("No candidate block to explain")
                result = {
                    "rule": "Every receipt and ordered credit must match the refund contract. Total credits must stay within the original payment.",
                    "evidence": candidate["incidents"][0],
                    "paths": paths(GRAPH, "checkout", {"ledger"}),
                }
            case _:
                from .. import forensics

                check = next(
                    c
                    for c in forensics.report()["payments"]
                    if c["id"] == "refund-race"
                )
                if args.mode == "verify":
                    from .qualification import reproduced_race

                    candidate = replay()
                    repair = replay("repair")
                    if not (
                        check["detected"]
                        and check["repaired"]
                        and reproduced_race(candidate["incidents"])
                        and not repair["incidents"]
                    ):
                        raise ValueError("Repair verification failed")
                    result = {
                        "status": "Reproduced and repaired",
                        "control": check,
                        "paired": repair["waves"][-1],
                    }
                else:
                    result = check
                    if args.mode == "reproduce":
                        result = {
                            **check,
                            "output": local_write(
                                "ri-replay.zip",
                                forensics.bundle(),
                            ),
                        }
        print(json.dumps(result, indent=2, ensure_ascii=False))
        if getattr(args, "enforce", False) and result["exitCode"]:
            raise SystemExit(result["exitCode"])
    except (ValueError, OSError, subprocess.SubprocessError) as exc:
        parser.error(
            "Unable to read Git comparison"
            if isinstance(exc, subprocess.SubprocessError)
            else str(exc)
        )


if __name__ == "__main__":
    main()
