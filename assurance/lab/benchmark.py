"""Score sealed, single-slot picks on a separate pass through the executable API."""

import argparse
import json
from collections import Counter
from math import ceil
from pathlib import Path
from statistics import median

from fastapi.testclient import TestClient

from artifacts import sha
from assurance.lab.accounting import attempts, usage
from assurance.lab.models import MODELS
from assurance.lab.packets import NEW, packet, rules, spec, validate
from assurance.lab.scenarios import Scenario, compare, observe, scenario, variant
from assurance.replay import encoded
from assurance.selection import ORDER
from bank.api import create_bank


def percentile(values, fraction):
    return sorted(values)[max(0, ceil(len(values) * fraction) - 1)] if values else None


def read_seal(folder):
    seal = json.loads((folder / "seal.json").read_bytes())
    if set(seal) != {"protocol.json", "predictions.json"}:
        raise ValueError("Missing seal")
    parsed = {}
    for name, digest in seal.items():
        data = (folder / name).read_bytes()
        if sha(data) != digest:
            raise ValueError("Changed study")
        parsed[name] = json.loads(data)
    p = parsed["protocol.json"]
    rows = parsed["predictions.json"]
    identifiers = list(range(1, 21 + len(NEW)))
    if [r["id"] for r in rows] != identifiers or p["input"] != [
        {"id": i, "fingerprint": packet(i)["fingerprint"]} for i in identifiers
    ]:
        raise ValueError("Input drift")
    for r in rows:
        item = packet(r["id"])
        if r["rules"] != rules(item):
            raise ValueError("Changed baseline")
        for name in MODELS:
            record = r[name]
            if "raw" in record:
                verified = validate(record["raw"], item)
                if any(record.get(k) != v for k, v in verified.items()) or record.get(
                    "test"
                ) != verified.get("test"):
                    raise ValueError("Unverified choice")
            elif record.get("test") or record["state"] == "Accepted":
                raise ValueError("Missing response")
        model = r[MODELS[1]]
        fallback = model if model["state"] == "Accepted" else r["rules"]
        asked = sum(
            "logging" not in line
            for line in item["payload"]["numbered_change"].values()
        ) > 1 or not r["rules"].get("line")
        if (
            r["fallback"] != fallback
            or asked != r["asked"]
            or r["selective"] != (fallback if asked else r["rules"])
        ):
            raise ValueError("Strategy drift")
    return p, rows


def oracle(i, *, fixture="v4"):
    if fixture not in ("v4", "v4.1"):
        raise ValueError("Unknown payment fixture")
    family, _, available, state = spec(i)
    catalog = {k: scenario(k) for k in ORDER}
    catalog["one_cent"] = Scenario(amount=1, timeouts=[False])
    candidate = variant(i, isolated_overdraft=fixture == "v4.1")
    with TestClient(create_bank(candidate)) as api:
        failures = {
            k: r["failed"]
            for k, s in catalog.items()
            if (r := compare(observe(api, s), s))["failed"]
        }
    return {
        "family": family,
        "state": state,
        "failures": failures,
        "detectable": bool(set(available) & failures.keys()),
    }


def summarize(protocol, rows, labels, *, fixture):

    def hit(r, k):
        return r[k].get("test") in labels[str(r["id"])]["failures"]

    def metrics(k):
        selected = [r for r in rows if r[k].get("test")]
        if fixture == "v4":
            # Preserve the historical schema, where "calls" counted timings
            # and included reused 27B timings for the derived strategies.
            times = [
                r[k if k in MODELS else MODELS[1]].get("ms")
                for r in rows
                if k != "rules" and (k != "selective" or r["asked"])
            ]
            times = [t for t in times if t is not None]
            volume = {"calls": len(times)}
        else:
            times = [r[k]["ms"] for r in rows if k in MODELS and attempts(r[k])]
            volume = usage(rows, k)
        safe = [
            r
            for r in rows
            if not labels[str(r["id"])]["failures"] and spec(r["id"])[3] == "complete"
        ]
        return {
            "name": k,
            "discoveries": sum(hit(r, k) for r in rows),
            "wins": sum(hit(r, k) and not hit(r, "rules") for r in rows),
            "losses": sum(not hit(r, k) and hit(r, "rules") for r in rows),
            "missed_picks": sum(
                not hit(r, k) and bool(labels[str(r["id"])]["failures"])
                for r in selected
            ),
            "unnecessary_safe_requests": sum(r in selected for r in safe),
            "complete_safe": len(safe),
            "responses": dict(Counter(r[k]["state"] for r in rows)),
            **volume,
            "median_ms": round(median(times), 2) if times else None,
            "p95_ms": percentile(times, 0.95),
            "fees_usd": 0,
            "first_ms": times[0] if times and k in MODELS else None,
            "subsequent_median_ms": round(median(times[1:]), 2)
            if len(times) > 1 and k in MODELS
            else None,
        }

    result = {
        "version": 1 if fixture == "v4" else 2,
        "mode": protocol["mode"],
        "cases": len(rows),
        "defects": sum(bool(v["failures"]) for v in labels.values()),
        "detectable": sum(v["detectable"] for v in labels.values()),
        "incomplete": sum(v["state"] == "incomplete" for v in labels.values()),
        "methods": [metrics(k) for k in protocol["strategies"]],
        "untested": ["ChatGPT", "Codex", "Claude", "GitHub Copilot"],
        "families": {
            f: [int(i) for i, r in labels.items() if r["family"] == f]
            for f in sorted({r["family"] for r in labels.values()})
        },
        "by_case": [
            {
                "case": r["id"],
                **labels[str(r["id"])],
                "discoveries": [k for k in protocol["strategies"] if hit(r, k)],
            }
            for r in rows
        ],
    }
    if fixture != "v4":
        result["fixture"] = fixture
    return result


def score(folder, *, fixture="v4.1"):
    if folder.resolve() == Path(__file__).resolve().parents[2] / "evaluation/v4":
        raise ValueError("Use a fresh folder to preserve archived evidence")
    protocol, rows = read_seal(folder)
    labels = {str(row["id"]): oracle(row["id"], fixture=fixture) for row in rows}
    result = summarize(protocol, rows, labels, fixture=fixture)
    (folder / "oracle.json").write_bytes(encoded(labels))
    (folder / "metrics.json").write_bytes(encoded(result))
    return result


if __name__ == "__main__":
    args = argparse.ArgumentParser(description=__doc__)
    args.add_argument("folder", type=Path)
    args.add_argument("--fixture", choices=("v4", "v4.1"), default="v4.1")
    options = args.parse_args()
    print(
        json.dumps(score(options.folder, fixture=options.fixture)["methods"], indent=2)
    )
