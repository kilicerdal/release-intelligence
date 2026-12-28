"""Reproduce one synthetic parcel-tariff investigation from real Git and Maven runs."""

import argparse
import json
import re
import tempfile
from pathlib import Path

if __package__:
    from scripts import regression_replay as replay

    DATA = Path(__file__).resolve().parents[1] / "evaluation/v14/java"
else:
    # Invoked by replay.py only after the portable manifest has been checked.
    import __main__ as replay

    DATA = Path(__file__).resolve().parent / "parcel"

require, sha = replay.require, replay.sha
REPORT = DATA / "parcel.json"
INPUTS = ("pom.xml", "Postage.java", "PostageTest.java", "requirements.json")
PROGRAM = "src/main/java/parcel/Postage.java"
TEST = "src/test/java/parcel/PostageTest.java"
RULE = "requirements.json"
PATHS = ("pom.xml", PROGRAM, TEST, RULE)
# Each row is a real commit. The second field selects its parent, including branches.
PLAN = (
    ("original", None, "old", "old", "old"),
    ("changed", "original", "new", "old", "old"),
    ("expectation", "original", "old", "new", "proposal"),
    ("masked", "changed", "new", "new", "proposal"),
    ("weak", "changed", "new", "weak", "old"),
    ("circular", "changed", "new", "circular", "old"),
    ("missing", "weak", "new", "missing", "old"),
    ("restored", "missing", "new", "old", "old"),
    ("wide", "restored", "wide", "old", "old"),
    ("extra", "wide", "wide", "extra", "old"),
    ("repair", "extra", "repair", "extra", "old"),
    ("renamed", "repair", "repair", "renamed", "old"),
    ("split", "renamed", "repair", "split", "old"),
    ("merged", "split", "repair", "merged", "old"),
)


def load():
    return {name: (DATA / name).read_bytes() for name in INPUTS}


def substitute(text, before, after):
    require(text.count(before) == 1, "Unexpected template")
    return text.replace(before, after)


def sources(files):
    """Generate controlled edits from reviewed templates, without running user input."""
    baseline = files["Postage.java"].decode()
    programs = {
        name: substitute(baseline, "grams <= 500", condition)
        for name, condition in {
            "old": "grams <= 500",
            "new": "grams < 500",
            "wide": "grams <= 501",
            "repair": "grams < 501",
        }.items()
    }
    original = files["PostageTest.java"].decode()
    expanded = substitute(original, '"502,800"', '"501,800", "502,800"')
    head, methods = expanded.split("    @ParameterizedTest")
    method = "    @ParameterizedTest" + methods.removesuffix("}\n")
    light = substitute(method, ', "501,800", "502,800"', "")
    heavy = substitute(method, '"499,500", "500,500", ', "")
    tests = {
        "old": original,
        "new": substitute(original, '"500,500"', '"500,800"'),
        "weak": substitute(original, "        assertEquals(expected, actual);\n", ""),
        "circular": substitute(
            original,
            "int expected) {",
            "int listed) {\n        int expected = Postage.cents(grams);",
        ),
        "missing": substitute(original, '"500,500", ', ""),
        "extra": expanded,
        "renamed": substitute(expanded, "void postage(", "void chargeByWeight("),
        "split": head
        + substitute(light, "void postage(", "void lightBand(")
        + "\n"
        + substitute(heavy, "void postage(", "void heavyBand(")
        + "}\n",
        "merged": substitute(expanded, "void postage(", "void parcelBands("),
    }
    return programs, tests


def inspection(source):
    """Recognize just the fixture's parameter and assertion shapes. Abstain otherwise."""
    pairs = {}
    pattern = r"@CsvSource\(\{([^{}]+)\}\)\s+void (\w+)\(int grams, int (\w+)\)\s*\{([^{}]+)\}"
    for args, method, parameter, body in re.findall(pattern, source):
        calls = dict(re.findall(r"int (\w+)\s*=\s*([^;]+);", body))
        assertion = re.findall(r"assertEquals\((\w+), (\w+)\);", body)
        mode = "unknown"
        if "assert" not in body:
            mode = "removed"
        elif len(assertion) == 1:
            left, right = assertion[0]
            if left in calls and calls[left] == calls.get(right):
                mode = "circular"
            elif left == parameter and calls.get(right) == "Postage.cents(grams)":
                mode = "independent"
        for index, pair in enumerate(json.loads("[" + args + "]"), 1):
            grams, expected = map(int, pair.split(","))
            require(grams not in pairs, "Repeated parcel input")
            pairs[grams] = (method, index, expected, mode)
    require(
        pairs and len({v[3] for v in pairs.values()}) == 1,
        "Unknown or mixed parcel tests",
    )
    return pairs


