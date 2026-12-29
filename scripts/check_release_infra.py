"""Exercise release-stage failure handling without a network, Docker or published data."""

import io
import json
import os
import re
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

import yaml

from scripts import ci_diagnostics, pr_assessment, review
from scripts import release_stages as stages
from scripts.pr_context import Comparison

ROOT = Path(__file__).resolve().parents[1]
ARCHIVE = "a" * 64
HOST = {
    "GITHUB_ACTIONS": "true",
    "EVIDENCE_HEAD": "d" * 40,
    "GITHUB_SHA": "d" * 40,
    "GITHUB_RUN_ID": "8456",
    "GITHUB_RUN_ATTEMPT": "2",
}


class PolicyChecks(unittest.TestCase):
    def test_same_archived_evidence_changes_one_call(self):
        actual = pr_assessment.comparison()
        self.assertEqual(
            (ROOT / "evaluation/policy-comparison.json").read_text(),
            json.dumps(actual, indent=2) + "\n",
        )
        changed = [
            p["number"] for p in actual["proposals"] if p["before"] != p["after"]
        ]
        self.assertEqual(changed, [6])
        for i, row in pr_assessment.replay(strict=True).items():
            self.assertEqual(row["passed"], 2871)
            self.assertEqual(row["decision"], "BLOCK" if i in (1, 3, 6) else "REVIEW")
            self.assertEqual(
                row["missing"], ["runtime::image"] if i in (1, 3, 6) else []
            )

    def test_only_runtime_inputs_trigger_the_extra_boot(self):
        manifests = ["package.json", "package-lock.json", "requirements.txt"]
        self.assertEqual(pr_assessment.IMAGE_INPUTS, manifests)
        self.assertIn(
            "COPY " + " ".join(manifests) + " ./",
            (ROOT / "Dockerfile").read_text().splitlines(),
        )
        for paths, needed in [
            *[([name], True) for name in manifests],
            (manifests, True),
            (["README.md", "docs/README.md", "requirements-mcp.txt"], False),
        ]:
            with (
                self.subTest(paths=paths),
                tempfile.TemporaryDirectory() as tmp,
                patch.object(
                    pr_assessment,
                    "checkout",
                    return_value=Comparison("a", "b", "c", paths),
                ),
                patch.object(pr_assessment.records, "read", return_value=b""),
                patch.object(pr_assessment.compose_review, "run") as start,
                patch.object(
                    pr_assessment,
                    "evaluate",
                    return_value={
                        "decision": "MAPPED CHECKS PASSED",
                        "passed": 1,
                        "rules": {},
                        "unmapped": 0,
                        "missing": [],
                    },
                ) as evaluate,
            ):
                pr_assessment.merged(
                    {**HOST, "GITHUB_STEP_SUMMARY": str(Path(tmp) / "note")}
                )
                self.assertEqual(start.call_count, int(needed))
                self.assertIs(evaluate.call_args.kwargs["image"], needed)


def simulate(kind, attempts, env):
    """Run the actual stage loop with deterministic child outcomes and no delay."""
    with (
        patch.object(stages, "run_stage", side_effect=attempts) as run,
        patch.object(
            stages.subprocess, "check_output", return_value=HOST["GITHUB_SHA"].encode()
        ),
        patch.object(stages.time, "sleep"),
        redirect_stdout(io.StringIO()),
    ):
        receipt = stages.execute(kind, env)
        if run.call_count != len(attempts):
            raise AssertionError("Unexpected attempts")
        return stages.validate(receipt, kind, stages.subject(env))


