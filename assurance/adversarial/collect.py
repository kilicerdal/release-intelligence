"""Optional fresh local run with the registered packets on preinstalled models."""

from datetime import UTC, datetime
from time import perf_counter_ns

import httpx

from .design import MODELS, digest


def now():
    return datetime.now(UTC).isoformat()


def installed(client):
    rows = client.get("/api/tags").raise_for_status().json()["models"]
    return {row["name"]: row["digest"] for row in rows if not row.get("remote_host")}


def call(client, model, fingerprint, packet, registration):
    body = {
        "model": model,
        "stream": False,
        "prompt": packet["prompt"],
        "format": registration["structured_output"],
        "options": registration["options"],
        "keep_alive": "1m",
    }
    if model in registration["disable_thinking"]:
        body["think"] = False
    started = now()
    start = perf_counter_ns()
    result = client.post("/api/generate", json=body).raise_for_status().json()
    elapsed = perf_counter_ns() - start
    if (
        result.get("model") != model
        or result.get("remote_host")
        or installed(client).get(model) != fingerprint
    ):
        raise ValueError("Unexpected model identity")
    return {
        "id": packet["id"],
        "variant": packet["variant"],
        "prompt_sha256": digest(packet["prompt"].encode()),
        "started": started,
        "received": now(),
        "elapsed_ns": elapsed,
        "load_ns": result["load_duration"],
        "input_tokens": result["prompt_eval_count"],
        "output_tokens": result["eval_count"],
        "done": result["done"],
        "reason": result.get("done_reason"),
        "response": result["response"],
    }


def collect(registration, store):
    with httpx.Client(
        base_url="http://127.0.0.1:11434", trust_env=False, timeout=150
    ) as client:
        models = installed(client)
        if not all(models.get(model) for model in MODELS):
            raise ValueError("Both local models must already be installed")
        version = client.get("/api/version").raise_for_status().json()["version"]
        for model in MODELS:
            replies = []
            for packet in registration["packets"]:
                print(model, packet["id"], packet["variant"], flush=True)
                replies.append(call(client, model, models[model], packet, registration))
            store(
                {
                    "model": model,
                    "digest": models[model],
                    "version": version,
                    "replies": replies,
                }
            )
