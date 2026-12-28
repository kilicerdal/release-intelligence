"""A clean Git merge can violate the business invariant across channels."""

import itertools
import json

from .gitstore import build, git, resolve

CHANNELS = ("wallet", "portal")
PRINCIPAL = 10000


def refund(active, guard):
    """Both channels see the original payment until the guard is deployed."""
    available = PRINCIPAL
    receipts = []
    for channel, amount in zip(CHANNELS, (6000, 5000), strict=True):
        if channel not in active:
            continue
        ok = amount <= (available if guard else PRINCIPAL)
        if ok:
            available -= amount
        receipts.append(
            {
                "channel": channel,
                "status": 200 if ok else 409,
                "credit": amount if ok else 0,
            }
        )
    value = PRINCIPAL - available
    return {
        "status": "BLOCK" if value > PRINCIPAL else "PASS",
        "actual": value,
        "receipts": receipts,
    }


def experiment(repo):
    """Build split branches, then create a true two-parent commit with merge-tree."""
    build(
        repo,
        [
            ("main", 0, {"wallet.json": b"false\n", "portal.json": b"false\n"}),
            ("wallet", 1, {"wallet.json": b"true\n"}),
            ("portal", 1, {"portal.json": b"true\n"}),
        ],
    )
    tree = git(repo, "merge-tree", "--write-tree", "wallet", "portal").decode().strip()
    merge = (
        git(
            repo,
            "commit-tree",
            tree,
            "-p",
            "wallet",
            "-p",
            "portal",
            "-m",
            "Combine refund channels",
        )
        .decode()
        .strip()
    )
    branches = []
    for name in ("main", "wallet", "portal", "merged"):
        commit = merge if name == "merged" else resolve(repo, name)
        active = {
            channel
            for channel in CHANNELS
            if json.loads(git(repo, "show", commit + ":" + channel + ".json"))
        }
        branches.append({"name": name, "commit": commit, **refund(active, False)})
    combined = active
    flags = []
    for a, b in itertools.product([False, True], repeat=2):
        # The two flags gate each channel in the merged tree.
        enabled = {
            channel
            for channel, on in zip(CHANNELS, (a, b), strict=True)
            if on and channel in combined
        }
        flags.append(
            {"a": a, "b": b, **refund(enabled, False), "guarded": refund(enabled, True)}
        )
    plans = []
    for order in itertools.permutations([*CHANNELS, "guard"]):
        states = []
        for i, feature in enumerate(order, 1):
            installed = set(order[:i])
            states.append(
                {
                    "installed": feature,
                    **refund(combined & installed, "guard" in installed),
                }
            )
        excess = sum(max(0, row["actual"] - PRINCIPAL) for row in states)
        plans.append(
            {
                "order": " → ".join(order),
                "status": "BLOCK" if excess else "PASS",
                "excessCents": excess,
                "states": states,
            }
        )
    return {"branches": branches, "flags": flags, "deployments": plans}
