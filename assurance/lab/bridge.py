"""Offline MCP server for a read-only, synthetic assessment export. Run with requirements-mcp.txt."""

import hashlib
import json
import os
from datetime import UTC, datetime
from pathlib import Path

from mcp.server.mcpserver import MCPServer
from mcp.server.mcpserver.exceptions import ToolError

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "evaluation/v4.1"
server = MCPServer("Release Intelligence")
# The trusted launcher sets one fixed principal and scope per process.
PROJECT = os.getenv("RI_MCP_PROJECT", "")
PRINCIPAL = os.getenv("RI_MCP_PRINCIPAL", "")


def read(tool, project, ids):
    granted = False
    try:
        if not PRINCIPAL or project != "northstar" or PROJECT != project:
            raise ToolError("Outside scope")
        raw = (DATA / "bridge.json").read_bytes()
        manifest = json.loads((DATA / "manifest.json").read_bytes())
        source = (ROOT / "evaluation/v4/manifest.json").read_bytes()
        if (
            hashlib.sha256(raw).hexdigest() != manifest["bridge.json"]
            or hashlib.sha256(source).hexdigest() != manifest["source_v4"]
            or hashlib.sha256(
                (ROOT / "evaluation/v4/observations.json").read_bytes()
            ).hexdigest()
            != json.loads(source)["observations.json"]
        ):
            raise ValueError("Snapshot changed")
        project_data = json.loads(raw)[project]
        if not all(str(i) in project_data for i in ids):
            raise ToolError("Unknown snapshot")
        granted = True
        return [project_data[str(i)] for i in ids]
    finally:
        audit = ROOT / ".local/mcp/audit.jsonl"
        audit.parent.mkdir(exist_ok=True, parents=True, mode=0o700)
        with audit.open("a") as stream:
            stream.write(
                json.dumps(
                    {
                        "time": datetime.now(UTC).isoformat(),
                        "actor": PRINCIPAL,
                        "tool": tool,
                        "project": PROJECT,
                        "ids": ids if granted else [],
                        "granted": granted,
                    }
                )
                + "\n"
            )


@server.tool()
def get_assessment(project: str, case: int) -> dict:
    """Read a synthetic assessment and its evidence pointer."""
    return read("get_assessment", project, [case])[0]


@server.tool()
def list_gaps(project: str, case: int) -> dict:
    """Distinguish the requested diagnostic from missing tests and failed fields."""
    row = read("list_gaps", project, [case])[0]
    return {k: row[k] for k in ("revision", "diagnostic", "gaps", "fields", "link")}


@server.tool()
def compare_revisions(project: str, before: int, after: int) -> dict:
    """Compare the outstanding fields on two synthetic revisions."""
    a, b = read("compare_revisions", project, [before, after])
    return {
        "before": a["revision"],
        "after": b["revision"],
        "added": sorted(set(b["fields"]) - set(a["fields"])),
        "removed": sorted(set(a["fields"]) - set(b["fields"])),
        "links": [a["link"], b["link"]],
    }


if __name__ == "__main__":
    server.run(transport="stdio")
