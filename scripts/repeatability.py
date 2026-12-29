"""Recount the bounded WebKit experiment or replay it on isolated production builds."""

import argparse
import io
import json
import re
import signal
import subprocess
import tempfile
from contextlib import redirect_stdout
from pathlib import Path
from time import monotonic_ns

from scripts.check_executions import digest, parse, read
from scripts.verify import ROOT, Verification, stage

RECORD = ROOT / "evaluation/publication/repeatability.json"
ORIGINAL = "7449a0b21707846c8c4be145c59e815f2c190528ef1404ad63defa4d610aa4e1"
INTAKE = "app/intake/Intake.tsx"
DEFERRED = "f1e9cfa7cbf40414714f90333edf5678946f7c25f60fd67acb353f2df236cc11"
TRIALS = 6
DRIVER_TIMEOUT = 180
VERSION = re.compile(r"\d{1,4}(?:\.\d{1,4}){1,3}", re.ASCII)
INTAKE_ARMS = ("deferred", "current")
QUEUE_ARMS = ("baseline", "parallel", "reordered")


def former_focus(code):
    # Restore the original navigation methods from ea22799. Check every byte
    # against that commit so a drifting reconstruction cannot stand in for it.
    start = code.index("  function enterStep(")
    end = code.index("  useEffect(", start)
    restored = (
        code[:start]
        + """  function show(t: Ticket) {
    setTicket(t);
    setStep(3);
    history.replaceState(null, "", "/intake?ticket=" + t.id + "#review");
    requestAnimationFrame(() => heading.current?.focus());
  }
  function navigate(index: number) {
    warn("");
    setStep(index);
    history.replaceState(null, "", "/intake#" + steps[index].toLowerCase());
    requestAnimationFrame(() => heading.current?.focus());
  }
"""
        + code[end:]
    )
    if digest(restored.encode()) != DEFERRED:
        raise ValueError("The deferred-focus control differs from ea22799")
    return restored


def fingerprints():
    return {
        "deferredIntake": DEFERRED,
        **{
            name: digest((ROOT / name).read_bytes())
            for name in (
                INTAKE,
                "app/reviews/page.tsx",
                "app/release.tsx",
                "assurance/review_index.py",
                "scripts/repeatability.cjs",
                "scripts/repeatability.py",
            )
        },
    }


def check_file(path):
    raw = read(path)
    archived = digest(raw) == ORIGINAL
    if path.resolve() == RECORD.resolve() and not archived:
        raise ValueError("The original WebKit record changed")
    data = parse(raw)
    sources = fingerprints()
    if archived:
        # Only the byte-identical historical record can reference the earlier
        # instrumentation. Still verify the application and both controls.
        for name in ("scripts/repeatability.py", "scripts/repeatability.cjs"):
            sources[name] = data["sourceSha256"][name]
    check(data, sources=sources)
    return data


class UnexpectedResult(ValueError):
    def __init__(self, journey, expected):
        self.arm = expected["arm"]
        self.trial = expected["trial"]
        super().__init__(
            f"Unexpected {journey} result at {self.arm} trial {self.trial}"
        )


def check(data, *, sources=None):
    version = data.get("browserVersion")
    if not isinstance(version, str) or not VERSION.fullmatch(version):
        raise ValueError("Missing WebKit version")
    expected = {
        "schema": 1,
        "engine": "webkit",
        "browserVersion": version,
        "trialsPerArm": TRIALS,
        "sourceSha256": sources or fingerprints(),
        "intake": [
            {
                "arm": arm,
                "trial": n,
                "focus": "heading" if arm == "deferred" else "repository",
                "retained": arm == "current",
                "warning": True if arm == "current" else None,
            }
            for arm in INTAKE_ARMS
            for n in range(1, TRIALS + 1)
        ],
        "queue": [
            {
                "arm": arm,
                "trial": n,
                "clients": 3 if arm == "parallel" else 1,
                "status": 200,
                "matched": True,
                "restored": True,
                "lateResponse": arm == "reordered",
            }
            for arm in QUEUE_ARMS
            for n in range(1, TRIALS + 1)
        ],
    }
    # JSON distinguishes booleans and integers. No extra fields or retries.
    for key, value in expected.items():
        observed = data.get(key)
        if json.dumps(observed, sort_keys=True) == json.dumps(value, sort_keys=True):
            continue
        if isinstance(value, list) and isinstance(observed, list):
            for required, actual in zip(value, observed, strict=False):
                if json.dumps(required, sort_keys=True) != json.dumps(
                    actual, sort_keys=True
                ):
                    raise UnexpectedResult(key, required)
        raise ValueError(f"Invalid WebKit evidence for {key}")
    if data.keys() != expected.keys():
        raise ValueError("Unexpected WebKit evidence fields")


