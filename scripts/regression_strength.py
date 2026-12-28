"""Measure assertion sensitivity and bounded input sweeps on actual Java classes."""

import json
import shutil
import subprocess
from datetime import date, timedelta
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

if __package__:
    from scripts import regression_replay as replay

    DATA = Path(__file__).resolve().parents[1] / "evaluation/v13.3"
else:
    # The checked bundle runs this file under isolated Python without project imports.
    import __main__ as replay

    DATA = Path(__file__).resolve().parent / "strength"

require, sha = replay.require, replay.sha
REPORT = DATA / "strength.json"
REVISIONS = ("baseline", "candidate", "repair")
AMOUNTS = (104, 105, 106, 115)


def remove_assertion(method):
    """Remove exactly the final assertion, preserving the test and its observation."""
    lines = method.splitlines(keepends=True)
    checks = [line for line in lines if line.lstrip().startswith("assert")]
    require(
        len(lines) >= 3
        and checks == [lines[-2]]
        and 'System.out.println("RI_OBSERVED=' in lines[-3],
        "Expected a single final assertion after the observation",
    )
    return "".join(lines[:-2] + lines[-1:])


def check_calendar(lines, revision):
    require(len(lines) == 1098, "Incomplete calendar sweep")
    errors = []
    for index, line in enumerate(lines):
        due = date(2028, 1, 1) + timedelta(days=index // 3)
        returned = due + timedelta(days=index % 3 - 1)
        day, actual, observed = line.split()
        require(
            day == due.isoformat()
            and actual == returned.isoformat()
            and observed in ("true", "false"),
            "Unexpected calendar input or observation",
        )
        if (observed == "true") != (returned > due):
            errors.append(index)
    expected = list(range(1, 1098, 3)) if revision == "candidate" else []
    require(errors == expected, "Unexpected calendar errors")
    return len(errors)


def check_rebates(lines, revision):
    require(len(lines) == 10001, "Incomplete rebate sweep")
    errors, examples = [], {}
    for cents, line in enumerate(lines):
        paid, actual = map(int, line.split())
        require(cents == paid, "Unexpected rebate input")
        required = int((Decimal(paid) / 10).quantize(1, rounding=ROUND_HALF_UP))
        if actual != required:
            require(actual == required - 1, "Unexpected amount of underpayment")
            errors.append(paid)
        if cents in AMOUNTS:
            examples[cents] = actual
    expected = {"candidate": range(5, 10001, 20), "halfDown": range(5, 10001, 10)}
    require(errors == list(expected.get(revision, ())), "Unexpected rebate errors")
    return len(errors), examples


def sweep(tree, case, env, *, half_down=False):
    """Probe the same compiled class Maven tested, or an isolated rounding mutant."""
    probe = DATA / f"{case.name}Sweep.java"
    classes = tree / "target/classes"
    if half_down:
        original = (tree / case.source).read_bytes()
        require(original.count(b"RoundingMode.HALF_EVEN") == 1, "Wrong mutant source")
        classes = tree / "half-down"
        classes.mkdir()
        mutant = classes / "Rebate.java"
        mutant.write_bytes(
            original.replace(b"RoundingMode.HALF_EVEN", b"RoundingMode.HALF_DOWN")
        )
        subprocess.run(
            ["javac", "--release", "17", "-d", classes, mutant],
            cwd=tree,
            env=env,
            timeout=30,
            capture_output=True,
            check=True,
        )
    result = subprocess.run(
        ["java", "-cp", classes, probe],
        cwd=tree,
        env=env,
        timeout=45,
        check=True,
        capture_output=True,
        text=True,
    )
    return result.stdout.splitlines()


def weaken(tree, case, method, env, offline, repo):
    """Use fresh output directories with the exact same production source and POM."""
    target = tree.parent / (tree.name + "-weak")
    for path in ("pom.xml", case.source):
        (target / path).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(tree / path, target / path)
    strong = (tree / case.test).read_bytes()
    weak_method = remove_assertion(method)
    require(strong.count(method.encode()) == 1, "Expanded suite changed")
    weak = strong.replace(method.encode(), weak_method.encode())
    (target / case.test).parent.mkdir(parents=True)
    (target / case.test).write_bytes(weak)
    suite, tests, code = replay.maven_report(target, env, offline, repo)
    require(code == 0 and set(tests.values()) == {"passed"}, "Weak suite failed")
    return weak_method, sha(weak), suite, tests, code


def classify(rows):
    require(
        [row["id"] for row in rows] == list(REVISIONS)
        and rows[0]["boundary"] == rows[2]["boundary"] == "passed",
        "Original and repaired code must pass for a useful comparison",
    )
    state = rows[1]["boundary"]
    require(state in ("passed", "failure"), "Ambiguous mutant outcome")
    return "DETECTED" if state == "failure" else "SURVIVED"


class Experiment:
    def __init__(self, case):
        self.case = case
        self.samples = {}
        self.proof = {
            "test": case.identity,
            "sweep": {"observations": 1098 if case == replay.LOAN else 10001},
            "observationsSha256": {},
            "probeSha256": sha((DATA / f"{case.name}Sweep.java").read_bytes()),
        }

    def sample(self, tree, revision, env):
        lines = sweep(tree, self.case, env, half_down=revision == "halfDown")
        if self.case == replay.LOAN:
            count = check_calendar(lines, revision)
        else:
            count, self.samples[revision] = check_rebates(lines, revision)
        self.proof["sweep"][revision] = count
        self.proof["observationsSha256"][revision] = sha(
            ("\n".join(lines) + "\n").encode()
        )

    def __call__(self, revision, tree, row, method, env, offline, repo):
        case = self.case
        self.sample(tree, revision, env)
        if case == replay.REBATE and revision == "candidate":
            self.sample(tree, "halfDown", env)
        weak, digest, suite, tests, code = weaken(
            tree, case, method, env, offline, repo
        )
        require(tests.keys() == row["tests"].keys(), "Weak test inventory changed")
        node = next(
            item
            for item in suite.findall("testcase")
            if item.get("classname") + "::" + item.get("name") == case.identity
        )
        # A printed value establishes the invocation. No assertion checks it in the weak suite.
        strong_value = row["assertion"]["actual"]
        weak_value = replay.observation(node, strong_value)
        for key, source, fingerprint, outcomes, maven_exit, actual in [
            (
                "strong",
                method,
                row["testSourceSha256"],
                row["tests"],
                row["mavenExit"],
                strong_value,
            ),
            ("weak", weak, digest, tests, code, weak_value),
        ]:
            variant = self.proof.setdefault(
                key, {"method": source, "testSourceSha256": fingerprint, "runs": []}
            )
            require(variant["testSourceSha256"] == fingerprint, "Test source drift")
            failures = list(outcomes.values()).count("failure")
            variant["runs"].append(
                {
                    "id": revision,
                    "revision": row["revision"],
                    "boundary": outcomes[case.identity],
                    "mavenExit": maven_exit,
                    "passed": len(outcomes) - failures,
                    "failed": failures,
                    "actual": actual,
                }
            )

    def result(self):
        for key, expected in (("weak", "SURVIVED"), ("strong", "DETECTED")):
            variant = self.proof[key]
            variant["classification"] = classify(variant["runs"])
            require(variant["classification"] == expected, "Unexpected mutation result")
        return self.proof


def report(experiments):
    samples = experiments[replay.REBATE].samples
    return {
        "format": "ri-java-strength-1",
        "cases": {case.key: experiments[case].result() for case in replay.SCENARIOS},
        "rounding": [
            {
                "purchaseCents": cents,
                "halfUp": samples["repair"][cents],
                "halfEven": samples["candidate"][cents],
                "halfDown": samples["halfDown"][cents],
            }
            for cents in AMOUNTS
        ],
    }


RECORD_SHA256 = "1dd8d594add060e9c1bbdb22d026af387540ae9f35113741004333531cd10ed7"


def checked(experiments=None):
    raw = REPORT.read_bytes()
    require(sha(raw) == RECORD_SHA256, "Saved assertion study changed")
    saved = json.loads(raw)
    for case in replay.SCENARIOS:
        require(
            saved["cases"][case.key]["probeSha256"]
            == sha((DATA / f"{case.name}Sweep.java").read_bytes()),
            "Sweep source changed",
        )
    if experiments is not None:
        actual = report(experiments)
        require(
            json.dumps(actual, sort_keys=True) == json.dumps(saved, sort_keys=True),
            "Live assertion study differs from the saved evidence",
        )
    return saved
