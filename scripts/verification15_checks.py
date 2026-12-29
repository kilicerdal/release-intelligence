"""Offline launch checks, independent of the archived pytest inventory."""

import hashlib
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from contextlib import chdir, redirect_stderr
from pathlib import Path
from unittest.mock import patch
from zipfile import ZipFile

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts import check_executions as records
from scripts import ci_diagnostics, scorecard
from scripts import pr_assessment as review
from scripts import review as archive
from scripts.action_wheels import build_wheels, invoke

POLICY = {
    "repo": "example/basket",
    "workflow": ".github/workflows/tests.yml",
    "dependencies": [],
    "requirements": [
        {
            "key": "TAX-1",
            "title": "Apply local tax",
            "severity": "Critical",
            "paths": ["tax.py"],
            "tests": ["basket.Price::tax"],
        }
    ],
}
XML = '<testsuite tests="1"><testcase classname="basket.Price" name="tax"/></testsuite>'


def fixture(
    path,
    policy=POLICY,
    changed="tax.py",
    suite=("basket.Price::tax",),
    *,
    proposal=None,
):
    """Create a detached two-parent object in a temporary repository only."""
    env = {
        "PATH": os.environ.get("PATH", os.defpath),
        "GIT_CONFIG_GLOBAL": os.devnull,
        "GIT_CONFIG_NOSYSTEM": "1",
        "GIT_AUTHOR_NAME": "Fixture",
        "GIT_AUTHOR_EMAIL": "receipt@example.invalid",
        "GIT_COMMITTER_NAME": "Fixture",
        "GIT_COMMITTER_EMAIL": "receipt@example.invalid",
    }

    def git(*args, data=""):
        return subprocess.run(
            ["git", *args],
            input=data,
            text=True,
            cwd=path,
            capture_output=True,
            check=True,
            env=env,
            timeout=10,
        ).stdout.strip()

    git("init", "--quiet", "--template=", "--object-format=sha1")
    blob = git("hash-object", "-w", "--stdin", data=json.dumps(policy))
    entry = f"100644 blob {blob}\tpolicy.json\n"
    ids = git("hash-object", "-w", "--stdin", data=json.dumps(suite))
    entry += f"100644 blob {ids}\tsuite.json\n"
    base = git("commit-tree", git("mktree", data=entry), "-m", "base")
    if proposal is None:
        tree = git("mktree", data=entry + f"100644 blob {blob}\t{changed}\n")
    else:
        files = {"policy.json": policy, "suite.json": suite, **proposal}
        merged = ""
        for name, value in sorted(files.items()):
            obj = git("hash-object", "-w", "--stdin", data=json.dumps(value))
            merged += f"100644 blob {obj}\t{name}\n"
        tree = git("mktree", data=merged)
    head = git("commit-tree", tree, "-p", base, "-m", "proposal")
    tested = git("commit-tree", tree, "-p", base, "-p", head, "-m", "merge")
    (path / ".git/HEAD").write_text(tested + "\n")
    # A substituted working-copy policy must never override the base commit.
    (path / "policy.json").write_text('{"private":"do not publish"}')
    (path / "result.xml").write_text(XML)
    return {
        "RI_BASE": base,
        "RI_HEAD": head,
        "GITHUB_SHA": tested,
        "RI_POLICY": "policy.json",
        "RI_JUNIT": "result.xml",
        "GITHUB_EVENT_NAME": "pull_request",
        "GITHUB_REPOSITORY": policy["repo"],
        "GITHUB_WORKFLOW_REF": policy["repo"]
        + "/"
        + policy["workflow"]
        + "@refs/pull/1/merge",
        "GITHUB_OUTPUT": str(path / "outputs"),
        "GITHUB_STEP_SUMMARY": str(path / "summary"),
        "GITHUB_RUN_ID": "235",
        "GITHUB_RUN_ATTEMPT": "1",
    }


def execute(folder, env):
    return subprocess.run(
        [sys.executable, "-I", str(ROOT / "scripts/action_review.py")],
        cwd=folder,
        env={"PATH": os.environ["PATH"], **env},
        check=False,
        text=True,
        capture_output=True,
        timeout=20,
    )


def prepared(folder, env, outcome="success"):
    from scripts.action_session import prepare

    runner = folder.parent / "runner"
    runner.mkdir(exist_ok=True)
    current = {
        **env,
        "GITHUB_JOB": "mapped-checks",
        "RUNNER_TEMP": str(runner),
        "RI_JUNIT": "",
        "RI_PHASE": "prepare",
        "RI_SUITE": "suite.json",
    }
    output = folder / "preparation"
    with chdir(folder):
        prepare({**current, "GITHUB_OUTPUT": str(output)})
    key, value = output.read_text().splitlines()[-1].split("=", 1)
    if key != "junit":
        raise AssertionError("Missing report path")
    return {
        **current,
        "RI_PHASE": "review",
        "RI_JUNIT": value,
        "RI_RUNNER_OUTCOME": outcome,
    }


def workflow(name):
    return yaml.safe_load((ROOT / ".github/workflows" / (name + ".yml")).read_text())[
        "jobs"
    ]


