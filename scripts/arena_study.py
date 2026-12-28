"""Register, collect and evaluate one synthetic trial. Existing records are read only."""

import argparse
import json
import secrets
from pathlib import Path

import httpx

from artifacts import sha
from assurance.arena import (
    STORE,
    STRATEGIES,
    execute,
    fingerprint,
    generate,
    now,
    packet,
    registration,
    rules,
    summarize,
)
from assurance.lab.models import MODELS, infer, tags


def save(folder, name, body):
    with (folder / (name + ".json")).open("x") as out:
        json.dump(body, out, indent=2, allow_nan=False)
        out.write("\n")


def load(folder, name):
    return json.loads((folder / (name + ".json")).read_bytes())


def register(folder):
    folder.mkdir(parents=True, exist_ok=True)
    if list(folder.iterdir()):
        raise ValueError("Registration requires a new directory")
    protocol = {"registered_utc": now(), **registration()}
    save(folder, "protocol", protocol)
    print("Registered", fingerprint(protocol))


def checked(folder):
    protocol = load(folder, "protocol")
    current = registration()
    # Verify the exact original collector and script for the registered v4.2 draw.
    if protocol["registered_utc"] == load(STORE, "protocol")["registered_utc"]:
        archive = STORE.parent / "history/v5.1"
        for name in ("scripts/arena_study.py", "assurance/replay.py"):
            current["source"][name] = sha((archive / (name + ".txt")).read_bytes())
    if protocol != {"registered_utc": protocol["registered_utc"], **current}:
        raise ValueError("Registered source or protocol changed")
    return protocol


def collect(folder, port):
    protocol = checked(folder)
    if (folder / "draw.json").exists():
        raise ValueError("A draw already exists. Register another batch instead.")
    with httpx.Client(
        base_url=f"http://127.0.0.1:{port}", timeout=40, trust_env=False
    ) as client:
        available = tags(client)
        if not all(available.get(name) for name in MODELS):
            raise RuntimeError(
                "Both existing local models are required. No model was requested."
            )
        draw = {
            "registered": fingerprint(protocol),
            "drawn_utc": now(),
            "seed": secrets.token_hex(16),
            "digests": {name: available[name] for name in MODELS},
        }
        save(folder, "draw", draw)
        items = [packet(case) for case in generate(draw["seed"])]
        answers = [
            {"id": i, "prompt_hash": sha(item["prompt"].encode()), "rules": rules(item)}
            for i, item in enumerate(items, 1)
        ]
        for name in MODELS:
            structured = True
            failed = 0
            for answer, item in zip(answers, items, strict=True):
                if failed >= 2:
                    answer[name] = {"state": "Untested"}
                    continue
                record = infer(client, name, available[name], item, structured)
                structured = record["mode"] == "schema"
                failed = (
                    failed + 1 if record["state"] in ("Timeout", "Unavailable") else 0
                )
                answer[name] = record
                print("Collected", name, answer["id"], flush=True)
    save(folder, "answers", answers)
    save(
        folder,
        "seal",
        {
            "sealed_utc": now(),
            "draw": fingerprint(draw),
            "answers": fingerprint(answers),
        },
    )


def verify_inputs(folder):
    protocol = checked(folder)
    draw = load(folder, "draw")
    answers = load(folder, "answers")
    seal = load(folder, "seal")
    if not (
        draw["registered"] == fingerprint(protocol)
        and seal["draw"] == fingerprint(draw)
        and seal["answers"] == fingerprint(answers)
        and protocol["registered_utc"] <= draw["drawn_utc"] <= seal["sealed_utc"]
    ):
        raise ValueError("Changed registration, draw or sealed predictions")
    for row in answers:
        for name in MODELS:
            rec = row[name]
            if rec.get("state") != "Untested" and (
                rec.get("model") != name or rec.get("digest") != draw["digests"][name]
            ):
                raise ValueError("Model attribution changed")
    return generate(draw["seed"]), answers, seal


def evaluate(folder, replay=False):
    cases, answers, seal = verify_inputs(folder)
    started = now()
    if started < seal["sealed_utc"]:
        raise ValueError("Trial clock error")
    if replay:
        result = load(folder, "result")
        if (
            result["seal"] != fingerprint(seal)
            or result["started_utc"] < seal["sealed_utc"]
        ):
            raise ValueError("Result provenance changed")
        ledger, _ = execute(cases, rounds=1)
        saved = {arm: stats["samples_ms"] for arm, stats in result["timing"].items()}
        if summarize(cases, answers, ledger, saved) != {
            "cases": result["cases"],
            "timing": result["timing"],
        }:
            raise ValueError("New observations do not reproduce the recorded results")
    else:
        if (folder / "result.json").exists():
            raise ValueError("Use verify for a previously scored batch")
        ledger, measurements = execute(cases)
        result = {
            "seal": fingerprint(seal),
            "started_utc": started,
            **summarize(cases, answers, ledger, measurements),
        }
        save(folder, "result", result)
    for i, name in enumerate(STRATEGIES):
        picks = [r["grades"][i] for r in result["cases"]]
        print(
            name,
            sum(bool(g["failed_fields"]) for g in picks),
            "exposed,",
            sum(g["credited"] for g in picks),
            "credited",
        )
    print(result["timing"])


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("action", choices=["register", "collect", "score", "verify"])
    cli.add_argument("--folder", type=Path, default=STORE)
    cli.add_argument(
        "--port",
        type=int,
        default=11434,
        choices=range(11434, 11600),
        metavar="LOOPBACK_PORT",
    )
    args = cli.parse_args()
    if args.action == "register":
        register(args.folder)
    elif args.action == "collect":
        collect(args.folder, args.port)
    else:
        evaluate(args.folder, replay=args.action == "verify")