def valid_values(arm, values):
    """Allow only the small, typed observation vocabulary, even on failure."""
    if not isinstance(values, dict):
        return False
    for name, value in values.items():
        if arm in INTAKE_ARMS:
            if name == "focus" and value in ("heading", "repository", "other"):
                continue
            if name == "warning" and value is None:
                continue
            if name in ("retained", "warning") and type(value) is bool:
                continue
        else:
            if name == "status" and type(value) is int and 100 <= value <= 599:
                continue
            if name == "clients" and type(value) is int and value in (1, 3):
                continue
            if name in ("matched", "restored", "lateResponse") and type(value) is bool:
                continue
        return False
    return True


class Journal:
    """Keep partial rows, including every in-flight client at a barrier."""

    def __init__(self):
        self.versions = {}
        self.drivers = {}
        self.rows = {}
        self.build = "deferred"
        self.reason = "setup"

    def accept(self, event):
        if set(event) != {"arm", "trial", "phase", "values"}:
            raise ValueError("Invalid WebKit event")
        arm, trial = event["arm"], event["trial"]
        phase, values = event["phase"], event["values"]
        arms = ("deferred",) if self.build == "deferred" else ("current", *QUEUE_ARMS)
        if (
            arm not in arms
            or type(trial) is not int
            or not 1 <= trial <= TRIALS
            or not valid_values(arm, values)
        ):
            raise ValueError("Invalid trial")
        key = arm, trial
        row = self.rows.get(key)
        if phase == "navigation" and row is None and not values:
            self.rows[key] = {
                "arm": arm,
                "trial": trial,
                "phase": phase,
                "state": "partial",
                "values": {},
            }
            return
        if not row or row["state"] != "partial":
            raise ValueError("Missing start or repeated trial")
        if phase == "failed" and not values:
            row["state"] = "failed"
            return
        if phase == "complete":
            # A missing or altered result must never be repaired with earlier
            # partial data. Require the final event to stand on its own.
            if any(
                values.get(k) != v or k not in values for k, v in row["values"].items()
            ):
                raise ValueError("Conflicting observations")
            row.update(state="complete", values=values)
            return
        phases = (
            ("focus", "preview")
            if arm in INTAKE_ARMS
            else ("hold", "filter", "release", "identity", "restore")
        )
        if phase not in phases:
            raise ValueError("Unknown trial phase")
        row["phase"] = phase
        row["values"].update(values)

    def ingest(self, stream):
        stream.seek(0)
        ended = False
        for n in range(257):
            line = stream.readline(512)
            if not line:
                return ended
            if n == 256 or ended or not line.endswith(b"\n"):
                raise ValueError("Invalid browser stream")
            event = parse(line)
            if n == 0:
                version = event.get("browserVersion")
                if (
                    set(event) != {"browserVersion"}
                    or not isinstance(version, str)
                    or not VERSION.fullmatch(version)
                ):
                    raise ValueError("Invalid browser version")
                self.versions[self.build] = version
            elif set(event) == {"finished"} and event["finished"] is True:
                ended = True
            else:
                self.accept(event)

    def run_driver(self, work, env, stream, detail):
        # Reap even on timeout so the recorded process result comes from the
        # OS. A driver can exit on its own just as its deadline expires.
        child = None
        started = monotonic_ns()
        try:
            with subprocess.Popen(
                ["node", "scripts/repeatability.cjs", self.build],
                cwd=work,
                env=env,
                stdin=subprocess.DEVNULL,
                stdout=stream,
                stderr=subprocess.DEVNULL,
            ) as child:
                try:
                    child.wait(timeout=DRIVER_TIMEOUT)
                finally:
                    if child.returncode is None:
                        child.kill()
                        child.wait()
            detail["status"] = "signal" if child.returncode < 0 else "exit"
        except subprocess.TimeoutExpired:
            detail["status"] = "timeout"
            raise
        except KeyboardInterrupt:
            detail["status"] = "interrupted"
            raise
        except OSError:
            detail["status"] = "launch-failed" if child is None else "wait-failed"
            raise
        finally:
            detail["elapsedMs"] = (monotonic_ns() - started) // 1_000_000
            code = child.returncode if child is not None else None
            detail["exitCode"] = code if code is not None and code >= 0 else None
            detail["signal"] = -code if code is not None and code < 0 else None

    def observe(self, work, env):
        self.reason = "browser"
        with tempfile.TemporaryFile() as stream:
            detail = {"timeoutMs": DRIVER_TIMEOUT * 1000}
            self.drivers[self.build] = detail
            try:
                self.run_driver(work, env, stream, detail)
            finally:
                # Preserve earlier rows and the original stop reason even if
                # termination tore the final JSON line in the middle.
                try:
                    finished = self.ingest(stream)
                except (OSError, ValueError):
                    detail["stream"] = "invalid"
                else:
                    detail["stream"] = "finished" if finished else "partial"
                    if self.build not in self.versions:
                        detail["stream"] = "empty"
        if detail["exitCode"] != 0 or detail["stream"] != "finished":
            raise ValueError("WebKit driver failed or stopped early")

    def evidence(self, inputs):
        self.reason = "incomplete"
        if (
            set(self.versions) != set(INTAKE_ARMS)
            or len(self.rows) != TRIALS * (len(INTAKE_ARMS) + len(QUEUE_ARMS))
            or any(row["state"] != "complete" for row in self.rows.values())
        ):
            raise ValueError("Incomplete WebKit observations")
        self.reason = "browser-version"
        if self.versions["deferred"] != self.versions["current"]:
            raise ValueError("The controls are not comparable")
        self.reason = "unexpected"

        def rows(arms):
            return [
                {"arm": arm, "trial": trial, **self.rows[arm, trial]["values"]}
                for arm in arms
                for trial in range(1, TRIALS + 1)
            ]

        return {
            "schema": 1,
            "engine": "webkit",
            "browserVersion": self.versions["current"],
            "trialsPerArm": TRIALS,
            "sourceSha256": inputs,
            "intake": rows(INTAKE_ARMS),
            "queue": rows(QUEUE_ARMS),
        }

    def retain(self, inputs):
        directory = ROOT / ".local/webkit-failures"
        if directory.parent.is_symlink() or directory.is_symlink():
            raise OSError("Unsafe private output")
        directory.mkdir(mode=0o700, parents=True, exist_ok=True)
        report = {
            "schema": "ri-webkit-failure-2",
            "passed": False,
            "reason": self.reason,
            "build": self.build,
            "versions": self.versions,
            "drivers": self.drivers,
            "sourceSha256": inputs,
            "observations": list(self.rows.values()),
        }
        with tempfile.NamedTemporaryFile(
            mode="w", dir=directory, prefix="replay-", suffix=".json", delete=False
        ) as output:
            json.dump(report, output, indent=2)
            output.write("\n")
        return Path(output.name).relative_to(ROOT)


