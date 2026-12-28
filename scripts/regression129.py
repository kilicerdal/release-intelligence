"""Reproduce LOAN-14, REBATE-7 and PARCEL-3 from Git, JUnit and recorded reviews."""

import argparse
import difflib
import io
import json
import subprocess
import zipfile
from pathlib import Path

from assurance.intake.evidence import Packet, decode
from assurance.interop.build import TOOLS, java_environment
from scripts import library, parcel14
from scripts import regression_replay as replay
from scripts import regression_strength as strength
from scripts.regression_replay import require, sha

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "evaluation/v12.9"
CURRENT = ROOT / "evaluation/v12.11"
REPORT = CURRENT / replay.LOAN.report


def inputs(case=replay.LOAN):
    if case == replay.REBATE:
        return {
            name: (CURRENT / case.prefix / name).read_bytes() for name in case.inputs
        }
    return {
        name: path.read_bytes()
        for name, path in {
            "CalendarProbe.java": CURRENT / "CalendarProbe.java",
            "contract.json": DATA / "contract.json",
            "LoanTest.java": DATA / "LoanTest.java",
            "policy.json": library.EXAMPLE / "policy.json",
            "pom.xml": library.EXAMPLE / "pom.xml",
            "baseline/Loan.java": library.EXAMPLE / "versions/baseline.java.txt",
            "candidate/Loan.java": library.EXAMPLE / "versions/defective.java.txt",
            "repair/Loan.java": library.EXAMPLE / library.SOURCE,
        }.items()
    }


def encoded(obj):
    return (
        json.dumps(obj, indent=2, sort_keys=True, ensure_ascii=False) + "\n"
    ).encode()


def review(work, env, base, head, xml, label, case, files):
    packet = Packet.model_validate(
        {
            "policy": decode(files["policy.json"].decode()),
            "changed": [case.source],
            "report": xml,
            "revision": head,
        }
    )
    path = work / (label + ".json")
    path.write_text(packet.model_dump_json(indent=2))
    command = subprocess.run(
        [
            "sh",
            str(ROOT / "ri"),
            "annotate",
            "--packet",
            str(path),
            "--base",
            base,
            "--head",
            head,
            "--enforce",
        ],
        check=False,
        cwd=work,
        env=env,
        timeout=20,
        capture_output=True,
        text=True,
    )
    result = decode(command.stdout)
    diagnostic = decode((work / ".local/ri-review.json").read_text())
    require(
        diagnostic == {k: v for k, v in result.items() if k != "output"}
        and result["revision"] == head
        and result["exitCode"] == command.returncode,
        "CLI result does not match the evidence",
    )
    return {
        "decision": result["decision"],
        "gateExit": command.returncode,
        "diagnostic": diagnostic,
        "packet": packet.model_dump(),
    }


def execute(offline, case=replay.LOAN, observe=None):
    files = inputs(case)
    rows, method, dates = replay.run(
        files, java_environment(), offline, TOOLS / "m2", review, case, observe
    )
    for row in rows:
        if row["id"] not in replay.REVIEWED:
            row.update(
                decision="BASELINE" if row["id"] == "baseline" else "CONTROL",
                gateExit=None,
            )
    require(
        [r["gateExit"] for r in rows] == [None, 1, None, 1, 3],
        "Unexpected release decision",
    )
    rule = decode(files["contract.json"].decode())
    policy = decode(files["policy.json"].decode())["requirements"][0]
    return {
        "format": "ri-regression-2",
        "requirement": rule["requirement"],
        "rule": policy["title"],
        "test": rule["test"],
        "path": case.source,
        "line": case.line,
        "generated": method,
        "generatedSha256": sha(method.encode()),
        "inputs": {key: sha(body) for key, body in files.items()},
        "runs": rows,
        "dates": dates,
        **(
            {"due": rule["due"]}
            if case == replay.LOAN
            else {"purchaseCents": rule["purchaseCents"]}
        ),
    }


# Bind the source and method to both original observations independently of a rebuild.
RECORD_SHA256 = {
    replay.LOAN: "adbad977661bbb140c3dd86a3746343487c9b67c03c8b04570470807f1004e70",
    replay.REBATE: "bc05ef09f6a94258b8fd0e95633fa1da779568d30d45101d836f27e420c712fe",
}


