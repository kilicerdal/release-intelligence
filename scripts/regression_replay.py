"""Reproduce three Git and JUnit experiments with only Python, a JDK, Git and Maven.

This file becomes replay.py in the portable ZIP. The separate decision engine runs
only from the full project. The tested Java files never enter the host checkout.
"""

import argparse
import hashlib
import json
import os
import runpy
import subprocess
import tempfile
from datetime import date
from pathlib import Path
from typing import NamedTuple
from xml.etree import ElementTree as ET

from assurance.intake.junit import MAX_XML, parse


class Scenario(NamedTuple):
    key: str
    package: str
    name: str
    method: str
    line: int
    expected: int | bool
    wrong: int | bool
    message: str
    prefix: str
    report: str

    @property
    def identity(self):
        return f"{self.package}.{self.name}Test::{self.method}"

    @property
    def source(self):
        return f"src/main/java/{self.package}/{self.name}.java"

    @property
    def test(self):
        return f"src/test/java/{self.package}/{self.name}Test.java"

    @property
    def inputs(self):
        return (
            "contract.json",
            "policy.json",
            "pom.xml",
            f"{self.name}Test.java",
            *(
                f"{label}/{self.name}.java"
                for label in ("baseline", "candidate", "repair")
            ),
            *(("CalendarProbe.java",) if self.key == "LOAN-14" else ()),
        )


LOAN = Scenario(
    "LOAN-14",
    "library",
    "Loan",
    "dueDayIsInclusive",
    7,
    False,
    True,
    "LOAN-14 accepts the due date",
    "",
    "regression.json",
)
REBATE = Scenario(
    "REBATE-7",
    "rewards",
    "Rebate",
    "roundHalfUp",
    8,
    11,
    10,
    "REBATE-7 rounds half a cent up",
    "rebate/",
    "rebate.json",
)
SCENARIOS = (LOAN, REBATE)
SOURCE = LOAN.source
IDENTITY = LOAN.identity
ORDER = ("baseline", "candidate", "control", "regression", "repair")
REVIEWED = ("candidate", "regression", "repair")
DAYS = {
    "2028-06-14": "Ordinary day",
    "2028-04-30": "Month end",
    "2028-12-31": "Year end",
    "2028-02-29": "Leap day",
}
EVIDENCE = {
    "replay.py",
    "README.md",
    "LICENSE",
    "strength.py",
    "strength/LoanSweep.java",
    "strength/RebateSweep.java",
    "strength/strength.json",
    "parcel.py",
    "parcel/parcel.json",
    "parcel/requirements.json",
    "parcel/pom.xml",
    "parcel/Postage.java",
    "parcel/PostageTest.java",
}
for scenario in SCENARIOS:
    EVIDENCE.add(scenario.report)
    EVIDENCE.update(
        scenario.prefix + name
        for name in (
            *scenario.inputs,
            f"generated/{scenario.name}Test.java",
            "candidate.diff",
            "generated.diff",
            "repair.diff",
            *(f"{row}/junit.xml" for row in ORDER),
            *(
                f"{row}/{file}.json"
                for row in REVIEWED
                for file in ("diagnostic", "packet")
            ),
        )
    )


def require(value, message):
    if not value:
        raise ValueError(message)


def sha(blob):
    return hashlib.sha256(blob).hexdigest()


def generated(contract, missing, case=LOAN):
    """Select a reviewed boundary from an explicit rule, never the program output."""
    require(
        missing == [case.identity] and contract["test"] == case.identity,
        "Unexpected gap",
    )
    require(contract["requirement"] == case.key, "Unexpected contract")
    if case == LOAN:
        due = date.fromisoformat(contract["due"])
        last = date.fromisoformat(contract["lastOnTime"])
        require(due == last, "The written rule requires an inclusive due date")
        setup = (
            f"LocalDate onTime = LocalDate.of({last.year}, {last.month}, {last.day});\n"
            "        Loan tested = new Loan(onTime);\n"
            "        boolean actual = tested.overdue(onTime);"
        )
        assertion = "assertFalse(actual"
    else:
        cents, rate = contract["purchaseCents"], contract["percent"]
        require(
            type(cents) is int
            and type(rate) is int
            and (cents, rate, contract["rounding"]) == (105, 10, "HALF_UP"),
            "Expected the half-cent rebate contract",
        )
        # Integer arithmetic, independent of Java's decimal implementation.
        whole, fraction = divmod(cents * rate, 100)
        require(fraction == 50 and whole % 2 == 0, "Expected an even half-cent tie")
        expected = whole + (fraction >= 50)
        require(expected == case.expected, "Unexpected rebate expectation")
        setup = f"int actual = Rebate.cents({cents});"
        assertion = f"assertEquals({expected}, actual"
    return (
        f"    @Test void {case.method}() {{\n"
        f"        {setup}\n"
        '        System.out.println("RI_OBSERVED=" + actual);\n'
        f'        {assertion}, "{case.message}");\n'
        "    }\n"
    )


