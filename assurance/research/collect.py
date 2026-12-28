"""Collect only preinstalled local models, recording every first response."""

import json
from datetime import UTC, datetime
from time import perf_counter_ns

import httpx

from .design import ARMS, MODELS, OPTIONS, checksum, prompt
from .score import evaluate


def now():
    return datetime.now(UTC).isoformat()


def encode(obj):
    return (json.dumps(obj, indent=2, allow_nan=False) + "\n").encode()


def write(path, obj):
    with path.open("xb") as handle:
        handle.write(encode(obj))


def inventory(client):
    models = client.get("/api/tags").raise_for_status().json()["models"]
    local = {
        m["name"]: m["digest"]
        for m in models
        if not m.get("remote_host") and not m.get("remote_model")
    }
    if not all(local.get(model) for model in MODELS):
        raise ValueError("Both Qwens must already be installed locally")
    return {model: local[model] for model in MODELS}


def call(client, model, query):
    body = {
        "model": model,
        "options": OPTIONS,
        "prompt": query,
        "stream": False,
        "keep_alive": "2m",
    }
    if model == "qwen3.5:27b":
        body["think"] = False
    started = now()
    tick = perf_counter_ns()
    try:
        result = client.post("/api/generate", json=body).raise_for_status().json()
        if (
            result.get("model") != model
            or result.get("remote_host")
            or result.get("remote_model")
        ):
            raise ValueError("Unexpected runtime identity")
        response = {
            "done": result["done"],
            "reason": result.get("done_reason"),
            "response": result["response"],
            "load": result.get("load_duration", 0),
            "input": result["prompt_eval_count"],
            "output": result["eval_count"],
        }
    except httpx.HTTPError as exc:
        response = {
            "done": False,
            "reason": type(exc).__name__,
            "response": "",
            "load": 0,
            "input": 0,
            "output": 0,
        }
    return {
        "prompt": checksum(query.encode()),
        "started": started,
        "elapsed": perf_counter_ns() - tick,
        "received": now(),
        **response,
    }


def collect(folder, registration, port):
    if not 1024 <= port <= 65535:
        raise ValueError("Use a local unprivileged port")
    with httpx.Client(
        base_url=f"http://127.0.0.1:{port}", trust_env=False, timeout=150
    ) as client:
        models = inventory(client)
        runtime = client.get("/api/version").raise_for_status().json()["version"]
        write(
            folder / "start.json",
            {
                "started": now(),
                "models": models,
                "runtime": runtime,
                "registration": checksum(encode(registration)),
            },
        )
        for model_index, model in enumerate(MODELS, 1):
            results = []
            for arm in ARMS:
                for case in registration["sealed"]:
                    print(model, arm, case["id"], flush=True)
                    turns = []

                    def respond(opened, model=model, case=case, arm=arm, turns=turns):
                        turn = call(client, model, prompt(case, arm, opened))
                        turns.append(turn)
                        return turn

                    evaluate(case, arm, respond)
                    results.append({"id": case["id"], "arm": arm, "turns": turns})
                    if inventory(client) != models:
                        raise ValueError("Model changed during collection")
            write(
                folder / f"local-{model_index}.json",
                {"model": model, "results": results},
            )
        names = ["registration.json", "start.json", "local-1.json", "local-2.json"]
        write(
            folder / "seal.json",
            {
                "closed": now(),
                "hashes": {
                    name: checksum((folder / name).read_bytes()) for name in names
                },
            },
        )
