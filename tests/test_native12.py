"""Interrupt and retry a real supervisor and PostgreSQL cluster in a deep checkout.

Loopback HTTP stand-ins make the interruption deterministic. The full suite also
builds, starts and exercises the real Next.js and FastAPI application separately.
"""

import os
import shutil
import subprocess
import time
from pathlib import Path

from scripts.localdb import SOCKET_FILE, socket_dir
from scripts.verify import environment, ports

ROOT = Path(__file__).resolve().parents[1]


def prepare(base):
    root = base / ("nested review · " * 6) / "project with spaces"
    scripts = root / "scripts"
    scripts.mkdir(parents=True)
    (root / ".venv").symlink_to(ROOT / ".venv", target_is_directory=True)
    for file in ["start.sh", "dashboard.py", "localdb.py", "doctor.py"]:
        shutil.copy(ROOT / "scripts" / file, scripts)
    for file in ["db.sh", "analysis_engine.py"]:
        shutil.copy(ROOT / file, root)
    (root / "schema.sql").write_text(
        "CREATE TABLE IF NOT EXISTS preserved(n integer); INSERT INTO preserved VALUES (17);"
    )
    # First build leaves a partial artifact. Retry must build again before seed.
    binary = root / "node_modules/.bin"
    binary.mkdir(parents=True)
    npm = binary / "npm"
    npm.write_text(
        """#!/bin/sh
set -eu
mkdir -p .next
if [ ! -f .next/BUILD_ID ]; then
  echo partial > .next/BUILD_ID
  exec sleep 60
fi
echo complete > .next/BUILD_ID
printf '{"rewrites":{"afterFiles":[{"source":"/api/:path*","destination":"http://127.0.0.1:%s/:path*"}]}}' "$RI_API_PORT" > .next/routes-manifest.json
"""
    )
    npm.chmod(0o700)
    (root / "uvicorn.py").write_text(
        """import sys
from http.server import BaseHTTPRequestHandler, HTTPServer
class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200)
        self.end_headers()
HTTPServer(('127.0.0.1', int(sys.argv[-1])), Handler).serve_forever()
"""
    )
    web = binary / "next"
    web.write_text('#!/bin/sh\nexec .venv/bin/python uvicorn.py "$@"\n')
    web.chmod(0o700)
    (scripts / "demo.sh").write_text(
        """set -eu
test "$(cat .next/BUILD_ID)" = complete
if [ ! -f .local/seeding ]; then
  echo started > .local/seeding
  exec sleep 60
fi
"""
    )
    api, site = ports()
    env = environment()
    env.update(
        RI_API_PORT=api,
        RI_WEB_PORT=site,
        PYTHONPATH=str(ROOT),
        PATH=str(binary) + os.pathsep + env["PATH"],
    )
    return root, env


def test_deep_checkout_recovers_from_interrupted_build_and_interrupted_seed(tmp_path):
    root, env = prepare(tmp_path)
    log = root / "launcher.log"
    ready = root / ".local/dashboard-ready"
    host = socket_dir(root)
    assert host.parent == Path("/tmp") and not host.exists()

    def launch_until(marker, value):
        with log.open("a") as trace:
            child = subprocess.Popen(
                ["sh", "scripts/start.sh", "--seed"],
                cwd=root,
                env=env,
                stdout=trace,
                stderr=subprocess.STDOUT,
            )
            try:
                for _ in range(500):
                    if marker.is_file() and marker.read_text().strip() == value:
                        break
                    assert child.poll() is None, log.read_text()
                    time.sleep(0.05)
                else:
                    raise AssertionError(log.read_text())
                assert (host / SOCKET_FILE).is_socket()
                assert host.stat().st_mode & 0o777 == 0o700
                if marker != ready:
                    assert not ready.read_bytes()
            finally:
                if child.poll() is None:
                    child.terminate()
                    child.wait(timeout=15)
        assert not ready.read_bytes()

    def run(*command):
        subprocess.run(command, cwd=root, env=env, timeout=30, check=True)

    try:
        launch_until(root / ".next/BUILD_ID", "partial")
        assert (root / ".local/build-in-progress").exists()
        launch_until(root / ".local/seeding", "started")
        assert not (root / ".local/build-in-progress").exists()
        launch_until(ready, "ready")
        output = log.read_text()
        assert output.index("/decision") < output.index("/start")
        # All three startups applied the schema to the same native cluster.
        run("sh", "db.sh", "stop")
        assert not host.exists()
        run("sh", "db.sh")
        run(
            ".venv/bin/python",
            "-c",
            'from analysis_engine import connect\nwith connect() as db: assert db.execute("SELECT n FROM preserved").fetchall()==[(17,)]*3',
        )
    finally:
        if (root / ".local/pg/postmaster.pid").is_file():
            run("sh", "db.sh", "stop")
    assert not host.exists()