class StageChecks(unittest.TestCase):
    def test_retry_only_transient_installation_failure(self):
        install = stages.PLANS["install"]
        for status in ("network", "timeout"):
            steps = [(0, "passed")] * len(install)
            steps.insert(-2, (124, status))
            result = simulate("install", steps, HOST)
            self.assertTrue(result["passed"])
            self.assertEqual(
                [(row["stage"], row["attempt"]) for row in result["steps"][-3:]],
                [
                    ("browser-libraries", 1),
                    ("browser-libraries", 2),
                    ("browser-binaries", 1),
                ],
            )
        for kind, steps in [
            ("install", [(0, "passed"), (2, "failed")]),
            ("install", [(0, "passed"), (1, "network"), (1, "network")]),
            ("launch", [(124, "timeout")]),
            ("launch", [(130, "interrupted")]),
            ("recovery-install", [(127, "unavailable")]),
        ]:
            self.assertFalse(simulate(kind, steps, HOST)["passed"])

    def test_actual_timeout_and_transient_signal(self):
        def observe(program, limit=5):
            command = (sys.executable, "-I", "-S", "-c", program)
            return stages.run_stage(
                stages.Stage("test", command, download=True), limit, HOST
            )

        self.assertEqual(observe("import time; time.sleep(30)", 0.05), (124, "timeout"))
        self.assertEqual(
            observe('print("ECONNRESET private data"); raise SystemExit(1)'),
            (1, "network"),
        )
        self.assertEqual(
            observe('print("unsupported platform"); raise SystemExit(2)'), (2, "failed")
        )

    def test_launch_command_persists_only_a_bounded_failure(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "scripts").mkdir()
            (root / "scripts/studio.cjs").write_text(
                'console.error("private browser details"); process.exit(8);'
            )
            env = {
                **HOST,
                "PATH": os.environ["PATH"],
                "GITHUB_STEP_SUMMARY": str(root / "note"),
            }
            with (
                patch.object(stages, "ROOT", root),
                patch.dict(os.environ, env, clear=True),
                patch.object(sys, "argv", ["release_stages.py", "launch"]),
                patch.object(
                    stages.subprocess,
                    "check_output",
                    return_value=HOST["EVIDENCE_HEAD"].encode(),
                ),
                redirect_stdout(io.StringIO()) as console,
                self.assertRaisesRegex(SystemExit, "portable-source"),
            ):
                stages.main()
            result = ci_diagnostics.workflow_failure(root, "launch", env)
            self.assertEqual(result["exit"], 8)
            self.assertEqual(result["class"], "launch-check")
            summary = (root / "note").read_text()
            self.assertIn("portable-source", summary)
            self.assertIn(HOST["EVIDENCE_HEAD"], summary)
            self.assertNotIn(
                "private browser details",
                console.getvalue() + summary + json.dumps(result),
            )

    def test_budget_exhaustion_stops_the_next_command(self):
        with (
            patch.dict(stages.BUDGET, {"install": 0}),
            patch.object(stages, "run_stage") as run,
            redirect_stdout(io.StringIO()),
        ):
            receipt = stages.execute("install", {})
            run.assert_not_called()
            self.assertIs(receipt["passed"], False)
            self.assertEqual(receipt["steps"][-1]["status"], "timeout")

    def test_workflow_installation_failure_cannot_look_like_a_test_failure(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            record = simulate(
                "install", [(0, "passed"), (1, "network"), (124, "timeout")], HOST
            )
            stages.save(root, record)
            result = ci_diagnostics.workflow_failure(root, "install", HOST)
            self.assertEqual(result["class"], "infrastructure")
            self.assertEqual(result["stage"], "redis")
            self.assertEqual(result["receipt"]["steps"][-1]["attempt"], 2)
            summary = ci_diagnostics.merge_summary(
                root, {**HOST, "RI_MERGE_PHASE": "install"}
            )
            self.assertIn("redis", summary)
            self.assertIn("timeout", summary)
            self.assertIn("attempt 2", summary)
            self.assertNotIn(tmp, summary)
            for name, new in (
                ("EVIDENCE_HEAD", "c" * 40),
                ("GITHUB_RUN_ID", "8457"),
                ("GITHUB_RUN_ATTEMPT", "3"),
            ):
                self.assertEqual(
                    ci_diagnostics.workflow_failure(
                        root, "install", {**HOST, name: new}
                    )["stage"],
                    "unavailable",
                )
            for phase, category in (
                ("setup", "infrastructure"),
                ("receipt", "evidence"),
                ("assessment", "policy"),
            ):
                self.assertEqual(
                    ci_diagnostics.workflow_failure(root, phase, HOST)["class"],
                    category,
                )

    def test_private_launch_failure_before_and_during_browser_work(self):
        for failed in ("portable-source", "study-browsers"):
            with self.subTest(failed=failed), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                env = {"RI_ARCHIVE_SHA256": ARCHIVE}
                index = [step.name for step in stages.PLANS["launch"]].index(failed)
                receipt = simulate(
                    "launch", [(0, "passed")] * index + [(7, "failed")], env
                )
                with tempfile.TemporaryDirectory() as working:
                    work = Path(working)
                    stages.save(work, receipt)
                    with self.assertRaises(ValueError):
                        review.checked_launch(stages.path(work, "launch"), ARCHIVE)
                    error = subprocess.CalledProcessError(
                        7, ["private"], stderr="confidential"
                    )
                    with patch.object(review.package, "ROOT", root):
                        path = review.retain_failure(
                            work, "full", ARCHIVE, set(), error
                        )
                self.assertFalse(path.stat().st_mode & 0o077)
                saved = json.loads(path.read_bytes())
                self.assertFalse(saved["passed"])
                self.assertEqual(saved["diagnostics"]["receipt"], receipt)
                self.assertEqual(saved["diagnostics"]["stage"], failed)
                self.assertEqual(saved["diagnostics"]["class"], "launch-check")
                self.assertNotIn("confidential", path.read_text())
                self.assertNotIn(working, path.read_text())

    def test_launch_receipt_rejects_stale_incomplete_and_tampered_records(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            env = {"RI_ARCHIVE_SHA256": ARCHIVE}
            record = simulate(
                "launch", [(0, "passed")] * len(stages.PLANS["launch"]), env
            )
            stages.save(root, record)
            path = stages.path(root, "launch")
            self.assertEqual(json.loads(review.checked_launch(path, ARCHIVE)), record)
            with self.assertRaises(ValueError):
                review.checked_launch(path, "b" * 64)
            for bad in [
                record["steps"][:-1],
                list(reversed(record["steps"])),
                [{**record["steps"][0], "attempt": True}],
                [
                    {
                        **record["steps"][0],
                        "status": "failed",
                        "exit": 1,
                        "detail": "private",
                    }
                ],
                [
                    {
                        **record["steps"][0],
                        "status": "failed",
                        "exit": 1,
                        "stage": "private",
                    }
                ],
                [{**record["steps"][0], "elapsed_ms": -1}],
            ]:
                stages.save(root, {**record, "steps": bad, "passed": False})
                result = ci_diagnostics.stage_failure(root, "launch", env)
                self.assertEqual(result["stage"], "unavailable")
                self.assertNotIn("private", json.dumps(result))
            stages.save(root, record)
            with self.assertRaisesRegex(ValueError, "fresh launch"):
                review.run(root, "full", ARCHIVE)

    def test_ci_has_finite_install_and_launch_budgets(self):
        jobs = yaml.safe_load((ROOT / ".github/workflows/evidence.yml").read_text())[
            "jobs"
        ]
        for job in ("verify", "merged-result", "recovery"):
            steps = jobs[job]["steps"]
            kind = "recovery-install" if job == "recovery" else "install"
            installer = next(row for row in steps if row.get("id") == "dependencies")
            self.assertIn("scripts/release_stages.py " + kind, installer["run"])
            self.assertEqual(
                60 * installer["timeout-minutes"], stages.BUDGET[kind] + 60
            )
            if job != "recovery":
                launch = next(row for row in steps if row.get("id") == "launch")
                self.assertEqual(
                    60 * launch["timeout-minutes"], stages.BUDGET["launch"] + 60
                )
            summary = next(
                row for row in steps if "ci_diagnostics.py" in row.get("run", "")
            )
            self.assertIn("steps.dependencies.outcome", str(summary["env"]))

    def test_post_test_failures_do_not_confuse_a_passing_run_with_a_failed_test(self):
        jobs = yaml.safe_load((ROOT / ".github/workflows/evidence.yml").read_text())[
            "jobs"
        ]
        for job in ("verify", "recovery"):
            steps = jobs[job]["steps"]
            ids = [step.get("id") for step in steps]
            self.assertLess(ids.index("tests"), ids.index("checked"))
            self.assertLess(ids.index("checked"), ids.index("upload"))
            diagnostic = next(
                row for row in steps if "ci_diagnostics.py" in row.get("run", "")
            )
            self.assertEqual(diagnostic["if"], "failure()")
            expression = diagnostic["env"]["RI_FAILURE_PHASE"]
            outcomes = dict(
                re.findall(
                    r"steps\.(\w+)\.outcome == 'failure' && '([\w-]+)'", expression
                )
            )
            routes = {
                "dependencies": "install" if job == "verify" else "recovery-install",
                "tests": "verification",
                "checked": "receipt",
                "upload": "upload",
            }
            if job == "verify":
                routes.update(
                    package="package",
                    launch="launch",
                    demo_upload="demo-upload",
                    summary="summary",
                )
            self.assertEqual(outcomes, routes)
            self.assertTrue(expression.endswith("|| 'setup' }}"))
            with tempfile.TemporaryDirectory() as folder:
                root = Path(folder)
                run = root / ".local/verification/20261228T170012000000Z"
                run.mkdir(parents=True)
                (run / "summary.json").write_text(
                    '{"passed":true,"extra":"confidential"}'
                )
                for step_id, phase in routes.items():
                    self.assertEqual(ids.count(step_id), 1)
                    if phase not in ci_diagnostics.AFTER_TESTS:
                        continue
                    with self.subTest(job=job, step=step_id):
                        result = subprocess.run(
                            [
                                sys.executable,
                                "-B",
                                "-I",
                                "-S",
                                str(ROOT / "scripts/ci_diagnostics.py"),
                            ],
                            cwd=root,
                            capture_output=True,
                            text=True,
                            timeout=10,
                            env={"GITHUB_JOB": job, "RI_FAILURE_PHASE": phase},
                            check=True,
                        )
                        self.assertEqual(
                            json.loads(result.stdout),
                            {
                                "stage": phase,
                                "class": "evidence"
                                if phase == "receipt"
                                else "delivery",
                            },
                        )
                        self.assertEqual(
                            result.stderr.strip(), ci_diagnostics.AFTER_TESTS[phase][1]
                        )
                        self.assertNotIn("confidential", result.stderr)
                        self.assertNotIn(folder, result.stderr)
                        # No test files should be read after a receipt or upload failure.
                        with patch.object(
                            ci_diagnostics, "fresh_run", side_effect=AssertionError()
                        ):
                            self.assertEqual(
                                ci_diagnostics.workflow_failure(
                                    root, phase, {"GITHUB_JOB": job}
                                ),
                                json.loads(result.stdout),
                            )


if __name__ == "__main__":
    unittest.main()
