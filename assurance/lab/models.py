"""Loopback-only, opt-in model collection. No scoring or hosted requests here."""

import argparse
from datetime import UTC, datetime
from pathlib import Path
from time import perf_counter

import httpx

from artifacts import sha
from assurance.lab.packets import NEW, packet, rules, validate
from assurance.replay import encoded

MODELS = ("qwen2.5-coder:3b", "qwen3.5:27b")
OPTIONS = {"temperature": 0, "seed": 42, "num_predict": 320}


def tags(client):
    return {
        r["name"]: r["digest"]
        for r in client.get("/api/tags").raise_for_status().json()["models"]
    }


def infer(client, name, digest, item, structured=True):
    start = perf_counter()
    row = {
        "model": name,
        "digest": digest,
        "mode": "schema" if structured else "text",
        "attempts": [],
    }
    body = {
        "model": name,
        "prompt": item["prompt"],
        "options": OPTIONS,
        "stream": False,
        "keep_alive": "5m",
    }
    if structured:
        body["format"] = item["response_schema"]
    if name == MODELS[1]:
        body["think"] = False
    try:
        if not digest:
            raise ConnectionError()
        res = client.post("/api/generate", json=body)
        if structured and res.status_code == 501:
            row["attempts"].append("Schema unavailable · HTTP 501")
            row["mode"] = "text"
            del body["format"]
            res = client.post("/api/generate", json=body)
        data = res.raise_for_status().json()
        if data["model"] != name or tags(client).get(name) != digest:
            row.update(state="Model changed")
        elif not data["done"] or data.get("done_reason") == "length":
            row.update(state="Incomplete")
        else:
            raw = data["response"]
            row.update(
                raw=raw,
                load_ms=round(data.get("load_duration", 0) / 1e6, 2),
                tokens=data.get("eval_count"),
                **validate(raw, item),
            )
    except (httpx.TimeoutException, TimeoutError):
        row.update(state="Timeout")
    except (httpx.HTTPError, ConnectionError, KeyError, ValueError, TypeError):
        row.update(state="Unavailable")
    row["ms"] = round((perf_counter() - start) * 1000, 2)
    return row


def collect(out, port, live):
    out.mkdir(exist_ok=False, parents=True)
    items = [packet(i) for i in range(1, 21 + len(NEW))]
    protocol = {
        "created": datetime.now(UTC).isoformat(),
        "options": OPTIONS,
        "slots": 1,
        "input": [
            {"id": item["id"], "fingerprint": item["fingerprint"]} for item in items
        ],
        "strategies": ["rules", *MODELS, "fallback", "selective"],
        "mode": "local" if live else "offline",
        "selection": "One test. Seek a 27B opinion only when multiple behavioral lines or no citation. Default to rules when unavailable.",
        "source": {
            f.name: sha(f.read_bytes())
            for f in [Path(__file__), Path(__file__).with_name("packets.py")]
        },
    }
    (out / "protocol.json").write_bytes(encoded(protocol))
    rows = [{"id": item["id"], "rules": rules(item)} for item in items]
    with httpx.Client(
        base_url=f"http://127.0.0.1:{port}", timeout=75, trust_env=False
    ) as client:
        try:
            models = tags(client) if live else {}
        except (httpx.HTTPError, ValueError, KeyError):
            models = {}
        for name in MODELS:
            structured = True
            for row, item in zip(rows, items):
                answer = (
                    infer(client, name, models.get(name), item, structured)
                    if live
                    else {"state": "Untested", "ms": None}
                )
                if answer.get("mode") == "text":
                    structured = False
                row[name] = dict(
                    answer, phase="first" if row["id"] == 1 else "subsequent"
                )
                print(name, row["id"], answer["state"], answer.get("test"), flush=True)
                (out / "progress.json").write_bytes(encoded(rows))
    for row, item in zip(rows, items):
        model = row[MODELS[1]]
        row["fallback"] = model if model["state"] == "Accepted" else row["rules"]
        needs = sum(
            "logging" not in line
            for line in item["payload"]["numbered_change"].values()
        ) > 1 or not row["rules"].get("line")
        row["selective"] = row["fallback"] if needs else row["rules"]
        row["asked"] = needs
    (out / "predictions.json").write_bytes(encoded(rows))
    lock = {
        p: sha((out / p).read_bytes()) for p in ["predictions.json", "protocol.json"]
    }
    (out / "seal.json").write_bytes(encoded(lock))
    (out / "progress.json").unlink()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("--live", action="store_true")
    parser.add_argument(
        "--port",
        type=int,
        default=11434,
        choices=range(11434, 11600),
        metavar="LOOPBACK_PORT",
    )
    args = parser.parse_args()
    collect(args.directory, args.port, args.live)
