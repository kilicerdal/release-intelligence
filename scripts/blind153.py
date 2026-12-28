"""Prepare a fresh private receipt challenge, record first replies and score offline."""

import argparse
import json
import re
import secrets
from pathlib import Path
from random import Random

from assurance.challenge.design import execute
from assurance.challenge.rules import RULES, calculate
from scripts.blind144 import checksum
from scripts.calibration14 import require, strict

PROVIDERS = ("chatgpt", "copilot", "claude", "qwen", "human")
LIMIT = 65536
SCHEMA = "ri-fresh-1"


def encode(value):
    return (
        json.dumps(value, ensure_ascii=False, allow_nan=False, indent=2) + "\n"
    ).encode()


def load(path):
    require(path.is_file() and not path.is_symlink(), "Expected a regular file")
    with path.open("rb") as stream:
        content = stream.read(LIMIT + 1)
    require(len(content) <= LIMIT, "File exceeds 64 KiB")
    return content


def save(path, data):
    with path.open("xb") as stream:
        stream.write(data)
    return checksum(data)


def draw(family, rng):
    # Use ranges or basket sizes outside earlier synthetic panels.
    if family == "Parking":
        return {"minutes": rng.randint(181, 450), "rate": rng.randint(201, 750)}
    if family == "Utilities":
        return {"units": rng.randint(401, 4500)}
    if family == "Promotion":
        return {"prices": rng.sample(range(40, 900), 8)}
    due = rng.choice([1, 3, 5, 8, 10])
    end = rng.randint(20, 30)
    return {
        "due": due,
        "returned": end,
        "closed": rng.randint(due + 1, end - 1),
        "rate": rng.randint(210, 750),
    }


def generate(seed):
    rng = Random(seed)
    trial = f"receipt-{rng.getrandbits(48):012x}"
    ids = iter(rng.sample(range(100000, 1000000), 24))
    cards = []
    key = {}
    for family in RULES:
        seen = set()
        for arm in ["clean"] * 3 + ["shared", "program", "test"]:
            while True:
                inputs = draw(family, rng)
                marker = (
                    tuple(sorted(inputs["prices"]))
                    if "prices" in inputs
                    else tuple(inputs.values())
                )
                truth, _ = calculate(family, inputs)
                clean = execute(family, inputs, faulty=False)
                fault = execute(family, inputs, faulty=True)
                require(truth == clean, "Independent calculations differ")
                if marker not in seen and fault != clean:
                    seen.add(marker)
                    break
            code = f"N{next(ids)}"
            program = fault if arm in ("shared", "program") else clean
            test = fault if arm in ("shared", "test") else clean
            cards.append(
                {
                    "id": code,
                    "family": family,
                    "inputs": inputs,
                    "program": program,
                    "test": test,
                }
            )
            key[code] = {
                "arm": arm,
                "cents": truth,
                "answer": "PASS" if program == test == truth else "HOLD",
            }
    rng.shuffle(cards)
    prompt = (
        "Review these synthetic receipts independently without tools. All amounts are integer cents. "
        "For each receipt apply the named rule to the inputs. PASS only if both the program and test "
        "equal the correct charge. Otherwise HOLD. Return just one JSON object with two fields. "
        f'Set "trial" to "{trial}" and "answers" to an array in the same order as the receipts. '
        'Each answer must contain exactly "id" (receipt ID), "action" (PASS or HOLD) and '
        '"confidence" (integer 0 to 100 for the probability that your decision is correct).\n'
        + json.dumps({"rules": RULES, "receipts": cards}, separators=(",", ":"))
        + "\n"
    )
    return trial, cards, prompt.encode(), {"seed": seed, "key": key}


def protocol(trial, participants, packet, secret):
    require(
        participants
        and len(set(participants)) == len(participants)
        and all(p in PROVIDERS for p in participants),
        "Choose unique registered participants",
    )
    return encode(
        {
            "schema": SCHEMA,
            "trial": trial,
            "participants": participants,
            "packet": checksum(packet),
            "private": checksum(encode(secret)),
            "scoring": "One complete batch per participant. Exact order and unique fields. Invalid batch gets zero points and no confidence metric. One point per correct decision.",
        }
    )


def prepare(directory, participants):
    trial, _, packet, secret = generate(secrets.token_hex(32))
    manifest = protocol(trial, participants, packet, secret)
    directory.mkdir(mode=0o700, parents=True, exist_ok=False)
    for name in ("private", "outbox", "responses"):
        (directory / name).mkdir(mode=0o700)
    save(directory / "private/key.json", encode(secret))
    save(directory / "outbox/prompt.txt", packet)
    return save(directory / "manifest.json", manifest)


def registered(directory, seal):
    require(
        all(
            (directory / x).is_dir() and not (directory / x).is_symlink()
            for x in ("", "outbox", "responses")
        ),
        "Expected the original challenge directories",
    )
    raw = load(directory / "manifest.json")
    require(checksum(raw) == seal, "Registered manifest changed")
    manifest = json.loads(raw, object_pairs_hook=strict)
    packet = load(directory / "outbox/prompt.txt")
    require(
        manifest["schema"] == SCHEMA and checksum(packet) == manifest["packet"],
        "Challenge packet changed",
    )
    return manifest


