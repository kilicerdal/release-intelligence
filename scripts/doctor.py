"""Local prerequisite checks. No installs, remote requests or database access."""

import argparse
import json
import os
import re
import shutil
import socket
import subprocess
import sys
from pathlib import Path

if __package__:
    from . import localdb
else:
    import localdb

ROOT = Path(__file__).resolve().parents[1]


def probe(command, env):
    """Bound output and keep machine-specific paths and raw errors private."""
    try:
        run = subprocess.run(
            command,
            capture_output=True,
            text=True,
            check=True,
            cwd=ROOT,
            timeout=12,
            env=env,
        )
        return (run.stdout or run.stderr).strip()
    except (OSError, subprocess.SubprocessError, UnicodeError):
        return ""


def version(output):
    match = re.search(r"\b(?:v)?(\d+)\.(\d+)(?:\.(\d+))?", output)
    return tuple(int(n or 0) for n in match.groups()) if match else ()


def browser_installed(listing, folder):
    for line in listing.splitlines():
        if line.strip().startswith("Install location:"):
            path = Path(line.split(":", 1)[1].strip())
            if (
                re.fullmatch(re.escape(folder) + r"-[0-9]+", path.name)
                and (path / "INSTALLATION_COMPLETE").is_file()
            ):
                return True
    return False


def demo_checks(root, env):
    """Inspect the actual demo targets without creating data or sending requests."""
    local = root / ".local"
    writable = (
        not local.is_symlink()
        and (not local.exists() or local.is_dir())
        and os.access(local if local.exists() else root, os.W_OK | os.X_OK)
    )
    yield (
        "Checkout path",
        writable,
        "writable" if writable else "invalid or read-only",
        "Use a writable checkout with a real .local directory",
    )
    if not env.get("RI_DATABASE_URL"):
        try:
            host = localdb.plan(root)
            home = "private short socket" if host != local / "pg" else "checkout socket"
            length = len(os.fsencode(host / localdb.SOCKET_FILE))
            yield "PostgreSQL path", True, f"{home}, {length} bytes", ""
        except (ValueError, OSError) as error:
            reason = str(error) if isinstance(error, ValueError) else "unavailable"
            yield (
                "PostgreSQL path",
                False,
                reason,
                "Check ownership and saved data before restarting. See docs/OPERATIONS.md",
            )

    api, web = env.get("RI_API_PORT") or "8114", env.get("RI_WEB_PORT") or "3000"
    for label, value, key in [("API", api, "RI_API_PORT"), ("Web", web, "RI_WEB_PORT")]:
        conflict = ""
        if not re.fullmatch(r"[1-9][0-9]{0,4}", value) or int(value) > 65535:
            conflict = "expected a decimal port from 1 to 65535"
        elif api == web:
            conflict = "API and web ports must differ"
        else:
            try:
                with socket.socket() as listener:
                    # Match uvicorn and Node on a recent stop with sockets in TIME_WAIT.
                    listener.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
                    listener.bind(("127.0.0.1", int(value)))
            except OSError:
                conflict = f"{value} in use or unavailable"
        yield (
            f"{label} port",
            not conflict,
            conflict or f"{value} available",
            f"Check for a running demo or set {key} to a different port"
            + (". Rebuild with that API port if needed" if label == "API" else ""),
        )

    # The Next.js proxy is fixed at build time. A stale rewrite can point the UI
    # at a different local API even if both requested ports are available.
    if (root / ".next/BUILD_ID").is_file() and not (
        local / "build-in-progress"
    ).exists():
        try:
            manifest = json.loads((root / ".next/routes-manifest.json").read_text())
            routes = manifest["rewrites"]["afterFiles"]
            destinations = [
                r["destination"] for r in routes if r["source"] == "/api/:path*"
            ]
            matches = destinations == [f"http://127.0.0.1:{api}/:path*"]
        except (OSError, KeyError, TypeError, ValueError):
            matches = False
        yield (
            "Built API route",
            matches,
            "matches" if matches else "missing or wrong port",
            "Set RI_API_PORT for both build and launch, then run npm run build",
        )


