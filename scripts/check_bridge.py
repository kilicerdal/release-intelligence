"""Exercise the real MCP stdio transport with a scoped and an unscoped launcher."""

import asyncio
import json
import sys
from pathlib import Path

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client


def verify_content(tool, response, source):
    case = source["case"]
    study = source["study"]
    evidence = source["evidence"]
    expected = {
        "revision": source["revision"],
        "diagnostic": study["request"],
        "gaps": [study["request"]] if study["missing"] else [],
        "fields": evidence["runs"][0]["failed"],
        "link": f"evaluation/v4/observations.json#case-{case}",
    }
    if tool == "get_assessment":
        expected.update(
            case=case,
            artifact=evidence["artifact"],
            status="Needs review"
            if evidence["reproduced"]
            else "Insufficient evidence",
        )
    assert response == expected


async def check(scope):
    examples = json.loads(Path("evaluation/v4/observations.json").read_bytes())[
        "examples"
    ]
    assert {r["case"] for r in examples} == {4, 5, 8, 16}
    assert [r["case"] for r in examples if r["study"]["missing"]] == [4]
    process = StdioServerParameters(
        command=sys.executable,
        args=["-m", "assurance.lab.bridge"],
        env={"RI_MCP_PRINCIPAL": "demo-reviewer", "RI_MCP_PROJECT": scope},
    )
    async with stdio_client(process) as streams, ClientSession(*streams) as c:
        await c.initialize()
        tools = (await c.list_tools()).tools
        assert {t.name for t in tools} == {
            "get_assessment",
            "list_gaps",
            "compare_revisions",
        }
        for t in tools:
            for project in ["northstar", "parcel"]:
                ok = project == scope == "northstar"
                if ok and t.name in ("get_assessment", "list_gaps"):
                    for source in examples:
                        result = await c.call_tool(
                            t.name, {"project": project, "case": source["case"]}
                        )
                        assert not result.isError
                        verify_content(
                            t.name, json.loads(result.content[0].text), source
                        )
                    continue
                args = {"project": project}
                args.update(
                    {"before": 8, "after": 16}
                    if t.name.startswith("compare")
                    else {"case": 8}
                )
                result = await c.call_tool(t.name, args)
                assert result.isError != ok
                if ok:
                    comparison = json.loads(result.content[0].text)
                    assert comparison["added"] == ["debits", "state", "statuses"]
                    assert comparison["removed"] == []
                    assert comparison["links"] == [
                        f"evaluation/v4/observations.json#case-{case}"
                        for case in (8, 16)
                    ]
                else:
                    assert "observations.json" not in result.content[0].text
        assert (
            await c.call_tool("get_assessment", {"project": "northstar", "case": 999})
        ).isError


if __name__ == "__main__":
    for scope in ("northstar", ""):
        asyncio.run(check(scope))
    rows = [
        json.loads(line)
        for line in Path(".local/mcp/audit.jsonl").read_text().splitlines()[-20:]
    ]
    assert len(rows) == 20 and sum(r["granted"] for r in rows) == 9
    assert all(not r["ids"] for r in rows if not r["granted"])
    print("9 scoped reads and 11 denials verified on MCP stdio")
