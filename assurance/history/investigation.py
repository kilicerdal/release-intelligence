"""Search real Git objects and confirm a first failing input by re-execution."""

import difflib
import hashlib
import json
import os
import tempfile
import zipfile
from pathlib import Path

from . import gitstore
from .probe import repeat, validate

DEMO = {
    "kind": "refund",
    "path": "rules/refund.json",
    "principal": 10000,
    "first": 6000,
    "second": 4001,
}


def demo(repo):
    def stream():
        for n in range(1, 101):
            revision = f"Revision {n}\n".encode()
            policy = (
                json.dumps(
                    {"revision": n, "graceCents": int(n >= 73), "currency": "USD"},
                    indent=2,
                ).encode()
                + b"\n"
            )
            yield ("main", n - 1, {DEMO["path"]: policy, "notes.txt": revision})

    gitstore.build(repo, stream())
    return investigate(repo, "main~99", "main", DEMO)


def isolate(spec, passing, failing, runner):
    """A line qualifies only if changing it alone flips both observed outcomes."""
    left = passing.splitlines(keepends=True)
    right = failing.splitlines(keepends=True)
    if max(len(left), len(right)) > 1500:
        return []
    changes = []
    for op, i, j, a, b in difflib.SequenceMatcher(
        None, left, right, autojunk=False
    ).get_opcodes():
        if op == "equal":
            continue
        if op == "replace" and j - i == b - a:
            changes.extend(
                (m, m + 1, n, n + 1)
                for m, n in zip(range(i, j), range(a, b), strict=True)
            )
        else:
            changes.append((i, j, a, b))
    if len(changes) > 16:
        return []
    candidates = []
    for i, j, a, b in changes:
        forward = b"".join(left[:i] + right[a:b] + left[j:])
        reverse = b"".join(right[:a] + left[i:j] + right[b:])
        if (
            repeat(spec, forward, runner) != "BLOCK"
            or repeat(spec, reverse, runner) != "PASS"
        ):
            continue
        candidates.append(
            {
                "line": a + 1,
                "lastLine": max(a + 1, b),
                "before": b"".join(left[i:j]).decode(errors="replace").strip(),
                "after": b"".join(right[a:b]).decode(errors="replace").strip(),
            }
        )
    return candidates


def investigate(repo, good, bad, spec, runner=None):
    """Bounded bisection on the first-parent chain, followed by full prefix validation."""
    validate(spec)
    if bool(runner) != (spec["kind"] == "python"):
        raise ValueError("Only a Python probe requires an explicit runner")
    ids = gitstore.history(repo, good, bad)
    inputs = gitstore.snapshots(repo, ids, spec["path"])
    steps = []
    observed = {}

    def sample(n):
        status = repeat(spec, inputs[n], runner)
        if n in observed and observed[n] != status:
            status = "UNRESOLVED"
        observed[n] = status
        steps.append({"index": n + 1, "commit": ids[n], "status": status})
        return status

    def unknown(reason, lo, hi):
        return (
            {
                "status": "UNRESOLVED",
                "reason": reason,
                "count": len(ids),
                "path": spec["path"],
                "steps": steps,
                "range": [ids[lo], ids[hi]],
            },
            None,
            None,
        )

    lo, hi = 0, len(ids) - 1
    if sample(lo) != "PASS" or sample(hi) != "BLOCK":
        return unknown(
            "Expected a passing start and the designated failure at the end", lo, hi
        )
    while hi - lo > 1:
        middle = (lo + hi) // 2
        status = sample(middle)
        if status == "UNRESOLVED":
            return unknown("Missing, unstable or unbuildable input", lo, hi)
        if status == "PASS":
            lo = middle
        else:
            hi = middle
    if sample(lo) != "PASS" or sample(hi) != "BLOCK":
        return unknown("Boundary did not repeat", lo, hi)
    # Binary search cannot prove that a previous failure was repaired in the middle.
    # Audit the entire earlier prefix rather than assuming monotonicity.
    for n in range(lo):
        status = repeat(spec, inputs[n], runner)
        if status != "PASS":
            steps.append({"index": n + 1, "commit": ids[n], "status": status})
            return unknown("Earlier prefix is incomplete or non-monotonic", 0, hi)
    passing, failing = inputs[lo], inputs[hi]
    changes = isolate(spec, passing, failing, runner)
    line = (
        changes[0] if len(changes) == 1 else {"line": None, "before": "", "after": ""}
    )
    return (
        {
            "status": "FOUND",
            "count": len(ids),
            "firstBad": ids[hi],
            "parent": ids[lo],
            "culpritIndex": hi + 1,
            "path": spec["path"],
            "steps": steps,
            "prefixChecks": lo,
            "causalChanges": changes,
            **line,
        },
        passing,
        failing,
    )


def pack(outcome, spec, destination, runner=None):
    report, passing, failing = outcome
    if report["status"] != "FOUND":
        raise ValueError("Cannot package an unconfirmed boundary")
    patch = b"".join(
        difflib.diff_bytes(
            difflib.unified_diff,
            passing.splitlines(True),
            failing.splitlines(True),
            fromfile=b"passing.txt",
            tofile=b"failing.txt",
        )
    )
    files = {
        "report.json": (json.dumps(report, indent=2) + "\n").encode(),
        "probe.json": (json.dumps(spec, indent=2) + "\n").encode(),
        "passing.txt": passing,
        "failing.txt": failing,
        "difference.patch": patch,
        "replay.py": Path(__file__).with_name("probe.py").read_bytes(),
        "README.txt": b"Inspect the files first. Run python3 replay.py in the extracted directory. A custom runner needs --trust-runner and is ordinary local Python code. Only review trusted scripts. Digests detect accidental changes, not provenance. This bundle includes exact file contents. Keep it private unless reviewed.\n",
    }
    if runner:
        files["runner.py.txt"] = runner
    sums = {name: hashlib.sha256(data).hexdigest() for name, data in files.items()}
    files["digests.json"] = (json.dumps(sums, indent=2) + "\n").encode()
    destination = Path(destination)
    if destination.suffix != ".zip" or destination.is_symlink():
        raise ValueError("Use a new .zip path")
    destination.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=destination.parent) as scratch:
        temp = Path(scratch) / "bundle.zip"
        with zipfile.ZipFile(temp, "x") as archive:
            for name, content in sorted(files.items()):
                entry = zipfile.ZipInfo(name)
                entry.create_system = 3
                entry.external_attr = 0o100600 << 16
                archive.writestr(entry, content, compress_type=zipfile.ZIP_DEFLATED)
        temp.chmod(0o600)
        os.link(temp, destination)
    return hashlib.sha256(destination.read_bytes()).hexdigest()