def extend(original, method, case=LOAN):
    require(
        original.endswith(b"}\n") and case.method.encode() not in original,
        "Expected the incomplete test suite",
    )
    return original[:-2] + b"\n" + method.encode() + b"}\n"


def environment(env):
    clean = {
        k: v for k, v in env.items() if not k.startswith("GIT_") and k != "MAVEN_ARGS"
    }
    return dict(
        clean,
        GIT_CONFIG_GLOBAL=os.devnull,
        GIT_CONFIG_NOSYSTEM="1",
        GIT_AUTHOR_DATE="2025-01-01T00:00:00Z",
        GIT_COMMITTER_DATE="2025-01-01T00:00:00Z",
        GIT_ALLOW_PROTOCOL="",
        GIT_TERMINAL_PROMPT="0",
    )


def git(work, env, *args):
    return subprocess.run(
        [
            "git",
            "-c",
            "core.hooksPath=" + os.devnull,
            "-c",
            "user.name=Library fixture",
            "-c",
            "user.email=fixture@example.invalid",
            "-c",
            "core.autocrlf=false",
            *args,
        ],
        env=env,
        cwd=work,
        capture_output=True,
        check=True,
        timeout=20,
    ).stdout


def commit(work, env, label, files, case):
    if label == "baseline":
        git(work, env, "init", "-q", "--template=", "--object-format=sha1")
        for path in ("pom.xml", case.test):
            target = work / path
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(files[target.name])
        (work / case.source).parent.mkdir(parents=True, exist_ok=True)
    (work / case.source).write_bytes(files[f"{label}/{case.name}.java"])
    git(work, env, "add", "--", "pom.xml", "src")
    git(work, env, "commit", "-q", "-m", label)
    return git(work, env, "rev-parse", "HEAD").decode().strip()


def observation(node, outcome):
    """Allowlist a single observed scalar, discarding machine properties and logs."""
    logs = node.findall("system-out")
    require(
        len(logs) == 1
        and (logs[0].text or "").strip() == "RI_OBSERVED=" + json.dumps(outcome),
        "Observed value missing or inconsistent with JUnit",
    )
    return json.loads(logs[0].text.strip().removeprefix("RI_OBSERVED="))


def read_assertion(node, case, failed):
    outcome = case.wrong if failed else case.expected
    actual = observation(node, outcome)
    if failed:
        failure = node.find("failure")
        require(
            failure is not None
            and failure.get("type") == "org.opentest4j.AssertionFailedError"
            and failure.get("message")
            == f"{case.message} ==> expected: <{json.dumps(case.expected)}> but was: <{json.dumps(outcome)}>",
            "Unexpected assertion failure",
        )
    return {"test": case.identity, "expected": case.expected, "actual": actual}


def raw_report(xml, code):
    """Apply the importer's checks before narrowing to a single Surefire suite."""
    suite, tests = parse(xml.decode("utf-8"))
    count = list(tests.values()).count("failure")
    counts = {"tests": len(tests), "failures": count, "errors": 0, "skipped": 0}
    require(
        suite.tag == "testsuite"
        and all(suite.get(k) == str(v) for k, v in counts.items())
        and code == int(count > 0),
        "Unexpected Maven outcome",
    )
    return suite, dict(sorted(tests.items())), code


