"""Startup checks that run before the production build or database is installed."""

import json
import os
import socket
import subprocess
from pathlib import Path

import pytest

from scripts import doctor, localdb


def diagnostic(root, **env):
    return {row[0]: row[1:] for row in doctor.demo_checks(root, env)}


def test_socket_threshold_counts_bytes_and_uses_a_distinct_short_name():
    def root(size):
        length = len(os.fsencode("/.local/pg/" + localdb.SOCKET_FILE))
        return Path("/") / ("a" * (size - length - 1))

    short = root(103)
    assert len(os.fsencode(short / ".local/pg" / localdb.SOCKET_FILE)) == 103
    assert localdb.socket_dir(short) == short / ".local/pg"
    deep = root(104)
    unicode_path = Path("/") / ("ó" * len(short.name))
    for path in (deep, unicode_path, Path("/tmp/with,comma")):
        host = localdb.socket_dir(path)
        assert host.parent == Path("/tmp")
        assert len(os.fsencode(host / localdb.SOCKET_FILE)) <= 103
        assert host == localdb.socket_dir(path)
        assert host != localdb.socket_dir(path / "copy")


def test_deep_path_check_is_read_only_and_rejects_socket_substitution(tmp_path):
    root = tmp_path / ("Review folder " * 9)
    root.mkdir()
    host = localdb.socket_dir(root)
    result = diagnostic(root)
    assert "short socket" in result["PostgreSQL path"][1]
    assert not host.exists() and not (root / ".local").exists()
    host.symlink_to(root)
    try:
        assert not diagnostic(root)["PostgreSQL path"][0]
        with pytest.raises(ValueError, match="private"):
            localdb.socket_dir(root)
    finally:
        host.unlink()


def test_detects_conflicting_demo_ports_and_leaves_listener_running(tmp_path):
    with socket.socket() as busy:
        busy.bind(("127.0.0.1", 0))
        busy.listen()
        port = str(busy.getsockname()[1])
        data = diagnostic(
            tmp_path, RI_WEB_PORT=port, RI_API_PORT="8115" if port != "8115" else "8116"
        )
        assert not data["Web port"][0]
        assert "RI_WEB_PORT" in data["Web port"][2]
        assert busy.getsockname()[1] == int(port)
    shared = diagnostic(tmp_path, RI_WEB_PORT=port, RI_API_PORT=port)
    assert not shared["Web port"][0] and not shared["API port"][0]


@pytest.mark.parametrize("invalid", ["0", "65536", "-1", " 80", "08114", "１２"])
def test_malformed_port_never_echoes_input(tmp_path, invalid):
    row = diagnostic(tmp_path, RI_API_PORT=invalid)["API port"]
    assert not row[0]
    assert row[1] == "expected a decimal port from 1 to 65535"


def test_isolated_verification_ignores_real_demo_ports(monkeypatch):
    monkeypatch.setenv("RI_API_PORT", "0")
    monkeypatch.setattr(doctor, "probe", lambda *args: "")
    normal = doctor.inspect()
    local = doctor.inspect(isolated=True)
    assert any(r["name"] == "API port" and not r["ok"] for r in normal["checks"])
    assert not any(r["name"] == "API port" for r in local["checks"])
    assert local["isolated"] and not normal["isolated"]


def test_stale_or_damaged_production_rewrite_has_actionable_repair(tmp_path):
    build = tmp_path / ".next"
    build.mkdir()
    (build / "BUILD_ID").write_text("prior build")
    path = build / "routes-manifest.json"
    for raw in ("{}", "invalid"):
        path.write_text(raw)
        assert not diagnostic(tmp_path)["Built API route"][0]
    route = {"source": "/api/:path*", "destination": "http://127.0.0.1:8114/:path*"}
    path.write_text(json.dumps({"rewrites": {"afterFiles": [route]}}))
    assert diagnostic(tmp_path)["Built API route"][0]
    bad = diagnostic(tmp_path, RI_API_PORT="8115")["Built API route"]
    assert not bad[0] and "npm run build" in bad[2]


def test_interrupted_initdb_cannot_publish_a_partial_cluster(tmp_path, monkeypatch):
    def fake(cmd, **kwargs):
        stage = Path(cmd[2])
        stage.mkdir()
        (stage / "PG_VERSION").write_text("17")
        if interrupt:
            raise subprocess.CalledProcessError(130, cmd)

    monkeypatch.setattr(subprocess, "run", fake)
    data = tmp_path / "deep checkout with spaces" / ".local" / "pg"
    data.parent.mkdir(parents=True)
    interrupt = True
    with pytest.raises(subprocess.CalledProcessError):
        localdb.initialize(data)
    assert not list(data.parent.iterdir())
    interrupt = False
    localdb.initialize(data)
    assert (data / "PG_VERSION").is_file()


def test_existing_unknown_data_survives_a_retry(tmp_path):
    data = tmp_path / ".local/pg"
    data.mkdir(parents=True)
    (data / "note").write_text("keep me")
    with pytest.raises(ValueError, match="kept intact"):
        localdb.manage(tmp_path)
    assert (data / "note").read_text() == "keep me"
