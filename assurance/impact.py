"""Only reviewed edges can transfer a claim of impact. Unknown paths stay open."""

import json
from collections import deque
from fnmatch import fnmatchcase
from pathlib import Path

SOURCE = Path(__file__).with_name("graph.json")


def analyze(changes, requirements, graph=None):
    graph = graph or json.loads(SOURCE.read_text())
    if graph["version"] != 1:
        raise ValueError("Unsupported map version")
    components = graph["components"]
    paths = set()
    for change in changes:
        if change["status"] not in ("added", "modified", "deleted", "renamed"):
            raise ValueError("Unsupported change")
        paths.add(change["path"])
        if change["status"] == "renamed":
            paths.add(change["previous"])
    routes = []
    unknown = []
    docs = []
    by_key = {r[0]: r for r in requirements}
    for path in sorted(paths):
        if not path or path.startswith("/") or ".." in path.split("/"):
            raise ValueError("Expected repository path")
        if path == "README.md" or (path.startswith("docs/") and path.endswith(".md")):
            docs.append(path)
            continue
        queue = deque(
            [
                [name]
                for name, c in sorted(components.items())
                if any(fnmatchcase(path, p) for p in c["paths"])
            ]
        )
        visited = set()
        found = set()
        while queue:
            chain = queue.popleft()
            name = chain[-1]
            if name in visited:
                continue
            visited.add(name)
            component = components[name]
            for key in component["requirements"]:
                if key in found:
                    continue
                found.add(key)
                rule = by_key[key]
                routes.append(
                    {
                        "path": path,
                        "chain": chain,
                        "owner": component["owner"],
                        "requirement": key,
                        "journey": rule[5],
                        "api": rule[6],
                        "tests": rule[7],
                        "basis": "Reviewed",
                        "source": "graph.json",
                    }
                )
            queue.extend(chain + [n] for n in sorted(component["affects"]))
        if not found:
            unknown.append(path)
    affected = sorted({r["requirement"] for r in routes})
    return {
        "routes": routes,
        "unknown": unknown,
        "docs": docs,
        "affected": affected,
        "excluded": sorted(set(by_key) - set(affected)),
    }


def contract(body, status, amount):
    if status != 200 or not isinstance(body, dict):
        return False
    return (
        type(body.get("amount")) is int
        and body["amount"] == amount
        and body.get("state") == "settled"
        and isinstance(body.get("id"), str)
        and bool(body["id"])
    )
