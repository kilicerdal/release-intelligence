"""Start the dashboard and publish readiness only after the optional seed finishes."""

import argparse
import fcntl
import os
import signal
import subprocess
import sys
import time
from contextlib import contextmanager, suppress
from pathlib import Path
from urllib.error import URLError
from urllib.request import ProxyHandler, build_opener

from .doctor import demo_checks

PY = ".venv/bin/python"


@contextmanager
def child(*command, **kwargs):
    """Stop only this launcher's process group, including build and seed children."""
    process = subprocess.Popen(command, start_new_session=True, **kwargs)
    try:
        yield process
    finally:
        if process.poll() is None:
            with suppress(ProcessLookupError):
                os.killpg(process.pid, signal.SIGTERM)
            try:
                process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                with suppress(ProcessLookupError):
                    os.killpg(process.pid, signal.SIGKILL)
                process.wait()


def run(*command):
    with child(*command) as process:
        if code := process.wait():
            raise SystemExit(code if code > 0 else 128 - code)


def running(api, web):
    if api.poll() is not None or web.poll() is not None:
        raise RuntimeError(
            "Dashboard stopped unexpectedly. Check .local/api-server.log and the terminal."
        )


def wait_for_services(api, web, backend, site):
    http = build_opener(ProxyHandler({}))
    deadline = time.monotonic() + 30
    for url in (backend + "/revision", site + "/api/revision", site + "/decision"):
        while True:
            running(api, web)
            try:
                with http.open(url, timeout=3) as response:
                    if response.status == 200:
                        break
            except (URLError, TimeoutError, ConnectionError):
                pass
            if time.monotonic() >= deadline:
                raise RuntimeError(
                    "Dashboard startup timed out. Check .local/api-server.log and the terminal."
                )
            time.sleep(0.25)


def launch(root, seed):
    local = root / ".local"
    for name, ok, detail, fix in demo_checks(root, os.environ):
        if not ok:
            raise RuntimeError(f"{name} · {detail}. {fix}")
    api_port = os.getenv("RI_API_PORT") or "8114"
    web_port = os.getenv("RI_WEB_PORT") or "3000"
    site = f"http://127.0.0.1:{web_port}"
    local.mkdir(mode=0o700, exist_ok=True)
    ready = local / "dashboard-ready"
    with (local / "dashboard.lock").open("a") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as exc:
            raise RuntimeError("This checkout already has an active launcher") from exc
        ready.write_text("")
        if not os.getenv("RI_DATABASE_URL"):
            run("sh", "db.sh")
        # Apply additive schema changes before any reader can access old records.
        from analysis_engine import connect

        with connect() as db:
            db.execute((root / "schema.sql").read_text())
        building = local / "build-in-progress"
        if building.exists() or not (root / ".next/BUILD_ID").is_file():
            building.touch()
            run("npm", "run", "build")
            building.unlink()
        with (
            (local / "api-server.log").open("w") as log,
            child(
                PY,
                "-m",
                "uvicorn",
                "server:app",
                "--host",
                "127.0.0.1",
                "--port",
                api_port,
                stdout=log,
                stderr=subprocess.STDOUT,
            ) as api,
            child(
                "node_modules/.bin/next",
                "start",
                "-H",
                os.getenv("WEB_HOST") or "127.0.0.1",
                "-p",
                web_port,
            ) as web,
        ):
            wait_for_services(api, web, f"http://127.0.0.1:{api_port}", site)
            if seed:
                run("sh", "scripts/demo.sh")
            running(api, web)
            try:
                ready.write_text("ready\n")
                print(f"Release Intelligence · {site}/decision", flush=True)
                print(f"Five-minute guide · {site}/start", flush=True)
                while True:
                    running(api, web)
                    time.sleep(0.5)
            finally:
                ready.write_text("")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--seed",
        action="store_true",
        help="Generate fresh synthetic demonstration results",
    )
    args = parser.parse_args()
    signal.signal(signal.SIGTERM, signal.default_int_handler)
    try:
        launch(Path.cwd(), args.seed)
    except KeyboardInterrupt:
        return 0
    except (OSError, RuntimeError) as exc:
        print(f"Unable to start · {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