def run_action(step, root, case, xml):
    """Execute the checked-in Bash step as a fresh consumer with no index access."""
    consumer = root / ("sample " + case)
    consumer.mkdir()
    policy = json.loads(json.dumps(POLICY))
    if case == "skip":
        policy["requirements"][0]["severity"] = "Advisory"
    env = fixture(consumer, policy)
    runner = root / ("runner " + case)
    runner.mkdir()
    report = root / (case + ".json")
    env.update(GITHUB_JOB="mapped-checks", RI_JUNIT="", RI_SUITE="suite.json")
    prep = consumer / "prepare"
    setup = invoke(
        step,
        root,
        consumer,
        runner,
        {**env, "RI_PHASE": "prepare", "GITHUB_OUTPUT": str(prep)},
        report,
    )
    setup.check_returncode()
    env.update(
        RI_JUNIT=prep.read_text().strip().removeprefix("junit="),
        RI_PHASE="review",
        RI_RUNNER_OUTCOME="failure" if case == "fail" else "success",
    )
    Path(env["RI_JUNIT"]).write_text(xml)
    return invoke(step, root, consumer, runner, env, report), env, runner, report


class InventoryChecks(unittest.TestCase):
    def setUp(self):
        folder = ROOT / "examples/consumer"
        self.policy = json.loads((folder / "policy.json").read_bytes())
        self.tests = json.loads((folder / "suite.json").read_bytes())
        self.new = "basket.Price::zero"
        self.plan = {
            "operation": "add",
            "test": self.new,
            "source": "checks.py",
            "reason": "private change justification",
            "requirement": "TAX-1",
        }
        self.planned = {"tests": self.tests, "plan": self.plan}
        self.target = self.tests + [self.new]
        updated = json.loads(json.dumps(self.policy))
        updated["requirements"][0]["tests"] = self.target
        self.change = {
            "checks.py": "source",
            "suite.json": self.target,
            "policy.json": updated,
        }

    def evaluate(self, base, proposal, ids, *, valid=True, error=None):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp).resolve() / "checkout"
            folder.mkdir()
            env = prepared(
                folder, fixture(folder, self.policy, suite=base, proposal=proposal)
            )
            cases = "".join(
                f'<testcase classname="{name.split("::")[0]}" name="{name.split("::")[1]}"/>'
                for name in ids
            )
            Path(env["RI_JUNIT"]).write_text(
                f'<testsuite tests="{len(ids)}">{cases}</testsuite>'
            )
            result = execute(folder, env)
            output = Path(env["GITHUB_OUTPUT"])
            summary = Path(env["GITHUB_STEP_SUMMARY"])
            self.assertNotIn("private", result.stdout + result.stderr)
            self.assertFalse(Path(env["RI_JUNIT"]).exists())
            if not valid:
                self.assertNotEqual(result.returncode, 0)
                self.assertFalse(output.exists() or summary.exists())
                if error:
                    self.assertIn(error, result.stderr)
                return
            self.assertNotIn("private", output.read_text() + summary.read_text())
            values = dict(
                line.split("=", 1) for line in output.read_text().splitlines()
            )
            self.assertEqual(
                result.returncode, int(values["decision"] != "MAPPED CHECKS PASSED")
            )
            return values

    def test_inactive_rule_must_also_be_in_the_trusted_inventory(self):
        inactive = "private.Shipping::rate"
        self.policy["requirements"].append(
            {
                "key": "SHIP-1",
                "title": "Shipping rate",
                "severity": "Critical",
                "paths": ["shipping.py"],
                "tests": [inactive],
            }
        )
        change = {"basket.py": "ordinary edit"}
        for base, proposal in [
            (self.tests, change),
            (self.planned, change),
            (self.tests, {"suite.json": [*self.tests, inactive]}),
        ]:
            with self.subTest(base=base, proposal=proposal):
                self.evaluate(
                    base,
                    proposal,
                    self.tests,
                    valid=False,
                    error="Base inventory omits a mapped test",
                )
        # A complete inventory can include extra runner checks outside the map.
        repaired = [*self.tests, inactive, "other.Utility::unit"]
        self.assertEqual(
            self.evaluate(repaired, change, repaired)["decision"],
            "MAPPED CHECKS PASSED",
        )
        self.assertEqual(
            self.evaluate(repaired, change, self.tests)["decision"], "BLOCK"
        )

    def test_proposal_cannot_approve_its_own_inventory(self):
        for proposal in [
            self.change,
            {**self.change, "suite.json": self.planned},
            {"suite.json": {"tests": self.target, "plan": self.plan}},
            {"suite.json": self.planned, "basket.py": "mixed change"},
            {"policy.json": self.change["policy.json"]},
        ]:
            with self.subTest(proposal=proposal):
                self.evaluate(self.tests, proposal, self.target, valid=False)
        for edits in [{"suite.json": self.planned}, {"checks.py": "early"}]:
            base = self.tests if "suite.json" in edits else self.planned
            result = self.evaluate(base, edits, self.target)
            self.assertEqual(result["decision"], "BLOCK")
            self.assertEqual(result["unexpected"], "1")

    def test_exact_approved_ids_required_on_application(self):
        for ids in [
            self.tests,
            self.tests + ["basket.Price::other"],
            self.target + ["basket.Price::extra"],
        ]:
            with self.subTest(ids=ids):
                result = self.evaluate(self.planned, self.change, ids)
                self.assertEqual(result["decision"], "BLOCK")
                self.assertEqual(result["report"], "incomplete")
                self.assertEqual(result["transition"], "apply-add")

    def test_policy_drift_replay_and_unplanned_files_fail(self):
        drifted = json.loads(json.dumps(self.change))
        drifted["policy.json"]["requirements"][0]["severity"] = "Advisory"
        for edit in [
            drifted,
            {**self.change, "basket.py": "unrelated"},
            {**self.change, "suite.json": self.tests + ["basket.Price::other"]},
            {"policy.json": self.change["policy.json"], "suite.json": self.target},
            {"suite.json": self.target, "checks.py": "source"},
            {
                "suite.json": {
                    **self.planned,
                    "plan": {**self.plan, "reason": "changed"},
                }
            },
        ]:
            with self.subTest(edit=edit):
                self.evaluate(self.planned, edit, self.target, valid=False)
        # Removing an unused plan in its own PR keeps every previous check.
        cancelled = self.evaluate(self.planned, {"suite.json": self.tests}, self.tests)
        self.assertEqual(cancelled["transition"], "cancel-add")
        self.assertEqual(cancelled["decision"], "MAPPED CHECKS PASSED")
        self.evaluate(self.tests, self.change, self.target, valid=False)
        self.policy = self.change["policy.json"]
        self.evaluate(
            self.target,
            {"suite.json": self.tests, "policy.json": drifted["policy.json"]},
            self.tests,
            valid=False,
        )

    def test_invalid_operations_and_empty_requirements_fail(self):
        from assurance.intake.evidence import Policy
        from scripts.action_suite import Plan

        rule = Policy.model_validate(self.policy)
        rename = {
            **self.plan,
            "operation": "rename",
            "test": self.tests[0],
            "requirement": None,
        }
        for plan in [
            {**self.plan, "operation": "remove"},
            {**self.plan, "test": self.tests[0]},
            {**self.plan, "test": "basket.Price:::zero"},
            {**self.plan, "requirement": "TAX-2"},
            {**self.plan, "reason": "  "},
            {**self.plan, "source": "../checks.py"},
            {**self.plan, "source": "missing.py"},
            {**self.plan, "extra": "unapproved"},
            {**rename, "replacement": self.tests[1]},
            {**rename, "test": self.new, "replacement": "basket.Price::other"},
            {**rename, "operation": "retire", "test": self.new},
        ]:
            with self.subTest(plan=plan), self.assertRaises(ValueError):
                Plan.model_validate(plan).project(rule, self.tests)
        one = Policy.model_validate(POLICY)
        retire = {
            **rename,
            "operation": "retire",
            "test": "basket.Price::tax",
            "source": "tax.py",
        }
        with self.assertRaises(ValueError):
            Plan.model_validate(retire).project(one, ["basket.Price::tax", self.new])