def inspect(full=False, *, isolated=False):
    rows = []
    tools = ROOT / ".local/tools"
    env = os.environ.copy()
    jdk = tools / "amazon-corretto-21.jdk/Contents/Home"
    if (jdk / "bin/javac").is_file():
        env["JAVA_HOME"] = str(jdk)
    entries = [tools / "apache-maven-3.9.11/bin", tools / "redis-8.12.2/src"]
    if env.get("JAVA_HOME"):
        entries.append(Path(env["JAVA_HOME"]) / "bin")
    env["PATH"] = os.pathsep.join([*map(str, entries), env.get("PATH", "")])
    env.update(
        NEXT_TELEMETRY_DISABLED="1",
        PIP_DISABLE_PIP_VERSION_CHECK="1",
        npm_config_offline="true",
    )

    def add(name, ok, detail, fix):
        rows.append(
            {
                "name": name,
                "ok": bool(ok),
                "observed": detail,
                "next": "" if ok else fix,
            }
        )

    def binary(name, command, minimum, fix, major=False):
        v = version(probe(command, env))
        add(
            name,
            v >= minimum and (not major or v[0] == minimum[0]),
            ".".join(map(str, v)) or "unavailable",
            fix,
        )

    launcher = ROOT / "ri"
    if launcher.is_symlink() or not launcher.is_file():
        add(
            "CLI launcher",
            False,
            "unavailable",
            "Restore the regular ri file from the reviewed source",
        )
    else:
        ready = os.access(launcher, os.X_OK)
        add(
            "CLI launcher",
            ready,
            "executable" if ready else "not executable",
            "From the trusted source root run chmod u+x ./ri, then retry ./ri doctor",
        )
    py = ROOT / ".venv/bin/python"
    binary(
        "Python environment",
        [py, "-V"],
        (3, 13),
        "Create .venv with python3.13 -m venv .venv",
    )
    check = probe(
        [
            py,
            "-I",
            "-c",
            """import importlib.metadata as m
from pathlib import Path
print("match" if all(m.version(key)==v for key,v in [line.split("==") for line in Path("requirements.txt").read_text().splitlines() if line.strip() and not line.startswith("#")]) else "drift")""",
        ],
        env,
    )
    add(
        "Python dependencies",
        check == "match",
        check if check in ("match", "drift") else "unavailable",
        ".venv/bin/python -m pip install -r requirements.txt",
    )
    binary("Node.js", ["node", "--version"], (24,), "Use Node.js 24", major=True)
    binary("npm", ["npm", "--version"], (10,), "Install npm with Node.js 24")
    binary("Git", ["git", "--version"], (2, 38), "Use Git 2.38 or newer")
    packages = json.loads((ROOT / "package.json").read_text())
    modules = {**packages["dependencies"], **packages["devDependencies"]}
    missing = []
    for name, want in modules.items():
        try:
            found = json.loads(
                (ROOT / "node_modules" / name / "package.json").read_text()
            ).get("version")
        except (ValueError, AttributeError, OSError):
            found = None
        if found != want:
            missing.append(name)
    add(
        "Node dependencies",
        not missing,
        "Check " + ", ".join(missing)
        if missing
        else f"{len(modules)} direct pins match",
        "npm ci",
    )
    if not isolated:
        for row in demo_checks(ROOT, env):
            add(*row)
    if full:
        for name in (
            "initdb",
            "pg_ctl",
            "pg_dump",
            "pg_restore",
            "curl",
            "redis-server",
        ):
            have = shutil.which(name, path=env["PATH"]) is not None
            add(
                name,
                have,
                "available" if have else "missing",
                f"Add {name} to PATH. See docs/VERIFY.md",
            )
        binary(
            "Java compiler",
            ["javac", "-version"],
            (17,),
            "Install JDK 21 and set JAVA_HOME",
        )
        binary(
            "Maven", ["mvn", "-version"], (3, 8), "Use Maven 3.9 with a supported JDK"
        )
        bridge = probe(
            [ROOT / ".local/bridge/bin/python", "-I", "-c", "import mcp; print('ok')"],
            env,
        )
        add(
            "MCP environment",
            bridge == "ok",
            "installed" if bridge == "ok" else "missing",
            "Create .local/bridge and install requirements-mcp.txt",
        )
        listing = probe(
            [
                "node",
                "node_modules/playwright/cli.js",
                "install",
                "--dry-run",
                "chromium",
                "firefox",
                "webkit",
                "--only-shell",
            ],
            env,
        )
        for key, folder in [
            ("chromium", "chromium_headless_shell"),
            ("firefox", "firefox"),
            ("webkit", "webkit"),
        ]:
            found = browser_installed(listing, folder)
            add(
                key,
                found,
                "expected build present" if found else "missing",
                "npx playwright install chromium firefox webkit --only-shell",
            )
        add(
            "PostgreSQL user",
            os.geteuid() != 0,
            "non-root" if os.geteuid() else "root",
            "Run verification as a normal user",
        )
    return {
        "profile": "full" if full else "quick",
        "isolated": isolated,
        "ready": all(row["ok"] for row in rows),
        "checks": rows,
    }


def main(argv=None):
    args = argparse.ArgumentParser(description=__doc__)
    args.add_argument(
        "--full",
        action="store_true",
        help="Also inspect database, browser and integration tools",
    )
    args.add_argument(
        "--check", action="store_true", help="Print only failures and the final result"
    )
    args.add_argument(
        "--json", action="store_true", help="Produce a machine-readable report"
    )
    args.add_argument(
        "--isolated",
        action="store_true",
        help="For disposable verification only, omit this checkout's demo paths and ports",
    )
    options = args.parse_args(argv)
    result = inspect(options.full, isolated=options.isolated)
    if options.json:
        print(json.dumps(result, indent=2))
    else:
        for row in result["checks"]:
            if not options.check or not row["ok"]:
                print(
                    ("OK" if row["ok"] else "MISSING")
                    + " · "
                    + row["name"]
                    + " · "
                    + row["observed"]
                )
                if row["next"]:
                    print("  " + row["next"])
        print(
            result["profile"].title()
            + " prerequisites · "
            + ("ready" if result["ready"] else "needs attention")
        )
    return int(not result["ready"])


if __name__ == "__main__":
    sys.exit(main())
