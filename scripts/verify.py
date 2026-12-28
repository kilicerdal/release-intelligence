"""Run verification from a clean source tree with its own services and data."""

import argparse
import hashlib
import json
import os
import shutil
import signal
import socket
import subprocess
import sys
import tempfile
import time
from contextlib import contextmanager, suppress
from datetime import UTC, datetime
from pathlib import Path
from urllib.error import URLError
from urllib.request import ProxyHandler, build_opener
from xml.etree import ElementTree as ET

if not __package__:
    # Direct script execution must resolve the same application modules as -m.
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts import verification_contract as contract
from scripts.browser_profile import firefox_environment

browser_matrix = contract.browser_matrix
counts = contract.counts

ROOT = Path(__file__).resolve().parents[1]
LOCAL = ROOT / ".local"
PY = ".venv/bin/python"
BIN = "node_modules/.bin/"
SOURCES = {
    ".github",
    "app",
    "assurance",
    "bank",
    "demo",
    "docs",
    "e2e",
    "evaluation",
    "examples",
    "integrations",
    "scripts",
    "tests",
}


def stage(work):
    """Copy inputs only. The demo, databases, build outputs and credentials stay behind."""

    def ignore(folder, names):
        return [
            n
            for n in names
            if n.startswith(".")
            or (Path(folder) / n).is_symlink()
            or n in {"target", "build", "__pycache__", "node_modules"}
            or n.endswith((".key", ".pem", ".dump", ".pyc", ".log"))
        ]

    for name in SOURCES:
        shutil.copytree(ROOT / name, work / name, ignore=ignore)
    for pattern in (
        "*.py",
        "*.sh",
        "ri",
        "LICENSE",
        "compose.yaml",
        "Dockerfile",
        "README.md",
        "*.mjs",
        "*.sql",
        "playwright.config.ts",
        "playwright.browsers.config.ts",
        "tsconfig.json",
        "package*.json",
        "requirements*.txt",
    ):
        for source in ROOT.glob(pattern):
            if not source.name.startswith(".") and not source.is_symlink():
                shutil.copy(source, work / source.name)
    # The transcript is checked by distribution tests. Large media stay outside.
    (work / "showcase").mkdir(exist_ok=True)
    shutil.copy(ROOT / "showcase/Release-Intelligence-v13-intro.md", work / "showcase")
    for version in ("v14.4", "v15.0.0"):
        for suffix in ("md", "pdf"):
            shutil.copy(
                ROOT / f"showcase/Release-Intelligence-{version}.{suffix}",
                work / "showcase",
            )
    if (ROOT / ".gitattributes").is_file():
        shutil.copy(ROOT / ".gitattributes", work / ".gitattributes")
    (work / ".local").mkdir()
    for name in (".venv", "node_modules", ".local/tools", ".local/bridge"):
        if (ROOT / name).exists():
            (work / name).symlink_to(ROOT / name, target_is_directory=True)


def ports():
    with socket.socket() as api, socket.socket() as web:
        api.bind(("127.0.0.1", 0))
        web.bind(("127.0.0.1", 0))
        return str(api.getsockname()[1]), str(web.getsockname()[1])


def environment():
    env = {
        key: value
        for key, value in os.environ.items()
        if not key.startswith(
            ("PG", "RI_", "OTEL_", "PYTEST_", "LANGCHAIN_", "LANGSMITH_")
        )
        and key not in {"DATABASE_URL", "PYTHONPATH", "NODE_ENV"}
    }
    env.update(NEXT_TELEMETRY_DISABLED="1", RI_TEST_PRACTICE="1", TMPDIR="/tmp")
    redis = LOCAL / "tools/redis-8.12.2/src"
    if (redis / "redis-server").is_file():
        env["PATH"] = str(redis) + os.pathsep + env["PATH"]
    return env


