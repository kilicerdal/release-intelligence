"""Exercise reviewed workshop exports on fresh accounts in three native runners."""

import os
import re
import shutil
import socket
import subprocess
import sys
import tempfile
import threading
import time
from contextlib import contextmanager
from pathlib import Path
from xml.etree import ElementTree as ET

import uvicorn
from fastapi import FastAPI

from assurance.intake.evidence import inventory
from assurance.interop.build import TOOLS, java_environment
from bank.api import create_bank

from . import ROOT
from .cases import LANGUAGES, adapt, corrected, outcomes, probes, target


class NativeError(RuntimeError):
    def __init__(self, language, kind, message):
        self.language = language
        self.kind = kind
        super().__init__(f"{language} · {kind} · {message}")


@contextmanager
def providers():
    service = FastAPI()
    for item in probes():
        function = target(item.key) if item.build == "faulty" else corrected
        service.mount("/" + item.name, create_bank(function))
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        listener.listen(64)
        server = uvicorn.Server(
            uvicorn.Config(
                service,
                ws="none",
                log_level="critical",
                lifespan="off",
                proxy_headers=False,
            )
        )
        worker = threading.Thread(
            target=server.run, kwargs={"sockets": [listener]}, daemon=True
        )
        worker.start()
        try:
            for _ in range(300):
                if server.started:
                    break
                if not worker.is_alive():
                    raise RuntimeError("Workshop API failed to start")
                time.sleep(0.01)
            if not server.started:
                raise RuntimeError("Workshop API startup timeout")
            yield listener.getsockname()[1]
        finally:
            server.should_exit = True
            worker.join(timeout=5)
            if worker.is_alive():
                raise RuntimeError("Workshop API did not stop")


def prepare(work, language, port):
    directory = work / language
    directory.mkdir()
    env = {
        k: v
        for k, v in java_environment().items()
        if not k.startswith(
            ("PLAYWRIGHT_", "PYTEST_", "RI_", "NODE_OPTIONS", "MAVEN_ARGS")
        )
    }
    env.update(
        PYTHONPATH=str(ROOT),
        PYTHONDONTWRITEBYTECODE="1",
        PYTHONHASHSEED="0",
        PYTEST_DISABLE_PLUGIN_AUTOLOAD="1",
        NO_PROXY="127.0.0.1,localhost",
        no_proxy="127.0.0.1,localhost",
        FORCE_COLOR="0",
    )
    report = directory / "results.xml"
    if language == "pytest":
        for case in probes():
            (directory / f"test_{case.name}.py").write_text(adapt(case, language, port))
        cmd = [
            sys.executable,
            "-m",
            "pytest",
            "-vv",
            "--tb=long",
            "--color=no",
            "--junitxml=results.xml",
            "--rootdir=.",
            "-c",
            os.devnull,
            ".",
        ]
        reports = [report]
    elif language == "Playwright":
        (directory / "node_modules").symlink_to(
            ROOT / "node_modules", target_is_directory=True
        )
        (directory / "playwright.config.ts").write_text(
            'export default { testDir: ".", outputDir: "./test-results", timeout: 8000, retries: 0, workers: 1, reporter: [["junit", {outputFile:"results.xml", stripANSIControlSequences:true}]] };\n'
        )
        for case in probes():
            (directory / (case.name + ".spec.ts")).write_text(
                adapt(case, language, port)
            )
        # Playwright's request fixture exercises the live API without a browser.
        cmd = [
            str(ROOT / "node_modules/.bin/playwright"),
            "test",
            "--config=playwright.config.ts",
            "--output",
            str(directory / "artifacts"),
        ]
        reports = [report]
    else:
        shutil.copyfile(ROOT / "examples/java/pom.xml", directory / "pom.xml")
        source = directory / "src/test/java/ri"
        source.mkdir(parents=True)
        reports = []
        for case in probes():
            (source / (case.name + "Test.java")).write_text(adapt(case, language, port))
            reports.append(
                directory / "target/surefire-reports" / f"TEST-ri.{case.name}Test.xml"
            )
        cmd = [
            "mvn",
            "-q",
            "-B",
            "-ntp",
            "-o",
            f"-Dmaven.repo.local={TOOLS / 'm2'}",
            "test",
        ]
    return directory, env, cmd, reports


