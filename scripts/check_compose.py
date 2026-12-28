"""Offline contract tests for the disposable Compose exercise."""

import io
import os
import subprocess
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import patch

import yaml

from scripts import compose_review as stack
from scripts import pr_assessment
from scripts.pr_context import Comparison


class ComposeChecks(unittest.TestCase):
    def test_no_external_volume_bind_mount_or_public_port(self):
        path = stack.ROOT / "compose.yaml"
        stack.check_recipe(yaml.safe_load(path.read_bytes()))
        for change in (
            lambda r: r["volumes"].update(records={"external": True}),
            lambda r: r["services"]["db"].update(volumes=["./data:/data"]),
            lambda r: r["services"]["dashboard"].update(ports=["3000:3000"]),
            lambda r: r["services"]["dashboard"].update(command=["true"]),
            lambda r: r["services"]["db"]["healthcheck"].update(disable=True),
        ):
            recipe = yaml.safe_load(path.read_bytes())
            change(recipe)
            with self.assertRaises(stack.ComposeFailure):
                stack.check_recipe(recipe)

    def test_real_command_and_project_survive_until_teardown(self):
        calls = []
        projects = set()
        passwords = set()

        def execute(argv, **opts):
            self.assertEqual(argv[0], "docker")
            self.assertTrue(0 < opts["timeout"] <= 900)
            self.assertEqual(opts["stderr"], subprocess.DEVNULL)
            self.assertNotIn("COMPOSE_FILE", opts["env"])
            self.assertNotIn("RI_DATABASE_URL", opts["env"])
            value = opts["env"]["RI_DB_PASSWORD"]
            self.assertRegex(value, r"^[a-f0-9]{48}$")
            self.assertNotIn(value, " ".join(argv))
            passwords.add(value)
            if argv[1] == "compose":
                self.assertEqual(argv[2:5], ["--env-file", os.devnull, "-p"])
                self.assertRegex(argv[5], r"^ri-review-[a-f0-9]{20}$")
                self.assertEqual(argv[6:8], ["-f", "compose.yaml"])
                projects.add(argv[5])
                calls.append(argv[8:])
            return subprocess.CompletedProcess(argv, 0, b"")

        with (
            patch.dict(
                os.environ,
                {
                    "DOCKER_HOST": "unix:///example",
                    "COMPOSE_FILE": "unused",
                    "RI_DATABASE_URL": "private",
                },
                clear=True,
            ),
            patch.object(stack.subprocess, "run", execute),
            patch.object(stack, "probe", side_effect=[1, 3]) as probe,
        ):
            stack.run()
        self.assertEqual(len(projects), 1)
        self.assertEqual(len(passwords), 1)
        self.assertEqual(
            [c[0] for c in calls],
            [
                "config",
                "build",
                "up",
                "exec",
                "port",
                "down",
                "up",
                "exec",
                "port",
                "down",
            ],
        )
        self.assertEqual(calls[2], calls[6])
        self.assertIn("--wait", calls[2])
        self.assertNotIn("--volumes", calls[5])
        self.assertIn("--volumes", calls[-1])
        self.assertEqual([c.args[2] for c in probe.call_args_list], [None, 1])

    def test_errors_stay_private_and_partial_start_cleans_up(self):
        for fail in ("collision", "startup", "cleanup"):
            calls = []
            log = io.StringIO()

            def execute(argv, *, fail=fail, calls=calls, **opts):
                calls.append(argv)
                if fail == "collision" and argv[1] == "volume":
                    return subprocess.CompletedProcess(argv, 0, b"existing")
                if (fail == "startup" and "up" in argv) or (
                    fail == "cleanup" and "--volumes" in argv
                ):
                    raise subprocess.TimeoutExpired(argv, 1, stderr=b"private details")
                return subprocess.CompletedProcess(argv, 0, b"")

            with (
                self.subTest(phase=fail),
                patch.dict(os.environ, {"DOCKER_HOST": "unix:///example"}, clear=True),
                patch.object(stack.subprocess, "run", execute),
                patch.object(stack, "probe", return_value=1),
                redirect_stderr(log),
                redirect_stdout(log),
                self.assertRaises(stack.ComposeFailure) as err,
            ):
                stack.run()
            self.assertNotIn("private", str(err.exception) + log.getvalue())
            if fail == "collision":
                self.assertFalse(
                    any("build" in call or "down" in call for call in calls)
                )
            else:
                self.assertIn("--volumes", calls[-1])

    def test_stale_reseeded_or_lost_assessment_fails(self):
        current = {
            "project": "northstar",
            "revision": "rev",
            "valid": True,
            "archived": False,
            "current_run": 3,
            "id": 3,
        }
        saved = dict(current, archived=True, id=1)
        variants = [
            ("other", current, saved),
            ("rev", dict(current, valid=False), saved),
            ("rev", dict(current, id=1, current_run=1), saved),
            ("rev", current, dict(saved, id=2)),
            ("rev", current, dict(saved, current_run=1)),
            ("rev", current, dict(saved, archived=False)),
        ]
        for data in variants:
            with (
                patch.object(
                    stack,
                    "fetch",
                    side_effect=[b"Release decision", b"Release workshop", *data],
                ),
                self.assertRaises(stack.ComposeFailure),
            ):
                stack.probe("127.0.0.1:4231", "rev", 1)

    def test_only_loopback_and_expected_html(self):
        for address in ("0.0.0.0:3000", "127.0.0.1:65536", "127.0.0.1:80/other"):
            with (
                patch.object(stack, "fetch") as request,
                self.assertRaises(stack.ComposeFailure),
            ):
                stack.probe(address, "rev", None)
            request.assert_not_called()
        with (
            patch.object(stack, "fetch", return_value=b"wrong"),
            self.assertRaises(stack.ComposeFailure),
        ):
            stack.probe("127.0.0.1:1345", "rev", None)

    def test_failed_restart_denies_runtime_credit_in_merge_summary(self):
        change = Comparison("base", "head", "merge", ["compose.yaml"])
        result = {
            "decision": "BLOCK",
            "passed": 1,
            "rules": {"IMAGE-1": "Blocked"},
            "unmapped": 0,
            "missing": ["runtime::image"],
        }
        with (
            tempfile.TemporaryDirectory() as tmp,
            patch.object(pr_assessment, "checkout", return_value=change),
            patch.object(pr_assessment.records, "read", return_value=b""),
            patch.object(pr_assessment, "evaluate", return_value=result) as evaluate,
            patch.object(stack, "run", side_effect=stack.ComposeFailure("restart")),
        ):
            summary = Path(tmp) / "summary"
            with self.assertRaisesRegex(ValueError, "Incomplete merge evidence"):
                pr_assessment.merged(
                    {
                        "GITHUB_RUN_ID": "1",
                        "GITHUB_RUN_ATTEMPT": "1",
                        "GITHUB_STEP_SUMMARY": str(summary),
                    }
                )
            self.assertFalse(evaluate.call_args.kwargs["image"])
            self.assertIn("Compose failed during restart", summary.read_text())


if __name__ == "__main__":
    unittest.main()
