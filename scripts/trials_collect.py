"""Collect Rainline replies from already installed models on a loopback Ollama server."""

import argparse
import json
from datetime import UTC, datetime
from pathlib import Path
from time import perf_counter_ns

import httpx

from assurance.trials import contract as c


def utc():
    return datetime.now(UTC).isoformat()


def installed(client):
    return {
        item["name"]: item["digest"]
        for item in client.get("/api/tags").raise_for_status().json()["models"]
    }


def collect(client, name, expected):
    body = {
        "model": name,
        "prompt": c.packet(),
        "options": c.OPTIONS,
        "stream": False,
        "keep_alive": 0,
    }
    if name == c.MODELS[1]:
        body["think"] = False
    start = utc()
    t = perf_counter_ns()
    response = client.post("/api/generate", json=body)
    duration = perf_counter_ns() - t
    row = response.raise_for_status().json()
    if row.get("model") != name or installed(client).get(name) != expected:
        raise ValueError("Inconsistent model attribution")
    return {
        "model": name,
        "digest": expected,
        "started": start,
        "received": utc(),
        "packet_sha256": c.digest(c.packet().encode()),
        "response": row["response"],
        "done": row["done"],
        "reason": row.get("done_reason"),
        "elapsed_ns": duration,
        "input_tokens": row.get("prompt_eval_count"),
        "output_tokens": row.get("eval_count"),
        "load_ns": row.get("load_duration"),
        "provider_charge_usd": 0,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    args.output.mkdir(exist_ok=False, parents=True)
    with httpx.Client(
        base_url=f"http://127.0.0.1:{args.port}", trust_env=False, timeout=150
    ) as client:
        models = installed(client)
        if not all(models.get(m) for m in c.MODELS):
            raise ValueError("Both models must already be installed")
        for i, name in enumerate(c.MODELS, 1):
            item = collect(client, name, models[name])
            with (args.output / f"local-{i}.json").open("x") as f:
                json.dump(item, f, indent=2)
                f.write("\n")
            print("Captured", name, flush=True)


if __name__ == "__main__":
    main()