def checked(files, case=replay.LOAN):
    """No Git, Maven, network, or temporary files in the download handler."""
    path = REPORT if case == replay.LOAN else CURRENT / case.report
    raw = path.read_bytes()
    require(sha(raw) == RECORD_SHA256[case], "Recorded investigation changed")
    receipt = json.loads(raw)
    require(
        receipt["inputs"] == {k: sha(v) for k, v in files.items()},
        "Investigation inputs changed",
    )
    method = replay.generated(json.loads(files["contract.json"]), [case.identity], case)
    require(
        method == receipt["generated"]
        and sha(method.encode()) == receipt["generatedSha256"],
        "Generated test changed",
    )
    original = files[f"{case.name}Test.java"]
    require(
        [r["testSourceSha256"] for r in receipt["runs"]]
        == [sha(original)] * 2 + [sha(replay.extend(original, method, case))] * 3,
        "Test suite differs between revisions",
    )
    return receipt


def verify(offline, case=replay.LOAN, observe=None):
    live = execute(offline, case, observe)
    require(
        encoded(live) == encoded(checked(inputs(case), case)),
        "Live regression does not match the recorded evidence",
    )
    return live


def patch(files, before, after):
    return b"".join(
        difflib.diff_bytes(
            difflib.unified_diff,
            files[before].splitlines(True),
            files[after].splitlines(True),
            fromfile=before.encode(),
            tofile=after.encode(),
        )
    )


GUIDE = """# Three Java investigations

LOAN-14 governs on-time book returns. REBATE-7 governs 10% rebates on nonnegative purchases. PARCEL-3 examines a 500-gram shipping threshold. Each uses a synthetic project, an explicit rule and a temporary Git history. The first two projects follow the same five stages.

| Stage | Revision | Tests | JUnit outcome | Recorded assessment |
| --- | --- | --- | --- | --- |
| baseline | Original | Initial | 2 passed | Reference only |
| candidate | Changed | Initial | 2 passed | Block for missing evidence |
| control | Original | Expanded | 3 passed | Positive control |
| regression | Changed | Expanded | 2 passed, 1 failed | Block for failed evidence |
| repair | Fixed | Expanded | 3 passed | Mapped checks passed, human review remains |

## Inspect a case

Open regression.json for the loan and rebate.json for the rebate. The loan files are in this folder. The second project has the same layout in rebate/.

1. Read candidate.diff and contract.json. The original tests cover the values immediately before and after the boundary.
2. Compare candidate/diagnostic.json and regression/diagnostic.json. The same rule and change have two distinct findings.
3. Inspect generated.diff. The three expanded builds use the very same generated test source. Compare their testSourceSha256 values and their assertion fields.
4. Inspect regression/junit.xml and repair/junit.xml. The failing test records the expected and observed value. Raw logs, exception text and system properties are excluded.
5. Review repair.diff. The loan rule accepts the due date. The rebate changes half-even rounding to half-up so a purchase of 105 cents earns 11 cents.

The loan case also runs CalendarProbe.java against the Maven-compiled classes at three offsets on four dates in 2028. All three revisions accept the previous day and reject the day after the deadline. Only the changed revision marks each due date overdue. These observations are separate from JUnit.

## Does the assertion matter?

Inspect strength/strength.json. Six additional builds remove exactly one assertion from each expanded test while keeping the test name and observation. The two defects survive those changes. A separate Python expectation checks 1,098 calendar observations and 10,001 rebate amounts on each revision. The additional half-down variant and the half-even candidate disagree at a purchase of 115 cents.

## Did the code and the test move together?

Open parcel/parcel.json and inspect the four crossed builds under builds. At 500 grams the original test expects 500 cents and the new test expects 800 cents. Both diagonal builds pass. Cross the versions and both fail. The requirement change needs review.

Compare wide, extra and repair. A fix that includes 501 grams passes the original three checks. Adding that exact weight reveals the 300-cent undercharge. Also inspect weak, circular and missing for three misleading green builds. The lineage records the rename, split and merge of the parameterized methods.

## Reproduce the evidence

Use Python 3.11+, Git 2.38+, JDK 17+ and Maven 3.9 on macOS or Linux. Extract into a fresh directory and inspect the code before running it. From this directory run both commands.

    shasum -a 256 -c SHA256SUMS
    python3 replay.py

The first build may download public Maven dependencies. An existing Maven cache also supports an offline run.

    python3 replay.py --offline --maven-repo /path/to/cache

The replay compiles 30 fresh Maven builds in temporary directories. Ten reproduce the loan and rebate studies, six repeat the expanded suites without the assertion, and fourteen cover the parcel history. The sweeps and rounding control are independent probes outside JUnit. Deliberate failures are required and checked. No Python dependencies are needed beyond the standard library.

To regenerate the six original release CLI assessments too, run this command from a configured Release Intelligence checkout.

    .venv/bin/python -m scripts.regression129 --verify

The generator supports two reviewed templates. The manifest can detect changes against the supplied checksums. It cannot authenticate the author or authorize a deployment.
"""