class Verification:
    def sources(self, name):
        """Map a stage to its producer, including PIT's fresh temporary build."""
        filename = contract.reports.FILES.get(name)
        if filename is None:
            return []
        local = self.work / ".local"
        if name == "java-mutations":
            return list(local.glob("pit.*/pit-reports/mutations.xml"))
        if name not in contract.reports.VALIDATORS:
            return [local / filename]
        return [self.output / filename]

    def capture(self, name):
        # Bind the producer's original bytes before the next stage can touch them.
        sources = self.sources(name)
        if len(sources) != 1 or any(
            parent.is_symlink()
            for parent in sources[0].parents
            if parent.is_relative_to(self.work)
        ):
            raise ValueError(f"Expected one new regular {name} report")
        source = sources[0]
        raw = contract.regular(source)
        dest = self.output / contract.reports.FILES[name]
        if source != dest:
            with dest.open("xb") as stream:
                stream.write(raw)
        self.results[name]["report_sha256"] = hashlib.sha256(raw).hexdigest()
        contract.reports.validate(name, raw, contract.decode_json)
        if name == "portable-contrast":
            contract.inspect_reports(self.output, self.results)

    def __init__(self, work, output, mode):
        self.work = work
        self.output = output
        self.mode = mode
        self.env = environment()
        self.results = {}
        self.active = "setup"

    def step(self, name, *cmd):
        if name != "stop-postgres":
            self.active = name
        print(f"→ {name}", flush=True)
        previous_runs = (
            set(self.work.glob(".local/runs/*")) if name == "java" else set()
        )
        if any(path.exists() or path.is_symlink() for path in self.sources(name)):
            raise ValueError(f"Refusing to reuse a previous {name} report")
        started = time.monotonic()
        log = self.output / f"{name}.log"
        with log.open("w") as stream:
            proc = subprocess.run(
                cmd,
                check=False,
                cwd=self.work,
                env=self.env,
                stdout=stream,
                stderr=subprocess.STDOUT,
            )
        elapsed = round(time.monotonic() - started, 2)
        self.results[name] = {"exit": proc.returncode, "seconds": elapsed}
        if name in ("pytest", "playwright", "java"):
            paths = (
                [
                    path
                    for run in set(self.work.glob(".local/runs/*")) - previous_runs
                    if run.is_dir()
                    and not run.is_symlink()
                    and not (run / "surefire-reports").is_symlink()
                    for path in run.glob("surefire-reports/TEST-*.xml")
                ]
                if name == "java"
                else [self.output / f"{name}.xml"]
            )
            with suppress(ET.ParseError, OSError, ValueError):
                if name == "java":
                    paths = [contract.retain_java(paths, self.output)]
                self.results[name].update(contract.suite_record(name, paths[0]))
        hosted = os.environ.get("GITHUB_ACTIONS") == "true"
        lines = [] if hosted else log.read_text(errors="replace").strip().splitlines()
        if proc.returncode:
            self.active = name
            if name in contract.reports.FILES:
                # Preserve available failure details without obscuring the exit.
                with suppress(OSError, ValueError):
                    self.capture(name)
            if hosted:
                raise RuntimeError(
                    f"{name} failed. See the failure diagnostics for this job."
                )
            print("\n".join(lines[-60:]), flush=True)
            raise RuntimeError(f"{name} failed. See {log}")
        if name in contract.reports.FILES:
            self.capture(name)
        print(
            f"  PASS · {elapsed}s · {lines[-1][:160] if lines else 'done'}", flush=True
        )

    def totals(self, name):
        report = self.results[name].get("counts", {})
        print(f"  {name} · {report}", flush=True)
        if (
            not report.get("tests")
            or report["skipped"]
            or report["failures"]
            or report["errors"]
        ):
            raise RuntimeError(f"Missing, skipped or failing tests in {name}")

    def checks(self):
        sources = [
            *sorted(p.name for p in self.work.glob("*.py")),
            "bank",
            "assurance",
            "examples",
            "scripts",
            "tests",
        ]
        self.step("doctor", PY, "-m", "scripts.doctor", "--check", "--isolated")
        self.step("lint", ".venv/bin/ruff", "check", *sources)
        self.step("format", ".venv/bin/ruff", "format", "--check", *sources)
        self.step("dependencies", PY, "-m", "pip", "check")
        self.step(
            "prettier",
            BIN + "prettier",
            "--check",
            "app",
            "e2e",
            "scripts/*.cjs",
            "demo/*.tsx",
            "demo/*.css",
            "next.config.mjs",
            "playwright.config.ts",
            "playwright.browsers.config.ts",
        )
        self.step("studio", "node", "scripts/studio.cjs", "--check")
        self.step("arena", PY, "-m", "scripts.arena_study", "verify")
        for label, module in [
            ("signals", "assurance.signals"),
            ("independent", "scripts.independent"),
            ("contract-study", "assurance.contract_study"),
            ("adversarial", "assurance.adversarial"),
            ("benchmarks", "assurance.benchmarks"),
            ("trials", "scripts.trials"),
            ("public-review", "assurance.public_review"),
            ("intake", "assurance.intake"),
            ("ledger", "assurance.ledger"),
            ("research", "assurance.research"),
            ("showcase", "assurance.showcase"),
            ("rollout", "assurance.rollout"),
            ("advice", "assurance.advice"),
            ("blind", "assurance.blind"),
            ("history", "assurance.history"),
            ("systems", "assurance.systems"),
            ("suites", "assurance.suites"),
            ("field", "assurance.field"),
            ("counsel", "assurance.counsel"),
            ("adjudication", "assurance.adjudication"),
            ("challenge", "assurance.challenge"),
            ("blind-first", "assurance.blindfirst"),
            ("reviewer-study", "assurance.reviewer_study"),
        ]:
            self.step(label, PY, "-m", module, "verify")
        self.step("research-sweep", PY, "-m", "assurance.research", "sweep")
        self.step("routes", BIN + "next", "typegen")
        self.step(
            "typescript",
            BIN + "tsc",
            "--noEmit",
            "--incremental",
            "false",
            "--noUnusedLocals",
            "--noUnusedParameters",
        )

    @contextmanager
    def servers(self):
        api, web = ports()
        self.env.update(RI_API_PORT=api, RI_WEB_PORT=web)
        self.step("build", "npm", "run", "build")
        self.step("postgres", "sh", "db.sh")
        try:
            with (self.output / "web.log").open("w") as log:
                server = subprocess.Popen(
                    ["sh", "scripts/start.sh"],
                    cwd=self.work,
                    env=self.env,
                    stdout=log,
                    stderr=subprocess.STDOUT,
                    start_new_session=True,
                )
                try:
                    self.smoke(server, api, web)
                    yield
                    if server.poll() is not None:
                        raise RuntimeError(
                            "Production server stopped during verification"
                        )
                finally:
                    if server.poll() is None:
                        os.killpg(server.pid, signal.SIGTERM)
                        server.wait(timeout=20)
        finally:
            self.step("stop-postgres", "sh", "db.sh", "stop")

    def smoke(self, server, port, web):
        self.active = "production-smoke"
        http = build_opener(ProxyHandler({}))
        for _ in range(100):
            if server.poll() is not None:
                break
            try:
                base = f"http://127.0.0.1:{web}"
                with http.open(
                    f"http://127.0.0.1:{port}/revision", timeout=2
                ) as direct:
                    loaded = json.load(direct)
                with http.open(base + "/api/revision", timeout=2) as api:
                    revision = json.load(api)
                with http.open(base + "/lab", timeout=2) as page:
                    if (
                        revision == loaded
                        and len(revision) == 64
                        and b"Release Intelligence" in page.read()
                    ):
                        self.results["production-smoke"] = {
                            "revision": revision,
                            "exit": 0,
                        }
                        print("  PASS · production /lab and /api/revision", flush=True)
                        return
            except (URLError, TimeoutError):
                pass
            time.sleep(0.25)
        raise RuntimeError(
            f"Failed production smoke test. See {self.output / 'web.log'}"
        )

    def browsers(self):
        self.env.update(firefox_environment(self.work / ".local"))
        report = self.output / "playwright.xml"
        self.env["PLAYWRIGHT_JUNIT_OUTPUT_FILE"] = str(report)
        self.env["PLAYWRIGHT_JUNIT_INCLUDE_PROJECT_IN_TEST_NAME"] = "0"
        self.step(
            "playwright",
            BIN + "playwright",
            "test",
            "--config=playwright.browsers.config.ts",
            "--reporter=list,junit",
        )
        self.totals("playwright")
        projects = self.results["playwright"]["projects"]
        print(f"  Playwright projects · {projects}", flush=True)

    def verify(self):
        if self.mode == "browsers":
            with self.servers():
                self.step("seed", "sh", "scripts/demo.sh")
                self.browsers()
            return
        if self.mode != "recovery":
            self.checks()
            report = self.output / "pytest.xml"
            if self.mode == "quick":
                self.step(
                    "pytest",
                    PY,
                    "-m",
                    "pytest",
                    "tests/test_lab.py",
                    "tests/test_study41.py",
                    "tests/test_bank.py",
                    "tests/test_studio.py",
                    "tests/test_public_review.py",
                    "tests/test_signals.py",
                    "tests/test_contract_boundary.py",
                    "tests/test_independent.py",
                    "tests/test_contract_study.py",
                    "tests/test_adversarial.py",
                    "tests/test_registry.py",
                    "tests/test_showcase.py",
                    "tests/test_intake.py",
                    "tests/test_ledger.py",
                    "tests/test_research.py",
                    "tests/test_research_suite.py",
                    "tests/test_forensics.py",
                    "tests/test_forensics_payments.py",
                    "tests/test_advice.py",
                    "tests/test_advice_study.py",
                    "tests/test_rollout_review.py",
                    "tests/test_rollout_oracle.py",
                    "tests/test_rollout_qualification.py",
                    "tests/test_blind.py",
                    "tests/test_blind_drafts.py",
                    "tests/test_distribution.py",
                    "tests/test_field.py",
                    "tests/test_project11.py",
                    "tests/test_adjudication.py",
                    "tests/test_benchmark11.py",
                    "tests/test_doctor11.py",
                    "tests/test_distribution13.py",
                    "tests/test_archive_privacy.py",
                    "tests/test_release134.py",
                    "tests/test_integrity14.py",
                    "tests/test_integrity144.py",
                    "tests/test_blind144.py",
                    "tests/test_delivery144.py",
                    "tests/test_github_demo.py",
                    "tests/test_launch.py",
                    "tests/test_release150.py",
                    "tests/test_instructions150.py",
                    "tests/test_credibility150.py",
                    "tests/test_independent14.py",
                    "tests/test_java14.py",
                    "tests/test_calibration14.py",
                    "tests/test_executions13.py",
                    "tests/test_verification11.py",
                    "tests/test_reports12.py",
                    "tests/test_setup12.py",
                    "tests/test_ai12.py",
                    "tests/test_ai124.py",
                    "tests/test_review124.py",
                    "tests/test_launch124.py",
                    "tests/test_scorecard129.py",
                    "tests/test_evidence129.py",
                    "tests/test_regression129.py",
                    "tests/test_ci_diagnostics.py",
                    "tests/test_browser_matrix.py",
                    *sorted(
                        str(f.relative_to(self.work))
                        for pattern in [
                            "test_suites*.py",
                            "test_systems*.py",
                            "test_history*.py",
                        ]
                        for f in self.work.glob("tests/" + pattern)
                    ),
                    "tests/test_refund_1.py",
                    "-q",
                    f"--junitxml={report}",
                )
                self.totals("pytest")
                print(
                    "Quick mode omits database, production build, browser, Java, mutation, MCP, Redis and recovery checks."
                )
                return
            with self.servers():
                self.step("seed", "sh", "scripts/demo.sh")
                self.results["seed"]["evidence_sha256"] = hashlib.sha256(
                    (self.work / ".local/evidence.zip").read_bytes()
                ).hexdigest()
                self.step("ledger-live", PY, "-m", "assurance.ledger", "run")
                self.step("interop-live", PY, "-m", "assurance.interop", "verify")
                self.step("library", PY, "-m", "assurance.field", "library")
                self.step(
                    "java-regression", PY, "-m", "scripts.regression129", "--verify"
                )
                self.step("history-browser", PY, "-m", "assurance.history", "browser")
                self.step("systems-live", PY, "-m", "assurance.systems", "live")
                self.step("intake-live", PY, "-m", "assurance.intake", "exercise")
                self.step(
                    "pytest",
                    PY,
                    "-m",
                    "pytest",
                    "-q",
                    "-o",
                    "junit_family=xunit1",
                    f"--junitxml={report}",
                )
                self.totals("pytest")
                self.step("java", "sh", "scripts/java.sh")
                self.totals("java")
                self.step("suites-live", PY, "-m", "assurance.suites", "live")
                self.browsers()
                self.step("accessibility", "node", "scripts/accessibility.cjs")
                self.step("contrast", "node", "scripts/contrast.cjs")
                self.step("portable", "node", "scripts/portable.cjs")
                self.step(
                    "portable-contrast", "node", "scripts/contrast.cjs", "--portable"
                )
                self.step("restore", PY, "recover.py")
            self.step("java-mutations", "sh", "scripts/mutations.sh")
            self.step(
                "python-mutations",
                PY,
                "-m",
                "assurance.gates",
                "mutations",
                self.output / "mutations.json",
            )
            self.step("mcp", ".local/bridge/bin/python", "scripts/check_bridge.py")
            self.step("redis", "sh", "scripts/redis-smoke.sh")
            self.step(
                "engineering",
                "sh",
                "scripts/engineering.sh",
                "--verify",
                self.output / "engineering.json",
            )
            self.step(
                "scale",
                PY,
                "-m",
                "assurance.benchmarks",
                "run",
                "--out",
                self.output / "benchmarks.json",
            )
        if self.mode in ("full", "recovery"):
            self.step(
                "recovery",
                PY,
                "-m",
                "assurance.gates",
                "recovery",
                self.output / "recovery.json",
            )

    def retain(self):
        for pattern in (
            "api-server.log",
            "evidence.zip",
            "mcp/audit.jsonl",
        ):
            for path in (self.work / ".local").glob(pattern):
                shutil.copyfile(path, self.output / path.name)
        if (self.work / "test-results").is_dir():
            shutil.copytree(self.work / "test-results", self.output / "test-results")


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument(
        "mode",
        choices=("quick", "browsers", "full", "ci", "recovery"),
        nargs="?",
        default="quick",
    )
    mode = cli.parse_args().mode
    stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%S%fZ")
    output = LOCAL / "verification" / stamp
    output.mkdir(mode=0o700, parents=True)
    print(f"Release Intelligence · {mode} · {output}", flush=True)
    run = None
    passed = False
    try:
        with tempfile.TemporaryDirectory(prefix="ri-check-", dir="/tmp") as temp:
            work = Path(temp).resolve()
            stage(work)
            run = Verification(work, output, mode)
            try:
                run.verify()
                run.active = "cleanup"
            finally:
                run.retain()
        # A failed cleanup must never leave a successful verification record.
        contract.audit({"mode": mode, "checks": run.results, "passed": True}, mode)
        contract.inspect_reports(output, run.results)
        passed = True
    finally:
        payload = {"mode": mode, "passed": passed, "checks": run.results if run else {}}
        if not passed:
            payload["failed_stage"] = run.active if run else "setup"
        (output / "summary.json").write_text(json.dumps(payload, indent=2) + "\n")
        print(
            f"{'PASS' if passed else 'FAILED'} · {output / 'summary.json'}",
            flush=True,
        )


if __name__ == "__main__":
    signal.signal(signal.SIGTERM, signal.default_int_handler)
    try:
        main()
    except Exception:
        if os.environ.get("GITHUB_ACTIONS") != "true":
            raise
        raise SystemExit(
            "Verification failed. See the failure diagnostics for this job."
        ) from None