def maven_report(tree, env, offline, repo):
    """Only accept one fresh Surefire report."""
    require(not (tree / "target").exists(), "Build directory reused")
    result = subprocess.run(
        [
            "mvn",
            "-B",
            "-ntp",
            *(["-o"] if offline else []),
            *([f"-Dmaven.repo.local={repo}"] if repo else []),
            "test",
        ],
        env=env,
        check=False,
        cwd=tree,
        timeout=150,
        capture_output=True,
    )
    reports = list((tree / "target/surefire-reports").glob("TEST-*.xml"))
    require(
        len(reports) == 1,
        "No unique fresh JUnit report. Check JDK, Maven and cached dependencies.",
    )
    with reports[0].open("rb") as report:
        return raw_report(report.read(MAX_XML + 1), result.returncode)


def compile_run(tree, env, offline, repo, case=LOAN):
    """The only allowed failure is the pinned assertion."""
    suite, tests, code = maven_report(tree, env, offline, repo)
    assertion = None
    for item in suite.findall("testcase"):
        key = item.attrib["classname"] + "::" + item.attrib["name"]
        if key == case.identity:
            assertion = read_assertion(item, case, tests[key] == "failure")
        else:
            require(tests[key] == "passed", "Unexpected JUnit outcome")
    return tests, code, assertion


def sanitized(case, tests, assertion):
    """Export only identities, outcomes and the verified comparison on a failure."""
    suite = ET.Element("testsuite", name=case.package, tests=str(len(tests)))
    for key, outcome in tests.items():
        group, name = key.split("::")
        row = ET.SubElement(suite, "testcase", classname=group, name=name)
        if outcome == "failure":
            ET.SubElement(
                row,
                "failure",
                expected=json.dumps(assertion["expected"]),
                actual=json.dumps(assertion["actual"]),
            )
    return ET.tostring(suite, encoding="unicode")


def calendar(tree, files, env, revision):
    """Exercise the production class compiled by Maven at three offsets per date."""
    probe = tree / "CalendarProbe.java"
    probe.write_bytes(files[probe.name])
    lines = subprocess.run(
        ["java", "-cp", "target/classes", probe.name, *DAYS],
        cwd=tree,
        env=env,
        check=True,
        capture_output=True,
        text=True,
        timeout=45,
    ).stdout.splitlines()
    late = revision == "candidate"
    require(
        lines == [f"{day} false {json.dumps(late)} true" for day in DAYS],
        "Unexpected result before, on or after the due date",
    )
    return [line.split()[2] == "true" for line in lines]


def run(files, env, offline=False, repo=None, review=None, case=LOAN, observe=None):
    env = environment(env)
    rule = json.loads(files["contract.json"])
    policy = json.loads(files["policy.json"])["requirements"][0]
    require(
        rule["requirement"] == policy["key"] == case.key
        and rule["test"] == case.identity
        and rule["test"] in policy["tests"]
        and policy["paths"] == [case.source],
        "Rule does not match the map",
    )
    rows, revisions = [], {}
    dates = (
        [{"date": day, "kind": kind} for day, kind in DAYS.items()]
        if case == LOAN
        else []
    )
    method = None
    with tempfile.TemporaryDirectory(prefix="java-case-") as tmp:
        work = Path(tmp) / "repo"
        work.mkdir()
        for label in ORDER:
            revision = {"control": "baseline", "regression": "candidate"}.get(
                label, label
            )
            if revision not in revisions:
                revisions[revision] = commit(work, env, revision, files, case)
            head, base = revisions[revision], revisions["baseline"]
            if label in REVIEWED:
                changes = git(work, env, "diff", "--name-only", base, head, "--")
                require(
                    changes.decode().splitlines() == [case.source],
                    "Unexpected Git paths",
                )
            # The control uses the original commit plus the same test as the next two builds.
            tree = Path(tmp) / label
            for name in (case.source, case.test, "pom.xml"):
                target = tree / name
                target.parent.mkdir(parents=True, exist_ok=True)
                data = git(work, env, "show", head + ":" + name)
                if name == case.test and method:
                    data = extend(data, method, case)
                target.write_bytes(data)
            tests, code, assertion = compile_run(tree, env, offline, repo, case)
            missing = sorted(set(policy["tests"]) - set(tests))
            require(
                missing == ([case.identity] if method is None else [])
                and not set(tests) - set(policy["tests"]),
                "Unexpected JUnit inventory",
            )
            boundary = tests.get(case.identity, "missing")
            require(
                code == int(label == "regression")
                and (not code or boundary == "failure"),
                "The same boundary test must fail only on the defect",
            )
            if dates and method:
                values = calendar(tree, files, env, revision)
                for row, value in zip(dates, values, strict=True):
                    row[revision] = value
            row = {
                "id": label,
                "revision": head,
                "testSourceSha256": sha((tree / case.test).read_bytes()),
                "statement": (tree / case.source)
                .read_text()
                .splitlines()[case.line - 1]
                .strip(),
                "mavenExit": code,
                "tests": tests,
                "boundary": boundary,
                "assertion": assertion,
                "passed": len(tests) - code,
                "failed": code,
            }
            if review and label in REVIEWED:
                xml = sanitized(case, tests, assertion)
                row.update(review(work, env, base, head, xml, label, case, files))
            if method and observe:
                observe(revision, tree, row, method, env, offline, repo)
            rows.append(row)
            if label == "candidate":
                if review:
                    require(
                        row["decision"] == "BLOCK"
                        and row["gateExit"] == 1
                        and len(row["diagnostic"]["findings"]) == 1
                        and row["diagnostic"]["findings"][0]["tests"] == missing,
                        "Decision engine did not identify the absent check",
                    )
                method = generated(rule, missing, case)
    require(
        len({r["testSourceSha256"] for r in rows[2:]}) == 1, "Generated suite drift"
    )
    return rows, method, dates


