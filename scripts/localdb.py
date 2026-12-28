"""Locate and manage the native PostgreSQL server without exposing a TCP port."""

import fcntl
import hashlib
import os
import shlex
import signal
import stat
import subprocess
import sys
import tempfile
from contextlib import suppress
from pathlib import Path

SOCKET_FILE = ".s.PGSQL.5432"
# Darwin reserves one byte of sun_path for NUL. Keep the same safe bound on Linux.
SOCKET_LIMIT = 103


def _private(folder):
    try:
        info = folder.lstat()
    except FileNotFoundError:
        return
    if (
        not stat.S_ISDIR(info.st_mode)
        or info.st_uid != os.geteuid()
        or stat.S_IMODE(info.st_mode) != 0o700
    ):
        raise ValueError("The socket folder must be a private, owner-only directory")


def socket_dir(root):
    """Clients and pg_ctl must select exactly the same per-checkout directory."""
    data = root / ".local/pg"
    # Commas separate multiple hosts in libpq and PostgreSQL's socket list.
    if len(os.fsencode(data / SOCKET_FILE)) <= SOCKET_LIMIT and "," not in str(data):
        return data
    identity = hashlib.sha256(os.fsencode(root)).hexdigest()[:24]
    short = Path("/tmp") / f"ri-pg-{os.geteuid()}-{identity}"
    _private(short)
    return short


def plan(root):
    local = root / ".local"
    data = local / "pg"
    if local.is_symlink() or data.is_symlink():
        raise ValueError(".local and .local/pg must be real directories")
    for path in (local, data):
        if path.exists() and not path.is_dir():
            raise ValueError("A file occupies a required PostgreSQL directory")
    if data.exists() and not (data / "PG_VERSION").is_file() and any(data.iterdir()):
        raise ValueError("Unrecognized data in .local/pg, kept intact")
    host = socket_dir(root)
    for path in [local, data, host]:
        target = path if path.exists() else path.parent
        if target.exists() and not os.access(target, os.W_OK | os.X_OK):
            raise ValueError("The PostgreSQL data or socket folder is not writable")
    return host


def initialize(data):
    # The cluster becomes visible only after the final initdb fsync. A failed
    # initialization cannot leave a PG_VERSION that looks ready on retry.
    with tempfile.TemporaryDirectory(dir=data.parent, prefix="pg-init-") as stage:
        cluster = Path(stage) / "cluster"
        subprocess.run(
            [
                "initdb",
                "-D",
                cluster,
                "-U",
                "reviewer",
                "--auth-local=trust",
                "--auth-host=reject",
                "--locale=C",
                "-E",
                "UTF8",
            ],
            check=True,
        )
        cluster.rename(data)


def manage(root, *, stop=False):
    data = root / ".local/pg"
    if data.parent.is_symlink() or data.is_symlink():
        raise ValueError(".local and .local/pg must be real directories")
    data.parent.mkdir(mode=0o700, exist_ok=True)
    with (data.parent / "postgres.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        host = plan(root)
        ctl = ["pg_ctl", "-D", "pg"]
        if stop:
            subprocess.run([*ctl, "stop"], cwd=data.parent, check=True)
            if host != data:
                with suppress(FileNotFoundError):
                    host.rmdir()
            return
        if not (data / "PG_VERSION").is_file():
            initialize(data)
        state = subprocess.run([*ctl, "status"], check=False, cwd=data.parent)
        if state.returncode == 0:
            return
        # Exit 3 means a valid cluster with no active server.
        if state.returncode != 3:
            state.check_returncode()
        if host != data:
            host.mkdir(mode=0o700, exist_ok=True)
            _private(host)
            print(
                "PostgreSQL · using a private short socket for this checkout",
                flush=True,
            )
        subprocess.run(
            [
                *ctl,
                "-l",
                "pg/log",
                "-o",
                f"-h '' -p 5432 -k {shlex.quote(str(host))}",
                "start",
            ],
            cwd=data.parent,
            check=True,
        )


if __name__ == "__main__":
    if sys.argv[1:] not in ([], ["start"], ["stop"]):
        sys.exit("Usage: sh db.sh [start|stop]")
    signal.signal(signal.SIGTERM, signal.default_int_handler)
    try:
        manage(Path.cwd(), stop=sys.argv[1:] == ["stop"])
    except (OSError, ValueError, subprocess.CalledProcessError) as exc:
        sys.exit(f"PostgreSQL setup failed · {exc}")
    except KeyboardInterrupt:
        sys.exit(130)
