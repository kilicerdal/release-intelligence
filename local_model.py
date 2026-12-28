"""Model boundary. Only the fixed loopback service is enabled."""

from dataclasses import dataclass
from time import perf_counter
from typing import Protocol

import httpx


class Model(Protocol):
    def generate(self, prompt: str, schema: dict) -> dict: ...


@dataclass
class Ollama:
    name: str = "qwen2.5-coder:3b"

    def generate(self, prompt, schema):
        start = perf_counter()
        with httpx.Client(
            base_url="http://127.0.0.1:11434", trust_env=False, timeout=90
        ) as client:

            def identity():
                tags = client.get("/api/tags").raise_for_status().json()["models"]
                return next((m["digest"] for m in tags if m["name"] == self.name), None)

            before = identity()
            if not before:
                raise ValueError("Model is not installed locally")
            result = (
                client.post(
                    "/api/generate",
                    json={
                        "model": self.name,
                        "stream": False,
                        "format": schema,
                        "prompt": prompt,
                        "options": {"temperature": 0, "seed": 42, "num_predict": 320},
                    },
                )
                .raise_for_status()
                .json()
            )
            if (
                identity() != before
                or result.get("model") != self.name
                or not result.get("done")
                or result.get("done_reason") == "length"
            ):
                raise ValueError("Incomplete generation or model identity changed")
        return {
            "seconds": round(perf_counter() - start, 3),
            "model": self.name,
            "model_digest": before,
            "tokens": result.get("eval_count"),
            "input_tokens": result.get("prompt_eval_count"),
            "output": result["response"],
            "api_fees_usd": 0,
        }