def verify_files(root):
    lines = (root / "SHA256SUMS").read_text().splitlines()
    require(len(lines) == len(EVIDENCE), "Incomplete investigation manifest")
    for index, expected in enumerate(sorted(EVIDENCE)):
        digest, name = lines[index].split("  ", 1)
        require(name == expected, "Unexpected investigation file")
        path = root / name
        require(
            path.resolve() == path
            and path.is_file()
            and sha(path.read_bytes()) == digest,
            f"File mismatch · {name}",
        )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--offline", action="store_true")
    parser.add_argument("--maven-repo", type=Path, help="Path to a Maven cache")
    args = parser.parse_args()
    root = Path(__file__).resolve().parent
    verify_files(root)
    # Load only the checked helper paths. No site packages or changes to sys.path.
    strength = runpy.run_path(str(root / "strength.py"))
    parcel = runpy.run_path(str(root / "parcel.py"))
    repo = args.maven_repo.resolve() if args.maven_repo else None
    experiments = {}
    for case in SCENARIOS:
        experiments[case] = strength["Experiment"](case)
        tracked = json.loads((root / case.report).read_bytes())
        source = root / case.prefix
        files = {name: (source / name).read_bytes() for name in case.inputs}
        runs, method, dates = run(
            files,
            os.environ,
            args.offline,
            repo,
            case=case,
            observe=experiments[case],
        )
        require(
            sha(method.encode()) == tracked["generatedSha256"]
            and method == tracked["generated"]
            and extend(files[f"{case.name}Test.java"], method, case)
            == (source / f"generated/{case.name}Test.java").read_bytes(),
            "Different generated test",
        )
        require(
            dates == tracked["dates"] and len(runs) == len(tracked["runs"]),
            "Different dates or build count",
        )
        for row, saved in zip(runs, tracked["runs"], strict=True):
            require(
                json.dumps(row, sort_keys=True)
                == json.dumps({k: saved[k] for k in row}, sort_keys=True),
                "Recorded and observed results differ",
            )
            require(
                (source / row["id"] / "junit.xml").read_text()
                == sanitized(case, row["tests"], row["assertion"]),
                "Sanitized XML differs from the run",
            )
            print(
                f"{case.key} · {row['id']} · Maven {row['mavenExit']} · {row['passed']} passed · boundary {row['boundary']}"
            )
    study = strength["checked"](experiments)
    for key, proof in study["cases"].items():
        counts = proof["sweep"]
        print(
            f"{key} · weak {proof['weak']['classification']} · strong {proof['strong']['classification']} · {counts['observations']:,} inputs per revision · {counts['candidate']:,} mismatches on the candidate"
        )
        if "halfDown" in counts:
            print(f"Half-down control · {counts['halfDown']:,} mismatches")
    parcel["verify"](args.offline, repo, os.environ)
    print(
        "Reproduced 30 isolated Maven builds across three projects. The release CLI runs separately."
    )


if __name__ == "__main__":
    main()