def observations(suite, tests, source):
    """Bind the semantic input as well as the JUnit display index to the source."""
    specs = inspection(source)
    rows = {}
    for node in suite.findall("testcase"):
        logs = node.findall("system-out")
        require(len(logs) == 1, "Missing parcel observation")
        match = re.fullmatch(
            r"RI_WEIGHT=(\d{1,4}),(\d{1,4}),(\d{1,4})", (logs[0].text or "").strip()
        )
        require(match is not None, "Unexpected parcel observation")
        grams, expected, actual = map(int, match.groups())
        require(grams in specs and grams not in rows, "Unexpected parcel input")
        method, index, listed, mode = specs[grams]
        key = node.get("classname") + "::" + node.get("name")
        require(
            key == f"parcel.PostageTest::{method}(int, int)[{index}]",
            "Unexpected parcel test identity",
        )
        require(
            mode != "unknown"
            and expected == (actual if mode == "circular" else listed),
            "Unexpected expectation source",
        )
        fail = mode != "removed" and expected != actual
        require(
            tests[key] == ("failure" if fail else "passed"),
            "Inconsistent parcel result",
        )
        if fail:
            failure = node.find("failure")
            require(
                failure.get("type") == "org.opentest4j.AssertionFailedError"
                and failure.get("message")
                == f"expected: <{expected}> but was: <{actual}>",
                "Unexpected parcel failure",
            )
        rows[grams] = {
            "grams": grams,
            "expected": expected,
            "actual": actual,
            "outcome": tests[key],
            "test": key,
        }
    require(rows.keys() == specs.keys(), "Incomplete parcel parameter inventory")
    return [rows[n] for n in sorted(rows)], next(iter(specs.values()))[3]


def price(rule, grams):
    require(type(grams) is int and 1 <= grams <= 1000, "Outside the parcel study")
    return rule["lightCents"] if grams <= rule["throughGrams"] else rule["heavyCents"]


def assess(build, rule, required):
    """Only recorded observations inform the decision. Do not infer untested results."""
    rows = build["rows"]
    missing = sorted(set(required) - {r["grams"] for r in rows})
    failed = [r["grams"] for r in rows if r["outcome"] != "passed"]
    deviations = [r["grams"] for r in rows if r["actual"] != price(rule, r["grams"])]
    moved = [r["grams"] for r in rows if r["expected"] != price(rule, r["grams"])]
    reasons = []
    if build["assertion"] != "independent":
        reasons.append("Passing results cannot establish assertion effectiveness.")
    if missing:
        reasons.append("Required parameter absent.")
    if moved:
        reasons.append("Test expectation differs from the approved rule.")
    if deviations:
        reasons.append("Observed price violates the approved rule.")
    if failed:
        reasons.append("An executed check failed.")
    return {
        "decision": "BLOCK" if reasons else "REVIEW",
        "reasons": reasons,
        "missing": missing,
        "failed": failed,
        "deviations": deviations,
        "expectationChanges": moved,
    }


def build_all(files, env, offline, repo):
    programs, tests = sources(files)
    rules = json.loads(files[RULE])
    history = {}
    with tempfile.TemporaryDirectory(prefix="ri-parcel-") as tmp:
        work = Path(tmp) / "history"
        work.mkdir()

        def git(*args):
            return replay.git(work, env, *args)

        git("init", "-q", "--template=", "--object-format=sha1")
        for label, parent, program, suite, policy in PLAN:
            if parent:
                git("checkout", "-q", "--detach", history[parent]["revision"])
            source = tests[suite]
            content = (
                files["pom.xml"],
                programs[program].encode(),
                source.encode(),
                (json.dumps(rules[policy], sort_keys=True) + "\n").encode(),
            )
            for path, body in zip(PATHS, content, strict=True):
                dest = work / path
                dest.parent.mkdir(parents=True, exist_ok=True)
                dest.write_bytes(body)
            git("add", "--", *PATHS)
            git("commit", "-q", "-m", label)
            revision = git("rev-parse", "HEAD").decode().strip()
            tree = Path(tmp) / label
            for path in PATHS:
                target = tree / path
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(git("show", revision + ":" + path))
            before = history[parent]["revision"] if parent else None
            changed = (
                git("diff", "--name-only", before, revision, "--").decode().splitlines()
                if parent
                else sorted(PATHS)
            )
            report, inventory, code = replay.maven_report(tree, env, offline, repo)
            rows, mode = observations(report, inventory, source)
            current = {
                "revision": revision,
                "parent": parent,
                "changed": changed,
                "program": program,
                "suite": suite,
                "policy": policy,
                "programSha256": sha(content[1]),
                "testSha256": sha(content[2]),
                "assertion": mode,
                "rows": rows,
                "mavenExit": code,
                "passed": sum(r["outcome"] == "passed" for r in rows),
            }
            current["review"] = assess(current, rules["old"], [499, 500, 502])
            history[label] = current
            print(
                f"PARCEL-3 · {label} · {current['passed']}/{len(rows)} passed · {current['review']['decision']}",
                flush=True,
            )
    return history


