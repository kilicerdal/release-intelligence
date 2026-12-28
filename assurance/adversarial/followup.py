"""Separate, prompt-only second arm for runtimes without structured output."""

from pathlib import Path

import httpx

from .collect import call, installed
from .design import MODELS, digest

MODEL = "qwen3.5:27b"
MODE = "Prompt-only JSON"
STRUCTURED = "Schema-constrained JSON"


class PromptOnly(httpx.Client):
    """Change exactly one request field. Keep the original first-response handling."""

    def post(self, url, *, json):
        return super().post(url, json={k: v for k, v in json.items() if k != "format"})


def plan(folder, registered):
    return {
        "registered": registered,
        "model": MODEL,
        "mode": MODE,
        "change": "Omit format. Keep all 12 prompts, options, order, answer key and strict scoring. No retries.",
        "sha256": {
            name: digest((folder / name).read_bytes())
            for name in [
                "registration.json",
                "started.json",
                "local-1.json",
                "interruption.json",
            ]
        },
        "collector": digest(Path(__file__).read_bytes()),
    }


def run(record, store):
    with PromptOnly(
        base_url="http://127.0.0.1:11434", trust_env=False, timeout=150
    ) as client:
        models = installed(client)
        if MODEL not in MODELS or not models.get(MODEL):
            raise ValueError("Follow-up model must be installed locally")
        version = client.get("/api/version").raise_for_status().json()["version"]
        replies = []
        for packet in record["packets"]:
            print(MODEL, packet["id"], packet["variant"], flush=True)
            replies.append(call(client, MODEL, models[MODEL], packet, record))
        store(
            {
                "model": MODEL,
                "digest": models[MODEL],
                "version": version,
                "replies": replies,
            }
        )
