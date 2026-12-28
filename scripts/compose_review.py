"""Boot the production Compose services twice in one disposable project."""

import json
import os
import re
import secrets
import subprocess
import time
from http.client import HTTPConnection, HTTPException
from pathlib import Path

import yaml

from analysis_engine import digest

ROOT = Path(__file__).resolve().parents[1]
LIMIT = 2 * 1024 * 1024


class ComposeFailure(Exception):
    """Only fixed phase names can appear in a public diagnostic."""


def require(condition, phase):
    if not condition:
        raise ComposeFailure(phase)


def check_recipe(recipe):
    """Protect the project boundary before any start or volume removal."""
    services = recipe["services"]
    web, db = services["dashboard"], services["db"]
    common = {"healthcheck", "environment"}
    require(
        set(recipe) == {"name", "services", "volumes"}
        and recipe["volumes"] == {"records": {}}
        and set(services) == {"dashboard", "db"}
        and set(web) == common | {"build", "depends_on", "ports", "init"}
        and web["build"] == "."
        and web["ports"] == ["127.0.0.1:${RI_DASHBOARD_PORT:-3000}:3000"]
        and set(db) == common | {"volumes", "image"}
        and db["volumes"] == ["records:/var/lib/postgresql/data"]
        and db["image"].startswith("postgres:")
        and all(
            service["healthcheck"]["test"][0] == "CMD-SHELL"
            and not service["healthcheck"].get("disable")
            for service in services.values()
        ),
        "isolated Compose configuration",
    )


def fetch(port, path, kind):
    # A direct socket keeps requests off system proxies and refuses redirects.
    for attempt in range(6):
        client = HTTPConnection("127.0.0.1", port, timeout=4)
        try:
            client.request("GET", path, headers={"Accept": kind})
            with client.getresponse() as response:
                require(
                    response.status == 200
                    and response.headers.get_content_type() == kind,
                    "dashboard response",
                )
                body = response.read(LIMIT + 1)
                require(0 < len(body) <= LIMIT, "dashboard response size")
                return json.loads(body) if kind == "application/json" else body
        except (HTTPException, OSError):
            # A VM can announce container health just before port forwarding.
            if attempt == 5:
                raise ComposeFailure("dashboard connection") from None
            time.sleep(0.5)
        finally:
            client.close()


def probe(address, revision, previous):
    location = re.fullmatch(r"127\.0\.0\.1:([1-9][0-9]{0,4})", address)
    require(location and int(location[1]) <= 65535, "loopback binding")
    port = int(location[1])
    for path, title in (
        ("/decision", b"Release decision"),
        ("/challenge", b"Release workshop"),
    ):
        require(title in fetch(port, path, "text/html"), "dashboard HTML")
    require(
        fetch(port, "/api/revision", "application/json") == revision, "loaded revision"
    )
    report = fetch(port, "/api/assessment", "application/json")
    latest = report["id"]
    require(
        type(latest) is int
        and latest > 0
        and report["project"] == "northstar"
        and report["revision"] == revision
        and report["valid"] is True
        and report["archived"] is False
        and report["current_run"] == latest,
        "current seed",
    )
    if previous is not None:
        saved = fetch(port, f"/api/assessment?run={previous}", "application/json")
        require(
            latest > previous
            and saved["id"] == previous
            and saved["archived"] is True
            and saved["current_run"] == latest
            and saved["project"] == "northstar"
            and saved["revision"] == revision
            and saved["valid"] is True,
            "persisted assessment",
        )
    return latest


def run():
    project = "ri-review-" + secrets.token_hex(10)
    env = {
        key: os.environ[key]
        for key in ("PATH", "HOME", "DOCKER_CONFIG", "DOCKER_HOST", "DOCKER_CONTEXT")
        if key in os.environ
    }
    # Docker selects an ephemeral loopback port. The password stays off argv.
    env.update(RI_DB_PASSWORD=secrets.token_hex(24), RI_DASHBOARD_PORT="0")

    def docker(phase, *args, timeout=30, read=False):
        try:
            result = subprocess.run(
                ["docker", *args],
                cwd=ROOT,
                env=env,
                stdin=subprocess.DEVNULL,
                stdout=subprocess.PIPE if read else subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                check=True,
                timeout=timeout,
            )
            return result.stdout.decode().strip() if read else None
        except (OSError, subprocess.SubprocessError, UnicodeError):
            raise ComposeFailure(phase) from None

    def compose(phase, *args, **options):
        return docker(
            phase,
            "compose",
            "--env-file",
            os.devnull,
            "-p",
            project,
            "-f",
            "compose.yaml",
            *args,
            **options,
        )

    try:
        recipe = ROOT / "compose.yaml"
        require(not recipe.is_symlink(), "Compose file")
        check_recipe(yaml.safe_load(recipe.read_bytes()))
        revision = digest()
        endpoint = env.get("DOCKER_HOST")
        if not endpoint or env.get("DOCKER_CONTEXT"):
            endpoint = docker(
                "local Docker engine",
                "context",
                "inspect",
                "--format",
                "{{.Endpoints.docker.Host}}",
                read=True,
            )
        require(endpoint.startswith("unix:///"), "local Docker socket")
        compose("Compose configuration", "config", "--quiet")
        for resource in ("container", "network", "volume"):
            existing = docker(
                "project isolation",
                resource,
                "ls",
                "-aq" if resource == "container" else "-q",
                "--filter",
                f"label=com.docker.compose.project={project}",
                read=True,
            )
            require(not existing, "project isolation")
        require(
            not docker(
                "volume isolation",
                "volume",
                "ls",
                "-q",
                "--filter",
                f"name=^{project}_records$",
                read=True,
            ),
            "volume isolation",
        )
        previous = None
        try:
            compose("image build", "build", "dashboard", timeout=900)
            for phase in ("startup", "restart"):
                compose(
                    phase,
                    "up",
                    "--no-build",
                    "--wait",
                    "--wait-timeout",
                    "180",
                    timeout=300,
                )
                compose(
                    "runtime dependencies",
                    "exec",
                    "-T",
                    "dashboard",
                    "sh",
                    "-ec",
                    "test -s .next/BUILD_ID && node --version && .venv/bin/python -m pip check",
                )
                address = compose(
                    "published port", "port", "dashboard", "3000", read=True
                )
                previous = probe(address, revision, previous)
                if phase == "startup":
                    compose("graceful stop", "down", "--timeout", "20", timeout=90)
        finally:
            compose(
                "cleanup",
                "down",
                "--timeout",
                "20",
                "--volumes",
                "--rmi",
                "local",
                timeout=100,
            )
    except (
        OSError,
        ValueError,
        LookupError,
        TypeError,
        AttributeError,
        yaml.YAMLError,
    ):
        raise ComposeFailure("configuration or evidence") from None


if __name__ == "__main__":
    try:
        run()
    except ComposeFailure as exc:
        raise SystemExit(f"Compose review failed during {exc}.") from None
    print(
        "Compose passed · dashboard and API healthy · new seed and prior assessment verified after restart"
    )