def launch(work, language, port):
    directory, env, cmd, reports = prepare(work, language, port)
    try:
        result = subprocess.run(
            cmd,
            check=False,
            capture_output=True,
            text=True,
            timeout=90,
            cwd=directory,
            env=env,
        )
    except subprocess.TimeoutExpired as exc:
        raise NativeError(
            language, "timeout", "Test runner exceeded its deadline"
        ) from exc
    except OSError as exc:
        raise NativeError(language, "runner", "Test executable unavailable") from exc
    if language == "REST Assured" and set(
        (directory / "target/surefire-reports").glob("TEST-*.xml")
    ) - set(reports):
        raise NativeError(language, "inventory", "Unexpected Surefire results")
    if not all(p.is_file() for p in reports):
        output = result.stdout + result.stderr
        kind = (
            "compile"
            if any(
                msg in output
                for msg in (
                    "COMPILATION ERROR",
                    "SyntaxError",
                    "Compilation failure",
                    "Transform failed",
                )
            )
            else "runner"
        )
        raise NativeError(
            language, kind, "Expected fresh reports for every generated case"
        )
    if result.returncode != 1:
        raise NativeError(language, "runner", "Expected a controlled failing run")
    return reports


def identity(probe, language):
    name = probe.name
    return {
        "pytest": f"test_{name}::test_regression",
        "Playwright": f"{name}.spec.ts::{name}",
        "REST Assured": f"ri.{name}Test::settle",
    }[language]


def assertion_line(probe, language):
    if not probe.assertion:
        return None
    markers = {
        "pytest": {"statuses": "assert actual == ", "balance": "assert actual == "},
        "Playwright": {
            "statuses": "expect(statuses).toEqual(",
            "balance": "expect(result.balance).toBe(",
        },
        "REST Assured": {
            "statuses": "assertEquals(List.of(",
            "balance": 'result.getInt("balance")',
        },
    }
    marker = markers[language][probe.assertion]
    [number] = [
        i
        for i, line in enumerate(adapt(probe, language, 8114).splitlines(), 1)
        if marker in line
    ]
    return number


def check_failure(language, probe, case, failure):
    """Match actual runner diagnostics against the expected source and values."""
    field = probe.assertion
    line = assertion_line(probe, language)
    expected = case["expected"][field]
    observed = case["actual"][field]
    text = failure.text or ""
    message = failure.get("message", "")
    if any(s in message.lower() for s in ("timed out", "timeout of", "timeouterror")):
        raise NativeError(language, "timeout", probe.name)
    if language == "pytest":
        mismatch = f"{{'{field}': {observed}}} != {{'{field}': {expected}}}"
        return (
            f"test_{probe.name}.py:{line}: AssertionError" in text
            and mismatch in message
        )
    if language == "Playwright":
        if f"{probe.name}.spec.ts:{line}:" not in text:
            return False
        if field == "balance":
            return (
                failure.get("type") == "expect.toBe"
                and re.findall(r"^\s*Expected: (\d+)\s*$", text, re.MULTILINE)
                == [str(expected)]
                and re.findall(r"^\s*Received: (\d+)\s*$", text, re.MULTILINE)
                == [str(observed)]
            )
        # Reconstruct both arrays from the textual edit script. Unchanged entries
        # belong to both, which matters for a single status changing on retry.
        before, after = [], []
        array = text.partition("Array [")[2].partition("]")[0]
        for sign, value in re.findall(r"^\s*([+-]?)\s*(\d+),\s*$", array, re.MULTILINE):
            if sign != "+":
                before.append(int(value))
            if sign != "-":
                after.append(int(value))
        return (
            failure.get("type") == "expect.toEqual"
            and before == expected
            and after == observed
        )
    return (
        failure.get("type") == "org.opentest4j.AssertionFailedError"
        and f"{probe.name}Test.java:{line})" in text
        and message == f"expected: <{expected}> but was: <{observed}>"
    )


def parse(language, reports, controls):
    required = {identity(p, language): p for p in probes()}
    observed = {}
    for report in reports:
        content = report.read_text()
        try:
            outcomes_by_name = inventory(content)
        except ValueError as error:
            raise NativeError(
                language, "inventory", "Malformed runner report"
            ) from error
        for test in ET.fromstring(content).iter("testcase"):
            name = test.get("classname") + "::" + test.get("name")
            if name not in required or name in observed:
                raise NativeError(language, "inventory", "Unexpected or duplicate case")
            item = required[name]
            failed = test.find("failure")
            state = outcomes_by_name[name]
            if (
                state == "failure"
                and item.assertion
                and check_failure(language, item, controls[item.key], failed)
            ):
                result = item.assertion
            elif state == "passed" and item.assertion is None:
                result = "passed"
            else:
                raise NativeError(
                    language, "mismatch", f"Unexpected execution result for {item.name}"
                )
            observed[name] = {
                "id": item.name,
                "result": result,
                "line": assertion_line(item, language),
            }
    if set(observed) != set(required):
        raise NativeError(language, "inventory", "Missing cases")
    return [observed[k] for k in required]


def run():
    controls = outcomes()
    with (
        tempfile.TemporaryDirectory(prefix="workshop-", dir="/tmp") as temp,
        providers() as port,
    ):
        return {
            lang: parse(lang, launch(Path(temp), lang, port), controls)
            for lang in LANGUAGES
        }