class ReleaseChecks(unittest.TestCase):
    def test_two_phase_consumer(self):
        folder = ROOT / "examples/consumer"
        guide = (folder / "README.md").read_text()
        baseline = "return cents // 10 + int(cents % 10 >= 5)"
        self.assertIn(baseline, (folder / "basket.py").read_text())
        for line in (baseline, "return round(cents / 10)", "return (cents + 5) // 10"):
            self.assertIn(f"`{line}`", guide)
        job = yaml.safe_load((folder / "workflow.yml").read_text())["jobs"][
            "mapped-checks"
        ]
        steps = {step["id"]: step for step in job["steps"] if "id" in step}
        self.assertEqual(list(steps), ["prepare", "tests", "review"])
        self.assertNotIn("continue-on-error", steps["tests"])
        self.assertEqual(steps["prepare"]["uses"], steps["review"]["uses"])
        self.assertEqual(
            steps["tests"]["env"]["JUNIT"], "${{ steps.prepare.outputs.junit }}"
        )
        self.assertEqual(
            steps["review"]["with"]["junit"], steps["tests"]["env"]["JUNIT"]
        )
        self.assertEqual(
            steps["review"]["with"]["runner-outcome"], "${{ steps.tests.outcome }}"
        )
        self.assertIn("!cancelled()", steps["review"]["if"])
        result = subprocess.run(
            [sys.executable, "-I", str(folder / "run.py")],
            check=True,
            timeout=150,
            capture_output=True,
            text=True,
        )
        self.assertEqual(
            result.stdout.splitlines(),
            [
                "defect · runner failure · 2 checks · BLOCK",
                "repair · runner success · 2 checks · MAPPED CHECKS PASSED",
                "plan-add · runner success · 2 checks · MAPPED CHECKS PASSED",
                "apply-add · runner success · 3 checks · MAPPED CHECKS PASSED",
                "plan-rename · runner success · 3 checks · MAPPED CHECKS PASSED",
                "apply-rename · runner success · 3 checks · MAPPED CHECKS PASSED",
                "plan-retire · runner success · 3 checks · MAPPED CHECKS PASSED",
                "apply-retire · runner success · 2 checks · MAPPED CHECKS PASSED",
            ],
        )

    def test_published_example_requires_a_successful_step(self):
        guide = (ROOT / "docs/WORKFLOWS15.md").read_text()
        text = (
            guide.split("### Published v15.0.0 Action", 1)[1]
            .split("```yaml", 1)[1]
            .split("```", 1)[0]
        )
        job = yaml.safe_load(text)["jobs"]["mapped-checks"]
        runner, gate = job["steps"][-2:]
        self.assertEqual(
            gate["uses"],
            "kilicerdal/release-intelligence@6c38f97a14da7ba77254427e521d0b742e02783b",
        )
        self.assertEqual(gate["if"], "success() && steps.tests.outcome == 'success'")
        self.assertEqual(gate["with"]["junit"], "${{ steps.tests.outputs.report }}")
        # Bind the documentation to this fixed recipe. Never execute Markdown.
        recipe = (
            "set -eu\n"
            'report="$(mktemp -d ri-tests-XXXXXXXX)/result.xml"\n'
            'python3 -B checks.py "$report"\n'
            'echo "report=$report" >> "$GITHUB_OUTPUT"\n'
        )
        self.assertEqual(runner["run"], recipe)
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            for name in ["basket.py", "checks.py"]:
                shutil.copyfile(ROOT / "examples/consumer" / name, folder / name)
            output = folder / "step-output"
            for _ in range(2):
                subprocess.run(
                    ["bash", "-eo", "pipefail", "-c", recipe],
                    check=True,
                    cwd=folder,
                    env={"GITHUB_OUTPUT": str(output), "PATH": os.environ["PATH"]},
                    timeout=10,
                )
            paths = [
                folder / line.removeprefix("report=")
                for line in output.read_text().splitlines()
            ]
            self.assertEqual(len(set(paths)), 2)
            self.assertEqual(paths[0].read_bytes(), paths[1].read_bytes())

    def test_isolated_action_wrapper(self):
        action = yaml.safe_load((ROOT / "action.yml").read_text())
        (step,) = action["runs"]["steps"]
        self.assertEqual(step["shell"], "bash")
        public_fields = {
            "runner",
            "report",
            "decision",
            "tested",
            "blockers",
            "policy_sha256",
            "suite_sha256",
            "transition",
            "plan_sha256",
            "report_sha256",
        }
        self.assertEqual(
            {name: data["value"] for name, data in action["outputs"].items()},
            {
                name: "${{ steps." + step["id"] + ".outputs." + name + " }}"
                for name in public_fields | {"junit"}
            },
        )
        self.assertEqual(
            step["env"],
            {
                "RI_PHASE": "${{ inputs.phase }}",
                "RI_RUNNER_OUTCOME": "${{ inputs.runner-outcome }}",
                "RI_SUITE": "${{ inputs.suite }}",
                "RI_POLICY": "${{ inputs.policy }}",
                "RI_JUNIT": "${{ inputs.junit }}",
                "RI_BASE": "${{ github.event.pull_request.base.sha }}",
                "RI_HEAD": "${{ github.event.pull_request.head.sha }}",
            },
        )
        skip = XML.replace("/></testsuite>", "><skipped/></testcase></testsuite>")
        failure = XML.replace(
            "/></testsuite>",
            "><failure>private</failure></testcase></testsuite>",
        )
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            wheelhouse = root / "wheels"
            wheelhouse.mkdir()
            expected = build_wheels(wheelhouse)
            for case, xml, decision in [
                ("pass", XML, "MAPPED CHECKS PASSED"),
                ("fail", failure, "BLOCK"),
                ("skip", skip, "REVIEW"),
                ("malformed", "<testsuite>private", "BLOCK"),
            ]:
                with self.subTest(case=case):
                    result, env, runner, report = run_action(step, root, case, xml)
                    self.assertEqual(list(runner.iterdir()), [])
                    self.assertTrue(report.exists(), result.stderr)
                    installed = json.loads(report.read_text())["install"]
                    self.assertCountEqual(
                        [entry["download_info"]["url"] for entry in installed], expected
                    )
                    self.assertEqual(
                        result.returncode, 0 if case == "pass" else 1, result.stderr
                    )
                    outputs = Path(env["GITHUB_OUTPUT"])
                    summary = Path(env["GITHUB_STEP_SUMMARY"])
                    text = result.stdout + result.stderr
                    values = dict(
                        line.split("=", 1) for line in outputs.read_text().splitlines()
                    )
                    self.assertTrue(
                        (public_fields - {"report_sha256"}).issubset(values)
                    )
                    self.assertEqual(values["decision"], decision)
                    self.assertEqual(values["tested"], env["GITHUB_SHA"])
                    self.assertEqual(values["runner"], env["RI_RUNNER_OUTCOME"])
                    if case == "malformed":
                        self.assertNotIn("report_sha256", values)
                        self.assertEqual(values["report"], "unavailable")
                    else:
                        self.assertEqual(
                            values["report_sha256"],
                            hashlib.sha256(xml.encode()).hexdigest(),
                        )
                        self.assertEqual(values["report"], "complete")
                    self.assertIn(decision, summary.read_text())
                    text += outputs.read_text() + summary.read_text()
                    self.assertNotIn("private", text)
                    self.assertNotIn(str(root), text)

    def test_external_action(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp).resolve() / "checkout"
            folder.mkdir()
            context = fixture(folder)
            env = prepared(folder, context)
            Path(env["RI_JUNIT"]).write_text(XML)
            # A hostile working copy cannot replace either base input.
            (folder / "suite.json").write_text('["other::id"]')
            for field, value in [
                ("RI_BASE", env["RI_HEAD"]),
                ("RI_HEAD", "a" * 40),
                ("GITHUB_SHA", env["RI_HEAD"]),
                ("GITHUB_EVENT_NAME", "push"),
                ("GITHUB_WORKFLOW_REF", "wrong"),
                ("GITHUB_REPOSITORY", "another/repo"),
                ("GITHUB_RUN_ID", "999"),
                ("GITHUB_JOB", "other-job"),
                ("GITHUB_RUN_ATTEMPT", "2"),
                ("RI_POLICY", "../map.json"),
                ("RI_SUITE", "../ids.json"),
                ("RI_PHASE", "import"),
                ("RI_JUNIT", "../input.xml"),
                ("RI_JUNIT", str(folder / "result.xml")),
            ]:
                with self.subTest(field=field):
                    result = execute(folder, {**env, field: value})
                    self.assertNotEqual(result.returncode, 0)
                    self.assertFalse((folder / "outputs").exists())
            result = execute(folder, env)
            self.assertEqual(result.returncode, 0, result.stderr)
            outputs = dict(
                line.split("=", 1)
                for line in (folder / "outputs").read_text().splitlines()
            )
            self.assertEqual(outputs["decision"], "MAPPED CHECKS PASSED")
            self.assertEqual(outputs["tested"], env["GITHUB_SHA"])
            self.assertEqual(
                outputs["policy_sha256"],
                hashlib.sha256(
                    json.dumps(POLICY, sort_keys=True, separators=(",", ":")).encode()
                ).hexdigest(),
            )
            self.assertEqual(
                outputs["report_sha256"], hashlib.sha256(XML.encode()).hexdigest()
            )
            self.assertNotEqual(execute(folder, env).returncode, 0)
            self.assertFalse(Path(env["RI_JUNIT"]).exists())

    def test_new_attempt_does_not_reuse_a_green_report(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp).resolve() / "checkout"
            folder.mkdir()
            context = fixture(folder)
            stale = prepared(folder, context)
            Path(stale["RI_JUNIT"]).write_text(XML)
            current = prepared(
                folder, {**context, "GITHUB_RUN_ATTEMPT": "2"}, "failure"
            )
            self.assertNotEqual(stale["RI_JUNIT"], current["RI_JUNIT"])
            alternate = {**current, "RI_JUNIT": stale["RI_JUNIT"]}
            self.assertNotEqual(execute(folder, alternate).returncode, 0)
            self.assertFalse((folder / "outputs").exists())
            self.assertNotEqual(execute(folder, current).returncode, 0)
            values = (folder / "outputs").read_text()
            self.assertIn("decision=BLOCK", values)
            self.assertIn("report=unavailable", values)
            self.assertNotIn("MAPPED CHECKS PASSED", values)
            self.assertNotIn("report_sha256", values)
            self.assertEqual((folder / "result.xml").read_text(), XML)
            self.assertEqual(Path(stale["RI_JUNIT"]).read_text(), XML)

    def test_non_successful_step_cannot_pass_with_green_xml(self):
        for outcome in [
            "failure",
            "cancelled",
            "skipped",
            "",
            "success\nrunner=success",
            "unknown",
        ]:
            with self.subTest(outcome=outcome), tempfile.TemporaryDirectory() as tmp:
                folder = Path(tmp).resolve() / "checkout"
                folder.mkdir()
                env = prepared(folder, fixture(folder), outcome)
                Path(env["RI_JUNIT"]).write_text(XML)
                self.assertNotEqual(execute(folder, env).returncode, 0)
                out = folder / "outputs"
                if outcome in {"failure", "cancelled", "skipped"}:
                    values = out.read_text()
                    self.assertIn("decision=BLOCK", values)
                    self.assertIn("runner=" + outcome, values)
                    self.assertIn("report=complete", values)
                else:
                    self.assertFalse(out.exists())
                self.assertNotEqual(
                    execute(folder, {**env, "RI_RUNNER_OUTCOME": "success"}).returncode,
                    0,
                )

    def test_exact_suite_identity_and_file_freshness(self):
        for case in [
            "subset",
            "substitution",
            "oversize",
            "backdated",
            "symlink",
            "hardlink",
            "empty",
            "missing",
        ]:
            with self.subTest(case=case), tempfile.TemporaryDirectory() as tmp:
                folder = Path(tmp).resolve() / "checkout"
                folder.mkdir()
                ids = ["basket.Price::tax"]
                if case == "subset":
                    ids.append("basket.Price::shipping")
                env = prepared(folder, fixture(folder, suite=ids))
                report = Path(env["RI_JUNIT"])
                if case == "symlink":
                    report.symlink_to(folder / "result.xml")
                elif case == "hardlink":
                    os.link(folder / "result.xml", report)
                elif case == "substitution":
                    report.write_text(XML.replace('name="tax"', 'name="shipping"'))
                elif case == "oversize":
                    report.write_text(XML + " " * 256000)
                elif case == "backdated":
                    report.write_text(XML)
                    os.utime(report, (1, 1))
                elif case == "empty":
                    report.touch()
                elif case != "missing":
                    report.write_text(XML)
                result = execute(folder, env)
                self.assertNotEqual(result.returncode, 0)
                values = (folder / "outputs").read_text()
                self.assertIn("decision=BLOCK", values)
                if case in {"subset", "substitution"}:
                    self.assertIn("report=incomplete", values)
                    self.assertIn("absent_from_suite=1", values)
                    self.assertIn(
                        "unexpected=" + str(int(case == "substitution")), values
                    )
                else:
                    self.assertIn("report=unavailable", values)
                self.assertEqual((folder / "result.xml").read_text(), XML)

    def test_blocked_without_leaking_diagnostics(self):
        for name, body, expected in [
            ("missing", XML.replace('name="tax"', 'name="another"'), "BLOCK"),
            ("unmapped", XML, "BLOCK"),
            (
                "failure",
                XML.replace(
                    "/></testsuite>",
                    "><failure>private</failure></testcase></testsuite>",
                ),
                "BLOCK",
            ),
            ("inconsistent", XML.replace('tests="1"', 'tests="2"'), "BLOCK"),
            (
                "risk",
                XML.replace("/></testsuite>", "><skipped/></testcase></testsuite>"),
                "REVIEW",
            ),
            ("dependency", XML, "REVIEW"),
        ]:
            with self.subTest(case=name), tempfile.TemporaryDirectory() as tmp:
                policy = json.loads(json.dumps(POLICY))
                if name == "risk":
                    policy["requirements"][0]["severity"] = "Advisory"
                if name == "dependency":
                    policy["dependencies"] = ["prices@1"]
                folder = Path(tmp).resolve() / "checkout"
                folder.mkdir()
                env = prepared(
                    folder,
                    fixture(
                        folder, policy, "other.py" if name == "unmapped" else "tax.py"
                    ),
                )
                Path(env["RI_JUNIT"]).write_text(body)
                result = execute(folder, env)
                self.assertNotEqual(result.returncode, 0)
                text = result.stdout + result.stderr
                text += (folder / "outputs").read_text() + (
                    folder / "summary"
                ).read_text()
                self.assertIn("decision=" + expected, text)
                self.assertNotIn("private", text)
                self.assertNotIn(tmp, text)

    def test_eight_recorded_proposals_require_new_evidence(self):
        rows = review.replay()
        self.assertEqual(set(rows), set(range(1, 9)))
        for i, row in rows.items():
            self.assertEqual(row["passed"], 2871)
            self.assertEqual(row["unmapped"], 0)
            self.assertEqual(row["decision"], "BLOCK" if i in (1, 3) else "REVIEW")
            self.assertEqual(row["missing"], ["runtime::image"] if i in (1, 3) else [])
        self.assertIn("MCP-1", rows[8]["rules"])
        self.assertIn("WEB-1", rows[6]["rules"])

    def test_merged_comparison_and_receipt(self):
        with (
            tempfile.TemporaryDirectory() as tmp,
            patch.object(review.compose_review, "run") as compose,
        ):
            folder = Path(tmp)
            env = fixture(folder, changed="package.json")
            local = folder / ".local"
            local.mkdir()
            card = records.read(ROOT / scorecard.RELATIVE)
            executions = records.read(ROOT / scorecard.CASES)
            records.verify(executions, card)
            current = records.parse(card)["full"]
            scorecard.verify((ROOT / "README.md").read_text(), card, current)
            inventory = records.parse(executions)["runs"]["full"]
            summary = records.canonical(
                {
                    "schema": "ri-verification-2",
                    "scope": "Simulated CI verification of the proposed merge.",
                    **records.workflow_identity(
                        env["GITHUB_SHA"],
                        env["GITHUB_RUN_ID"],
                        env["GITHUB_RUN_ATTEMPT"],
                    ),
                    "runs": {"ci": {**current, "stages": sorted(review.CI)}},
                }
            )

            def ci_cases(suites):
                return records.canonical(
                    {
                        "schema": records.SCHEMA,
                        "summary_sha256": records.digest(summary),
                        "runs": {"ci": suites},
                    }
                )

            # Restore one retired test ID without changing the pass count or
            # the workflow identity. Only the inventory fingerprint can catch it.
            _, _, _, past_cases = next(review.archived())
            archived = records.parse(past_cases)["runs"]["ci"]["pytest"]
            stale = inventory["pytest"].copy()
            self.assertNotEqual(stale, archived, "Merge uses archived test identities")
            retired = min(archived.keys() - stale.keys())
            added = min(stale.keys() - archived.keys())
            stale[retired] = stale.pop(added)
            self.assertEqual(
                records.count(stale), current["suites"]["pytest"]["passed"]
            )
            cases = ci_cases(inventory)
            (local / "public-summary.json").write_bytes(summary)
            (local / "public-cases.json").write_bytes(cases)
            with patch.object(review, "ROOT", folder), chdir(folder):
                review.merged(env)
                compose.assert_called_once_with()
                receipt = (folder / "summary").read_text()
                for key in ("RI_BASE", "RI_HEAD", "GITHUB_SHA"):
                    self.assertIn(env[key], receipt)
                self.assertIn("WEB-1 · Passed", receipt)
                self.assertIn("IMAGE-1 · Passed", receipt)
                compose.side_effect = review.compose_review.ComposeFailure("restart")
                with self.assertRaisesRegex(ValueError, "Incomplete merge evidence"):
                    review.merged(env)
                self.assertIn(
                    "Missing · `runtime::image`", (folder / "summary").read_text()
                )
                compose.side_effect = None
                with self.assertRaises(ValueError):
                    review.merged({**env, "GITHUB_RUN_ATTEMPT": "2"})
                (local / "public-cases.json").write_bytes(
                    ci_cases({**inventory, "pytest": stale})
                )
                with self.assertRaisesRegex(
                    records.Mismatch, "ci pytest count or inventory differs"
                ):
                    review.merged(env)
                (local / "public-cases.json").write_bytes(
                    cases.replace(b'"passed"', b'"failure"', 1)
                )
                with self.assertRaises(ValueError):
                    review.merged(env)

    def test_action_and_jobs(self):
        action = yaml.safe_load((ROOT / "action.yml").read_text())
        step = action["runs"]["steps"][0]
        self.assertEqual(action["runs"]["using"], "composite")
        self.assertNotIn("${{", step["run"])
        subprocess.run(["bash", "-n"], input=step["run"], text=True, check=True)
        jobs = workflow("evidence")
        merged = jobs["merged-result"]
        self.assertEqual(merged["permissions"], {"contents": "read"})
        self.assertEqual(merged["if"], "github.event_name == 'pull_request'")
        self.assertEqual(
            merged["steps"][0]["with"],
            {
                "fetch-depth": 2,
                "persist-credentials": False,
                "ref": "${{ github.sha }}",
            },
        )
        self.assertEqual(merged["steps"][1:-3], jobs["verify"]["steps"][1:7])
        self.assertFalse(
            any("upload-artifact" in s.get("uses", "") for s in merged["steps"])
        )
        checks, policy, failure = merged["steps"][-3:]
        self.assertEqual(checks["id"], "checks")
        self.assertIn("sh verify.sh ci", checks["run"])
        self.assertIn("scripts.ci_evidence", checks["run"])
        self.assertEqual(policy["id"], "assessment")
        self.assertIn("pr_assessment.py merged", policy["run"])
        self.assertEqual(failure["if"], "failure()")
        self.assertIn("steps.assessment.outcome", failure["env"]["RI_MERGE_PHASE"])
        self.assertIn("steps.checks.outputs.verified", failure["env"]["RI_MERGE_PHASE"])
        self.assertIn("steps.checks.outcome", failure["env"]["RI_MERGE_PHASE"])
        self.assertIn("ci_diagnostics.py --merge-summary", failure["run"])
        self.assertIn("GITHUB_STEP_SUMMARY", failure["run"])
        self.assertNotIn("continue-on-error", checks)
        self.assertNotIn("continue-on-error", policy)
        pages = workflow("pages")
        live = pages["verify-live"]
        self.assertEqual(live["permissions"], {"contents": "read"})
        self.assertEqual(set(live["needs"]), {"build", "deploy"})
        self.assertEqual(live["if"], pages["deploy"]["if"])
        self.assertEqual(live["steps"][-1]["run"], "node scripts/pages_smoke.cjs")
        self.assertEqual(
            live["steps"][-1]["env"],
            {
                "PAGE_URL": "${{ needs.deploy.outputs.page_url }}",
                "HTML_SHA256": "${{ needs.build.outputs.html_sha256 }}",
            },
        )