def build(arm, journal):
    with tempfile.TemporaryDirectory(dir="/tmp", prefix="ri-replay-") as folder:
        work = Path(folder).resolve()
        stage(work)
        if arm == "deferred":
            source = work / INTAKE
            source.write_text(former_focus(source.read_text()))
        run = Verification(work, work / ".local", "full")
        with run.servers():
            run.step("seed", "sh", "scripts/demo.sh")
            journal.observe(work, run.env)
            journal.reason = "cleanup"


def replay():
    inputs = fingerprints()
    journal = Journal()
    try:
        for arm in INTAKE_ARMS:
            journal.build = arm
            journal.reason = "setup"
            with redirect_stdout(io.StringIO()):
                build(arm, journal)
        evidence = journal.evidence(inputs)
        check(evidence)
        return evidence
    except (
        OSError,
        KeyboardInterrupt,
        subprocess.SubprocessError,
        RuntimeError,
        ValueError,
        TypeError,
        KeyError,
    ) as exc:
        if isinstance(exc, UnexpectedResult):
            journal.rows[exc.arm, exc.trial]["state"] = "unexpected"
            journal.build = "deferred" if exc.arm == "deferred" else "current"
        if isinstance(exc, subprocess.TimeoutExpired):
            journal.reason = "timeout"
        if isinstance(exc, KeyboardInterrupt):
            journal.reason = "interrupted"
        try:
            saved = journal.retain(inputs)
        except OSError:
            raise SystemExit(
                "WebKit replay failed. Private report unavailable."
            ) from None
        raise SystemExit(
            f"WebKit replay failed ({journal.reason}). Private observations in {saved}"
        ) from None


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument(
        "--run",
        action="store_true",
        help="Start two temporary builds and run all 30 observations.",
    )
    mode.add_argument(
        "--check",
        type=Path,
        default=RECORD,
        help="Check a saved replay without starting services.",
    )
    parser.add_argument(
        "--out", type=Path, help="Save the validated replay to a new file."
    )
    args = parser.parse_args()
    if args.out and (not args.run or args.out.exists()):
        parser.error("--out requires --run and an unused path")
    evidence = replay() if args.run else check_file(args.check)
    if args.out:
        with args.out.open("x") as out:
            json.dump(evidence, out, indent=2)
            out.write("\n")
    kept = [
        sum(row["retained"] for row in evidence["intake"] if row["arm"] == arm)
        for arm in ("deferred", "current")
    ]
    queue = evidence["queue"]
    restored = sum(row["matched"] and row["restored"] for row in queue)
    print(
        f"WebKit {evidence['browserVersion']} · first edit retained {kept[0]}/{TRIALS} then {kept[1]}/{TRIALS} · queue {restored}/{len(queue)} across three schedules"
    )


if __name__ == "__main__":
    signal.signal(signal.SIGTERM, signal.default_int_handler)
    main()