def evidence_by_weight(build):
    return {row["grams"]: row for row in build["rows"]}


def cross(builds):
    """An expected-value edit can conceal a real disagreement with prior tests."""
    old, change, edited, both = (
        builds[k] for k in ("original", "changed", "expectation", "masked")
    )
    for field, pair in (
        ("programSha256", (old, edited)),
        ("programSha256", (change, both)),
        ("testSha256", (old, change)),
        ("testSha256", (edited, both)),
    ):
        require(pair[0][field] == pair[1][field], "Cross-build inputs were changed")
    require(
        old["testSha256"] != both["testSha256"]
        and old["programSha256"] != both["programSha256"],
        "Expected both axes to change",
    )
    a, b, c, d = map(evidence_by_weight, (old, change, edited, both))
    require(
        a.keys() == b.keys() == c.keys() == d.keys(),
        "Different parameters in crossed builds",
    )
    changes = []
    for g in sorted(a):
        if a[g]["expected"] != d[g]["expected"]:
            masked = (
                a[g]["outcome"] == d[g]["outcome"] == "passed"
                and b[g]["outcome"] == c[g]["outcome"] == "failure"
            )
            changes.append(
                {
                    "grams": g,
                    "previous": a[g]["expected"],
                    "current": d[g]["expected"],
                    "masked": masked,
                }
            )
    return changes


def compare_rule(previous, current, build):
    """Classify a specific revision under an explicit requirement scenario."""
    changed = any(
        previous[k] != current[k] for k in ("throughGrams", "lightCents", "heavyCents")
    )
    approved = current["approved"] is True
    effective = current if approved else previous
    assessment = assess(build, effective, [499, 500, 502])
    if changed and not approved:
        outcome = "Unapproved change"
        assessment["decision"] = "BLOCK"
        assessment["reasons"].append(
            "Keep the previous tariff until a reviewer approves the proposal."
        )
    elif assessment["deviations"]:
        outcome = "Accidental change"
    elif assessment["expectationChanges"]:
        outcome = "Outdated test"
    elif changed:
        outcome = "Intentional change"
    else:
        outcome = "Unchanged rule"
    return {
        **assessment,
        "classification": outcome,
        "activeThrough": effective["throughGrams"],
    }


def lineage(previous, current):
    """Compare parameter obligations, independently of the Java method that owns each."""

    def by_method(build):
        return sorted({row["test"].split("(")[0] for row in build["rows"]})

    before, after = by_method(previous), by_method(current)
    a, b = map(evidence_by_weight, (previous, current))
    shared = a.keys() & b.keys()
    changed = sorted(g for g in shared if a[g]["expected"] != b[g]["expected"])
    equivalent = (
        a.keys() == b.keys()
        and not changed
        and previous["assertion"] == current["assertion"] == "independent"
    )
    if not equivalent or before == after:
        relation = "edited"
    elif len(before) > len(after):
        relation = "merge"
    elif len(before) < len(after):
        relation = "split"
    elif len(before) == 1:
        relation = "possible rename"
    else:
        relation = "ambiguous"
    return {
        "before": before,
        "after": after,
        "kind": relation,
        "retained": sorted(shared),
        "missing": sorted(a.keys() - b.keys()),
        "added": sorted(b.keys() - a.keys()),
        "expectationChanges": changed,
        "obligationsPreserved": equivalent,
    }


def mapping(change, confirmation=None):
    """Confirmation is local to a comparison and never changes a project policy."""
    require(
        change["kind"] == "possible rename" and change["obligationsPreserved"],
        "No eligible rename",
    )
    old, new = change["before"][0], change["after"][0]
    require(
        confirmation is None or confirmation == new,
        "Confirmation must identify the proposed method",
    )
    return {
        "mapped": old if confirmation is None else new,
        "proposed": new,
        "status": "CONFIRM RENAME" if confirmation is None else "CONFIRMED FOR REVIEW",
    }


