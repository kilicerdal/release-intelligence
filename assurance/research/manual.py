"""Optional human-mediated baseline packet. Never perform hosted inference."""

from .collect import encode
from .design import checksum, prompt
from .score import evaluate, summarize


def packet(study):
    return {
        "registration": checksum(encode(study)),
        "provider": "",
        "model": "",
        "responses": [
            {"id": case["id"], "prompt": prompt(case, "baseline"), "response": None}
            for case in study["sealed"]
        ],
    }


def score(study, submitted):
    template = packet(study)
    if (
        not isinstance(submitted, dict)
        or set(submitted) != set(template)
        or template["registration"] != submitted["registration"]
    ):
        raise ValueError("Manual packet must match the registered baseline")
    for field in ("model", "provider"):
        label = submitted[field]
        if (
            not isinstance(label, str)
            or not label.strip()
            or not label.isprintable()
            or len(label) > 100
        ):
            raise ValueError("Supply a short provider and model label")
    if not isinstance(submitted["responses"], list) or not submitted["responses"]:
        raise ValueError("Expected a response array")
    rows = []
    for case, original, entry in zip(
        study["sealed"], template["responses"], submitted["responses"], strict=True
    ):
        if (
            not isinstance(entry, dict)
            or not isinstance(entry.get("response"), str)
            or {**entry, "response": None} != original
        ):
            raise ValueError(
                "Keep the order and prompts intact and supply each first reply"
            )
        reply = {"done": True, "reason": "stop", "response": entry["response"]}
        result = evaluate(case, "baseline", lambda _, turn=reply: turn)
        result.pop("turns")
        rows.append(result)
    metrics = summarize(study["sealed"], rows)
    metrics.pop("search")
    return {
        "source": "Manual baseline. Provider identity, settings and first-reply status are self-reported.",
        "provider": submitted["provider"],
        "model": submitted["model"],
        "sha256": checksum(encode(submitted)),
        "rows": rows,
        "metrics": metrics,
    }
