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
from scripts import ci_diagnostics
from scripts import pr_assessment as review
from scripts import review as archive
from scripts.action_wheels import build_wheels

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


def fixture(path, policy=POLICY, changed="tax.py"):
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
    base = git("commit-tree", git("mktree", data=entry), "-m", "base")
    tree = git("mktree", data=entry + f"100644 blob {blob}\t{changed}\n")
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


def workflow(name):
    return yaml.safe_load((ROOT / ".github/workflows" / (name + ".yml")).read_text())[
        "jobs"
    ]


def run_action(step, root, case, xml):
    """Execute the checked-in Bash step as a fresh consumer with no index access."""
    wheelhouse = root / "wheels"
    consumer = root / ("sample " + case)
    consumer.mkdir()
    policy = json.loads(json.dumps(POLICY))
    if case == "skip":
        policy["requirements"][0]["severity"] = "Advisory"
    env = fixture(consumer, policy)
    (consumer / "result.xml").write_text(xml)
    runner = root / ("runner " + case)
    runner.mkdir()
    report = root / (case + ".json")
    config = root / "pip.conf"
    config.write_text(
        "[install]\nno-index = true\nno-cache-dir = true\n"
        f"find-links = {wheelhouse.as_uri()}\nreport = {report}\n"
    )
    result = subprocess.run(
        [
            "bash",
            "--noprofile",
            "--norc",
            "-eo",
            "pipefail",
            "-c",
            step["run"],
        ],
        check=False,
        cwd=consumer,
        env={
            **env,
            "PATH": str(Path(sys.executable).parent) + os.pathsep + os.environ["PATH"],
            "GITHUB_ACTION_PATH": str(ROOT),
            "RUNNER_TEMP": str(runner),
            "HOME": str(root),
            "PIP_CONFIG_FILE": str(config),
        },
        text=True,
        capture_output=True,
        timeout=60,
    )
    return result, env, runner, report


class ReleaseChecks(unittest.TestCase):
    def test_isolated_action_wrapper(self):
        action = yaml.safe_load((ROOT / "action.yml").read_text())
        (step,) = action["runs"]["steps"]
        self.assertEqual(step["shell"], "bash")
        public_fields = {
            "decision",
            "tested",
            "blockers",
            "policy_sha256",
            "report_sha256",
        }
        self.assertEqual(
            {name: data["value"] for name, data in action["outputs"].items()},
            {
                name: "${{ steps." + step["id"] + ".outputs." + name + " }}"
                for name in public_fields
            },
        )
        self.assertEqual(
            step["env"],
            {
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
                ("malformed", "<testsuite>private", None),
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
                    if decision:
                        values = dict(
                            line.split("=", 1)
                            for line in outputs.read_text().splitlines()
                        )
                        self.assertTrue(public_fields.issubset(values))
                        self.assertEqual(values["decision"], decision)
                        self.assertEqual(values["tested"], env["GITHUB_SHA"])
                        self.assertEqual(
                            values["report_sha256"],
                            hashlib.sha256(xml.encode()).hexdigest(),
                        )
                        self.assertIn(decision, summary.read_text())
                        text += outputs.read_text() + summary.read_text()
                    else:
                        self.assertIn("Cannot validate", result.stderr)
                        self.assertFalse(outputs.exists() or summary.exists())
                    self.assertNotIn("private", text)
                    self.assertNotIn(str(root), text)

    def test_external_action(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            env = fixture(folder)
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
            for field, value in [
                ("RI_BASE", env["RI_HEAD"]),
                ("RI_HEAD", "a" * 40),
                ("GITHUB_SHA", env["RI_HEAD"]),
                ("GITHUB_EVENT_NAME", "push"),
                ("GITHUB_WORKFLOW_REF", "wrong"),
                ("GITHUB_REPOSITORY", "another/repo"),
                ("RI_POLICY", "../map.json"),
                ("RI_JUNIT", "../input.xml"),
            ]:
                with self.subTest(field=field):
                    self.assertNotEqual(
                        execute(folder, {**env, field: value}).returncode, 0
                    )
            (folder / "linked.xml").symlink_to(folder / "result.xml")
            self.assertNotEqual(
                execute(folder, {**env, "RI_JUNIT": "linked.xml"}).returncode, 0
            )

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
            ("inconsistent", XML.replace('tests="1"', 'tests="2"'), None),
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
                folder = Path(tmp)
                env = fixture(
                    folder, policy, "other.py" if name == "unmapped" else "tax.py"
                )
                (folder / "result.xml").write_text(body)
                result = execute(folder, env)
                self.assertNotEqual(result.returncode, 0)
                text = result.stdout + result.stderr
                if expected:
                    text += (folder / "outputs").read_text() + (
                        folder / "summary"
                    ).read_text()
                    self.assertIn("decision=" + expected, text)
                else:
                    self.assertFalse((folder / "outputs").exists())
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
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            env = fixture(folder, changed="package.json")
            local = folder / ".local"
            local.mkdir()
            current = records.parse(
                (ROOT / "evaluation/v15.0/verification.json").read_bytes()
            )["full"]
            template = records.parse(
                (ROOT / "evaluation/self-review15.json").read_bytes()
            )["summary"]
            # Exercise the proposed merge with the current inventory. Archived
            # PR heads have a separate, immutable set of test identities.
            template["runs"]["ci"] = {**current, "stages": sorted(review.CI)}
            inventory = records.parse(
                (ROOT / "evaluation/v15.0/executions.json").read_bytes()
            )["runs"]["full"]
            summary = records.canonical(
                {
                    **template,
                    "commit": env["GITHUB_SHA"],
                    "run_id": "235",
                    "attempt": "1",
                }
            )
            cases = records.canonical(
                {
                    "schema": records.SCHEMA,
                    "summary_sha256": records.digest(summary),
                    "runs": {"ci": inventory},
                }
            )
            (local / "public-summary.json").write_bytes(summary)
            (local / "public-cases.json").write_bytes(cases)
            with patch.object(review, "ROOT", folder), chdir(folder):
                review.merged(env)
                receipt = (folder / "summary").read_text()
                for key in ("RI_BASE", "RI_HEAD", "GITHUB_SHA"):
                    self.assertIn(env[key], receipt)
                self.assertIn("WEB-1 · Passed", receipt)
                with self.assertRaises(ValueError):
                    review.merged({**env, "GITHUB_RUN_ATTEMPT": "2"})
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
            for phase in ("setup", "receipt", "assessment", "confidential"):
                body = ci_diagnostics.merge_summary(
                    root, {"GITHUB_SHA": "confidential", "RI_MERGE_PHASE": phase}
                )
                self.assertNotIn("confidential", body)
                self.assertNotIn("playwright", body)


if __name__ == "__main__":
    unittest.main()