def maintenance(contract, current):
    retired = contract["retired"]
    methods = {r["test"].split("::")[1].split("(")[0] for r in current["rows"]}
    if (
        retired["status"] == "retired"
        and retired["replacement"] == contract["id"]
        and retired["method"] not in methods
    ):
        return {
            "status": "MAINTENANCE REVIEW",
            **{k: retired[k] for k in ("id", "method", "replacement", "reason")},
        }
    return None


def analyze(files, builds):
    rules = json.loads(files[RULE])
    deltas = {}
    for label, current, run in (
        ("accidental", "old", "changed"),
        ("unapproved", "proposal", "masked"),
        ("intentional", "approvedChange", "masked"),
        ("outdated", "approvedChange", "changed"),
    ):
        deltas[label] = dict(
            rule=current,
            build=run,
            **compare_rule(rules["old"], rules[current], builds[run]),
        )
    transitions = {
        label: lineage(builds[build["parent"]], build)
        for label, build in builds.items()
        if build["parent"]
    }
    wide, extra = builds["wide"], builds["extra"]
    require(wide["programSha256"] == extra["programSha256"], "Repair source changed")
    previous, expanded = map(evidence_by_weight, (wide, extra))
    fields = ("grams", "actual", "expected", "outcome")
    require(
        all(
            all(expanded[g][k] == row[k] for k in fields) for g, row in previous.items()
        ),
        "Existing control changed",
    )
    additional = sorted(expanded.keys() - previous.keys())
    require(
        len(additional) == 1 and wide["mavenExit"] == 0 and extra["mavenExit"] == 1,
        "Expected one revealing parameter",
    )
    programs, suites = sources(files)
    return {
        "format": "ri-parcel-1",
        "inputs": {name: sha(body) for name, body in files.items()},
        "rules": rules,
        "programs": programs,
        "suites": suites,
        "builds": builds,
        "cross": cross(builds),
        "additional": expanded[additional[0]],
        "ruleReview": deltas,
        "lineage": transitions,
        "rename": mapping(transitions["renamed"]),
        "maintenance": maintenance(rules, builds["merged"]),
    }


def encode(value):
    return (
        json.dumps(value, indent=2, sort_keys=True, ensure_ascii=False) + "\n"
    ).encode()


def verify(offline, repo, env):
    files = load()
    builds = build_all(files, replay.environment(env), offline, repo)
    proof = analyze(files, builds)
    require(encode(proof) == encode(checked()), "Fresh parcel evidence differs")
    return proof


RECORD_SHA256 = "c7f2ac52c1abe11617d7eb7350f33be305df056d19b8e750f49355cd8f4d2dde"


def checked():
    raw = REPORT.read_bytes()
    require(sha(raw) == RECORD_SHA256, "Parcel evidence changed")
    saved = json.loads(raw)
    require(
        raw == encode(analyze(load(), saved["builds"])),
        "Parcel inputs or assessments changed",
    )
    return saved


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_mutually_exclusive_group(required=True)
    modes.add_argument(
        "--verify",
        action="store_true",
        help="Recreate all parcel commits and Maven executions",
    )
    modes.add_argument(
        "--check",
        action="store_true",
        help="Recalculate the assessment from saved runs",
    )
    modes.add_argument("--review", choices=[row[0] for row in PLAN])
    parser.add_argument("--offline", action="store_true")
    parser.add_argument(
        "--confirm-rename",
        metavar="CLASS::METHOD",
        help="Confirm one proposed method for this comparison only",
    )
    args = parser.parse_args()
    if args.confirm_rename is not None and args.review != "renamed":
        parser.error("Use --review renamed with --confirm-rename")
    if args.verify:
        from assurance.interop.build import TOOLS, java_environment

        verify(args.offline, TOOLS / "m2", java_environment())
    else:
        proof = checked()
        if args.review:
            result = dict(proof["builds"][args.review])
            if args.review == "renamed":
                try:
                    result["mapping"] = mapping(
                        proof["lineage"][args.review], args.confirm_rename
                    )
                except ValueError as exc:
                    parser.error(str(exc))
            if args.review == "masked":
                result["expectationChanges"] = proof["cross"]
            if args.review == "merged":
                result["maintenance"] = proof["maintenance"]
            print(json.dumps(result, indent=2, sort_keys=True))
            return
    print(
        f"PARCEL-3 · {len(PLAN)} builds checked · inspect the expected value change before approval"
    )


if __name__ == "__main__":
    main()
