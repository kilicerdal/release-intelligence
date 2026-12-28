"""Exercise the demo launcher against a local stand-in, without a Docker daemon."""

import re
import shutil
import stat
import subprocess
from pathlib import Path

import pytest

LAUNCHER = Path(__file__).resolve().parents[1] / "scripts/docker-demo.sh"
VOLUME = "release-intelligence-demo_records"
COMPOSE = "compose --env-file /dev/null -p release-intelligence-demo -f compose.yaml"

# Check that Compose receives the saved value via its environment. Record only
# the public action and port, never the password or the invoking user's settings.
DOCKER = r"""#!/bin/sh
set -eu
case "$*" in
    'compose version') exit 0 ;;
    info) exit "${ENGINE_EXIT:-0}" ;;
    'volume ls --format {{.Name}}')
        printf '%s\n' "${VOLUMES:-}"
        exit "${VOLUME_EXIT:-0}" ;;
    compose\ *)
        test -f compose.yaml
        test -n "$RI_DB_PASSWORD"
        test "$RI_DB_PASSWORD" = "$(cat .local/compose/db-password)"
        case "$*" in *"$RI_DB_PASSWORD"*) exit 71 ;; esac
        printf '%s %s\n' "$RI_DASHBOARD_PORT" "$*" >> "$TRACE"
        exit "${COMPOSE_EXIT:-0}" ;;
    *) exit 72 ;;
esac
"""


def demo(folder):
    checkout = folder / "checkout with spaces"
    scripts = checkout / "scripts"
    scripts.mkdir(parents=True)
    launcher = shutil.copy(LAUNCHER, scripts)
    (checkout / "compose.yaml").touch()
    binary = folder / "docker"
    binary.write_text(DOCKER)
    binary.chmod(0o700)
    trace = folder / "actions"
    trace.touch()
    password = checkout / ".local/compose/db-password"

    def run(*args, **env):
        result = subprocess.run(
            ["/bin/sh", launcher, *args],
            check=False,
            cwd=folder,
            env={
                "PATH": f"{folder}:/usr/bin:/bin",
                "TRACE": str(trace),
                "RI_DB_PASSWORD": "ignored-host-value",
                **env,
            },
            capture_output=True,
            text=True,
            timeout=10,
        )
        output = result.stdout + result.stderr
        assert "ignored-host-value" not in output
        if password.is_file() and (secret := password.read_text().strip()):
            assert secret not in output
            assert secret not in trace.read_text()
        return result

    return run, password, trace


def test_demo_keeps_private_random_password_across_restarts(tmp_path):
    run, password, trace = demo(tmp_path)
    first = run(VOLUMES=VOLUME + "_other")
    assert first.returncode == 0 and "http://127.0.0.1:3000/lab" in first.stdout
    initial = password.read_bytes()
    assert re.fullmatch(rb"[0-9a-f]{48}\n", initial)
    assert stat.S_IMODE(password.stat().st_mode) == 0o600
    assert stat.S_IMODE(password.parent.stat().st_mode) == 0o700
    for action in ("status", "stop", "start"):
        result = run(action, VOLUMES=VOLUME, RI_DASHBOARD_PORT="3900")
        assert result.returncode == 0
        assert password.read_bytes() == initial
    assert result.stdout.splitlines()[0] == "Open http://127.0.0.1:3900/decision"
    assert "http://127.0.0.1:3900/start" in result.stdout
    assert "http://127.0.0.1:3900/lab" in result.stdout
    assert trace.read_text().splitlines() == [
        f"3000 {COMPOSE} up --build --wait",
        f"3900 {COMPOSE} ps",
        f"3900 {COMPOSE} down",
        f"3900 {COMPOSE} up --build --wait",
    ]
    other, other_password, _ = demo(tmp_path / "another")
    assert other().returncode == 0
    assert other_password.read_bytes() != initial


@pytest.mark.parametrize("action", ["start", "status", "stop"])
def test_existing_volume_without_password_is_never_reinitialized(tmp_path, action):
    run, password, trace = demo(tmp_path)
    result = run(action, VOLUMES=f"other_records\n{VOLUME}\nspare")
    assert result.returncode == 1
    assert "Restore .local/compose/db-password" in result.stderr
    assert not password.exists() and not trace.read_bytes()


def test_status_and_stop_before_start_leave_the_checkout_untouched(tmp_path):
    run, password, trace = demo(tmp_path)
    for action in ("status", "stop"):
        result = run(action)
        assert result.returncode == 0 and "No local demo" in result.stdout
    assert not password.parent.exists() and not trace.read_bytes()


@pytest.mark.parametrize("port", ["0", "03000", "-1", "65536", "999999", "80:81"])
def test_invalid_ports_fail_before_startup(tmp_path, port):
    run, password, trace = demo(tmp_path)
    result = run(RI_DASHBOARD_PORT=port)
    assert result.returncode == 2 and "1 to 65535" in result.stderr
    assert not password.exists() and not trace.read_bytes()


@pytest.mark.parametrize("value", ["", "a" * 47, "z" * 48])
def test_corrupt_password_is_rejected_without_echo_or_replacement(tmp_path, value):
    run, password, trace = demo(tmp_path)
    password.parent.mkdir(parents=True)
    password.write_text(value)
    result = run()
    assert result.returncode == 1 and "password file" in result.stderr
    assert password.read_text() == value and not trace.read_bytes()


def test_restored_password_becomes_owner_only_without_replacing_it(tmp_path):
    run, password, _ = demo(tmp_path)
    password.parent.mkdir(parents=True)
    original = "a2" * 24
    password.write_text(original)
    password.chmod(0o644)
    assert run(VOLUMES=VOLUME).returncode == 0
    assert password.read_text() == original
    assert stat.S_IMODE(password.stat().st_mode) == 0o600


@pytest.mark.parametrize("level", ["file", "compose", "local"])
def test_symlinked_password_or_directory_leaves_target_untouched(tmp_path, level):
    run, password, trace = demo(tmp_path)
    paths = {"file": password, "compose": password.parent, "local": password.parents[1]}
    link = paths[level]
    link.parent.mkdir(parents=True, exist_ok=True)
    target = tmp_path / "unrelated"
    if level == "file":
        target.write_text("e1" * 24)
        target.chmod(0o644)
    else:
        target.mkdir()
    link.symlink_to(target)
    result = run()
    assert result.returncode == 1 and "symbolic links" in result.stderr
    assert link.is_symlink() and not trace.read_bytes()
    if level == "file":
        assert target.read_text() == "e1" * 24
        assert stat.S_IMODE(target.stat().st_mode) == 0o644
    else:
        assert not list(target.iterdir())


def test_unavailable_engine_or_volume_list_cannot_initialize_a_demo(tmp_path):
    run, password, trace = demo(tmp_path)
    for error in ("ENGINE_EXIT", "VOLUME_EXIT"):
        result = run(**{error: "1"})
        assert result.returncode != 0
        assert not password.exists() and not trace.read_bytes()


def test_failed_build_does_not_announce_success_or_rotate_password(tmp_path):
    run, password, trace = demo(tmp_path)
    failed = run(COMPOSE_EXIT="17")
    assert failed.returncode == 17 and "http://" not in failed.stdout
    saved = password.read_bytes()
    assert run(VOLUMES=VOLUME).returncode == 0
    assert password.read_bytes() == saved
    assert trace.read_text().splitlines() == [f"3000 {COMPOSE} up --build --wait"] * 2