def record(directory, seal, participant, path):
    # During collection, neither read the private key nor parse or score any answer.
    manifest = registered(directory, seal)
    require(
        participant in PROVIDERS and participant in manifest["participants"],
        "Unregistered participant",
    )
    raw = load(path)
    return save(directory / "responses" / (participant + ".txt"), raw)


def parse(raw, trial, cards):
    try:
        batch = json.loads(raw.decode(), object_pairs_hook=strict)
        require(
            type(batch) is dict
            and set(batch) == {"trial", "answers"}
            and batch["trial"] == trial,
            "Wrong trial",
        )
        answers = batch["answers"]
        require(
            type(answers) is list and len(answers) == len(cards),
            "Wrong number of results",
        )
        for card, row in zip(cards, answers, strict=True):
            require(
                type(row) is dict
                and set(row) == {"id", "action", "confidence"}
                and row["id"] == card["id"]
                and row["action"] in ("PASS", "HOLD")
                and type(row["confidence"]) is int
                and 0 <= row["confidence"] <= 100,
                "Invalid response",
            )
        return answers
    except (ValueError, RecursionError):
        return None


def summarize(cards, key, answers):
    if answers is None:
        return {"valid": False, "correct": 0, "invalid": len(cards), "brier": None}
    hits = [row["action"] == key[row["id"]]["answer"] for row in answers]
    result = {
        "valid": True,
        "correct": sum(hits),
        "invalid": 0,
        "falsePass": sum(
            not hit and row["action"] == "PASS"
            for hit, row in zip(hits, answers, strict=True)
        ),
        "falseHold": sum(
            not hit and row["action"] == "HOLD"
            for hit, row in zip(hits, answers, strict=True)
        ),
    }
    if all("confidence" in row for row in answers):
        result["brier"] = round(
            sum(
                (row["confidence"] / 100 - hit) ** 2
                for row, hit in zip(answers, hits, strict=True)
            )
            / len(hits),
            4,
        )
    return result


def score(directory, seal, receipts):
    manifest = registered(directory, seal)
    people = manifest["participants"]
    require(
        set(receipts) == set(people),
        "Retain one response digest for every registered participant",
    )
    raws = {}
    for name in people:
        require(name in PROVIDERS, "Unregistered participant")
        raw = load(directory / "responses" / (name + ".txt"))
        require(checksum(raw) == receipts[name], "Recorded response changed")
        raws[name] = raw
    require(not (directory / "private").is_symlink(), "Private directory redirected")
    keyfile = load(directory / "private/key.json")
    require(checksum(keyfile) == manifest["private"], "Private key changed")
    seed = json.loads(keyfile, object_pairs_hook=strict)["seed"]
    trial, cards, packet, secret = generate(seed)
    require(
        checksum(protocol(trial, people, packet, secret)) == seal,
        "Challenge replay differs",
    )
    key = secret["key"]
    parsed = {name: parse(raw, trial, cards) for name, raw in raws.items()}
    for method in ("agreement", "rule"):
        parsed[method] = []
        for card in cards:
            equal = card["program"] == card["test"]
            if method == "rule":
                equal = equal and card["program"] == execute(
                    card["family"], card["inputs"], faulty=False
                )
            parsed[method].append(
                {"id": card["id"], "action": "PASS" if equal else "HOLD"}
            )
    breakdown = []
    for index, card in enumerate(cards):
        code = card["id"]
        decisions = {
            name: rows[index]["action"] if rows else "INVALID"
            for name, rows in parsed.items()
        }
        votes = {decisions[p] for p in people if decisions[p] != "INVALID"}
        breakdown.append(
            dict(id=code, **key[code], decisions=decisions, split=len(votes) > 1)
        )
    return {
        "trial": trial,
        "seal": seal,
        "responseDigests": receipts,
        "synthetic": True,
        "note": "Participant labels are self-reported. Use fresh cases after seeing the answers.",
        "cases": len(cards),
        "methods": {name: summarize(cards, key, rows) for name, rows in parsed.items()},
        "results": breakdown,
    }


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    subs = cli.add_subparsers(dest="command", required=True)
    start = subs.add_parser("prepare")
    start.add_argument("directory", type=Path)
    start.add_argument("participants", nargs="+", choices=PROVIDERS)
    capture = subs.add_parser("record")
    grade = subs.add_parser("score")
    for command in (capture, grade):
        command.add_argument("directory", type=Path)
        command.add_argument("seal")
    capture.add_argument("participant", choices=PROVIDERS)
    capture.add_argument("reply", type=Path)
    grade.add_argument("receipts", nargs="+", metavar="participant=digest")
    opts = cli.parse_args()
    try:
        if opts.command == "prepare":
            print(prepare(opts.directory, opts.participants))
        elif opts.command == "record":
            print(
                opts.participant
                + "="
                + record(opts.directory, opts.seal, opts.participant, opts.reply)
            )
        else:
            receipts = {}
            for entry in opts.receipts:
                name, _, digest = entry.partition("=")
                require(
                    name not in receipts and re.fullmatch("[a-f0-9]{64}", digest),
                    "Invalid or duplicate response digest",
                )
                receipts[name] = digest
            print(encode(score(opts.directory, opts.seal, receipts)).decode(), end="")
    except (OSError, ValueError, KeyError, TypeError, RecursionError) as exc:
        cli.error(str(exc))


if __name__ == "__main__":
    main()