STAMP = "20261228T170012000000Z"


def failed_run(folder, mode):
    folder.mkdir(parents=True)
    summary = {
        "mode": mode,
        "passed": False,
        "failed_stage": "playwright",
        "checks": {"playwright": {"exit": 1, "counts": {"tests": 1, "failures": 1}}},
        "notes": "confidential",
    }
    (folder / "summary.json").write_text(json.dumps(summary))
    project = "webkit"
    (folder / "playwright.xml").write_text(
        f'<testsuite hostname="{project}">'
        '<testcase name="confidential" classname="studio.spec.ts">'
        "<failure>expect failed · studio.spec.ts:1:2\n"
        " at e2e/studio.spec.ts:2:3\n"
        "confidential #heading</failure></testcase></testsuite>"
    )
    (folder / "playwright.log").write_text("confidential")


class FailureChecks(unittest.TestCase):
    def test_failed_zip_keeps_private_diagnostics_after_extraction_disappears(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            failed_run(root / "fixture", "full")
            source = root / "fixture.zip"
            with ZipFile(source, "w") as zipped:
                for item in (root / "fixture").iterdir():
                    zipped.write(item, archive.RELEASE + "/fixture/" + item.name)
                zipped.writestr(
                    archive.RELEASE + "/verify.sh",
                    f"set -eu\nmkdir .local/verification\nmv fixture .local/verification/{STAMP}\nexit 29\n",
                )
            digest = records.digest(source.read_bytes())
            with (
                patch.object(archive.package, "ROOT", root),
                patch.object(archive, "ARCHIVE", source),
                patch.object(archive, "write_reports") as publish,
                redirect_stderr(io.StringIO()) as log,
                self.assertRaises(subprocess.CalledProcessError) as caught,
            ):
                archive.rehearse({"sha256": digest})
            publish.assert_not_called()
            self.assertEqual(caught.exception.returncode, 29)
            self.assertFalse((root / ".local/verification").exists())
            (saved,) = (root / ".local/review-failures").iterdir()
            self.assertIn(str(saved), log.getvalue())
            self.assertFalse(saved.stat().st_mode & 0o077)
            self.assertNotIn("confidential", saved.read_text())
            report = json.loads(saved.read_bytes())
            self.assertEqual(report["archive_sha256"], digest)
            self.assertIs(report["passed"], False)
            self.assertEqual(report["mode"], "full")
            self.assertEqual(report["process_exit"], 29)
            row = report["diagnostics"]["cases"][0]
            self.assertEqual(row["project"], "webkit")
            self.assertEqual(row["category"], "assertion")
            self.assertEqual(row["stack_line"], 2)

    def test_failed_zip_without_a_fresh_run_never_reuses_history(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            work = root / "scratch"
            failed_run(work / ".local/verification" / STAMP, "quick")
            (work / "verify.sh").write_text("exit 7\n")
            with (
                patch.object(archive.package, "ROOT", root),
                redirect_stderr(io.StringIO()),
                self.assertRaises(subprocess.CalledProcessError),
            ):
                archive.run(work, "quick", "1" * 64)
            (saved,) = (root / ".local/review-failures").iterdir()
            self.assertEqual(
                json.loads(saved.read_bytes())["diagnostics"]["stage"], "unavailable"
            )
            with (
                patch.object(archive, "retain_failure", side_effect=OSError),
                redirect_stderr(io.StringIO()),
                self.assertRaises(subprocess.CalledProcessError) as failure,
            ):
                archive.run(work, "quick", "1" * 64)
            self.assertEqual(failure.exception.returncode, 7)

    def test_untrusted_or_ambiguous_reports_do_not_supply_a_stage(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            parent = root / ".local/verification"
            folder = parent / STAMP
            failed_run(folder, "full")
            self.assertEqual(
                ci_diagnostics.diagnostics(folder, expected_mode="ci")["stage"],
                "unavailable",
            )
            self.assertIsNone(ci_diagnostics.fresh_run(root, {folder}))
            unsafe = parent / "unexpected"
            unsafe.symlink_to(folder, target_is_directory=True)
            self.assertIsNone(ci_diagnostics.fresh_run(root))
            self.assertIsNone(ci_diagnostics.fresh_run(root, {folder}))
            summary = folder / "summary.json"
            outside = root / "outside"
            summary.rename(outside)
            for method in (summary.symlink_to, summary.hardlink_to):
                method(outside)
                self.assertEqual(
                    ci_diagnostics.diagnostics(folder)["stage"], "unavailable"
                )
                summary.unlink()
            with summary.open("wb") as stream:
                stream.truncate(ci_diagnostics.MAX_BYTES + 1)
            self.assertEqual(ci_diagnostics.diagnostics(folder)["stage"], "unavailable")

    def test_merge_summary_step_executes_without_publishing_runner_details(self):
        step = workflow("evidence")["merged-result"]["steps"][-1]
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for name in (
                "scripts/ci_diagnostics.py",
                "scripts/verification_contract.py",
                "scripts/check_executions.py",
                "scripts/retained_reports.py",
                "assurance/engineering/failures.py",
                "assurance/intake/junit.py",
                "e2e/studio.spec.ts",
            ):
                (root / name).parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(ROOT / name, root / name)
            failed_run(root / ".local/verification" / STAMP, "ci")
            target = root / "summary"
            commit = "a" * 40
            env = {
                "GITHUB_STEP_SUMMARY": str(target),
                "GITHUB_SHA": commit,
                "RI_MERGE_PHASE": "verification",
                "PATH": str(Path(sys.executable).parent)
                + os.pathsep
                + os.environ["PATH"],
            }
            result = subprocess.run(
                ["bash", "-e", "-c", step["run"]],
                cwd=root,
                env=env,
                check=True,
                capture_output=True,
                timeout=10,
            )
            self.assertFalse(result.stdout or result.stderr)
            body = target.read_text()
            for value in (
                commit,
                "playwright",
                "webkit",
                "assertion",
                "e2e/studio.spec.ts:2",
            ):
                self.assertIn(value, body)
            self.assertNotIn("confidential", body)
            self.assertNotIn(tmp, body)

            # The new engineering category must also work from this cold tree.
            run = root / ".local/verification" / STAMP
            summary = json.loads((run / "summary.json").read_bytes())
            summary.update(
                failed_stage="engineering", checks={"engineering": {"exit": 1}}
            )
            (run / "summary.json").write_text(json.dumps(summary))
            (run / "engineering.json").write_text(
                json.dumps(
                    {
                        "validation": {
                            "status": "failed",
                            "category": "injected slowdown not detected",
                        },
                        "performance": [{"samples_us": [123456], "confidential": tmp}],
                        "drills": [{"confidential": "private drill observations"}],
                    }
                )
            )
            target.unlink()
            result = subprocess.run(
                ["bash", "-e", "-c", step["run"]],
                cwd=root,
                env=env,
                check=True,
                capture_output=True,
                timeout=10,
            )
            self.assertFalse(result.stdout or result.stderr)
            body = target.read_text()
            for value in (commit, "engineering", "injected slowdown not detected"):
                self.assertIn(value, body)
            for value in ("confidential", "private drill", "123456", tmp, "webkit"):
                self.assertNotIn(value, body)
            for phase in ("setup", "receipt", "assessment", "confidential"):
                body = ci_diagnostics.merge_summary(
                    root, {"GITHUB_SHA": "confidential", "RI_MERGE_PHASE": phase}
                )
                self.assertNotIn("confidential", body)
                self.assertNotIn("playwright", body)


if __name__ == "__main__":
    unittest.main()