def case_files(case):
    files = inputs(case)
    result = checked(files, case)
    test = f"{case.name}Test.java"
    source = f"{case.name}.java"
    files["generated/" + test] = replay.extend(files[test], result["generated"], case)
    files["candidate.diff"] = patch(files, "baseline/" + source, "candidate/" + source)
    files["generated.diff"] = patch(files, test, "generated/" + test)
    files["repair.diff"] = patch(files, "candidate/" + source, "repair/" + source)
    for row in result["runs"]:
        folder = row["id"] + "/"
        xml = replay.sanitized(case, row["tests"], row["assertion"])
        files[folder + "junit.xml"] = xml.encode()
        if row["id"] in replay.REVIEWED:
            require(xml == row["packet"]["report"], "Report differs from CLI evidence")
            for key in ("packet", "diagnostic"):
                files[folder + key + ".json"] = encoded(row[key])
    return {
        case.report: encoded(result),
        **{case.prefix + k: v for k, v in files.items()},
    }


def standalone():
    """Inline the same stdlib validator in the single-file, isolated replay."""
    script = Path(replay.__file__).read_bytes()
    shared = (ROOT / "assurance/intake/junit.py").read_bytes()
    dependency = b"from assurance.intake.junit import MAX_XML, parse"
    require(script.count(dependency) == 1, "Unexpected validation dependency")
    return script.replace(dependency, shared)


def package():
    strength.checked()
    parcel14.checked()
    files = {
        "replay.py": standalone(),
        "strength.py": Path(strength.__file__).read_bytes(),
        "parcel.py": Path(parcel14.__file__).read_bytes(),
        "strength/strength.json": strength.REPORT.read_bytes(),
        "parcel/parcel.json": parcel14.REPORT.read_bytes(),
        **{
            "strength/" + case.name + "Sweep.java": (
                strength.DATA / (case.name + "Sweep.java")
            ).read_bytes()
            for case in replay.SCENARIOS
        },
        **{"parcel/" + name: body for name, body in parcel14.load().items()},
        "README.md": GUIDE.encode(),
        "LICENSE": (ROOT / "LICENSE").read_bytes(),
    }
    for case in replay.SCENARIOS:
        files.update(case_files(case))
    require(set(files) == replay.EVIDENCE, "Incomplete investigation archive")
    files["SHA256SUMS"] = "".join(
        f"{sha(body)}  {path}\n" for path, body in sorted(files.items())
    ).encode()
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w") as z:
        for path, body in sorted(files.items()):
            info = zipfile.ZipInfo(path)
            info.create_system = 3
            info.external_attr = 0o100644 << 16
            z.writestr(info, body)
    return out.getvalue()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_mutually_exclusive_group(required=True)
    modes.add_argument(
        "--verify",
        action="store_true",
        help="Recreate Git commits, build, run tests and compare decisions",
    )
    modes.add_argument(
        "--check",
        action="store_true",
        help="Check the saved evidence and inputs without a build",
    )
    parser.add_argument(
        "--offline", action="store_true", help="Use only cached Maven dependencies"
    )
    parser.add_argument(
        "--out", type=Path, help="Write an investigation ZIP to a new file"
    )
    args = parser.parse_args()
    experiments = {}
    for case in replay.SCENARIOS:
        if args.verify:
            experiments[case] = strength.Experiment(case)
            result = verify(args.offline, case, experiments[case])
            print(
                f"{case.key} · Verified fresh Git revisions, Maven outcomes and CLI decisions"
            )
        else:
            result = checked(inputs(case), case)
            print(f"{case.key} · Saved evidence matches the local inputs")
        for row in result["runs"]:
            print(
                f"{row['id']} · {row['passed']} passed · {row['failed']} failed · boundary {row['boundary']} · {row['decision']}"
            )
    study = strength.checked(experiments if args.verify else None)
    if args.verify:
        for key, proof in study["cases"].items():
            counts = proof["sweep"]
            print(
                f"{key} · weak {proof['weak']['classification']} · strong {proof['strong']['classification']} · "
                f"{counts['candidate']:,}/{counts['observations']:,} candidate mismatches · "
                f"{counts['baseline']} original · {counts['repair']} repair"
            )
            if "halfDown" in counts:
                print(
                    f"Half-down control · {counts['halfDown']:,}/{counts['observations']:,} mismatches"
                )
    else:
        print("Saved mutation and sweep evidence matches the recorded checksums.")
    if args.verify:
        parcel14.verify(args.offline, TOOLS / "m2", java_environment())
    else:
        parcel14.checked()
        print("PARCEL-3 · Saved evidence matches the local inputs")
    if args.out:
        blob = package()
        with args.out.open("xb") as stream:
            stream.write(blob)
        print(f"{sha(blob)}  {args.out}")


if __name__ == "__main__":
    main()
