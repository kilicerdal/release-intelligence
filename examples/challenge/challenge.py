"""Independent, standard-library-only, two-arm bike hire challenge."""

import argparse
import difflib
import hashlib
import json
import secrets
from pathlib import Path

BASE = {"grace_minutes": 15, "hour_minutes": 60, "hour_cents": 300, "daily_cap": 1800}
TESTS = {"grace": 15, "first": 16, "hour": 75, "next": 76, "cap": 481, "late": 1400}
BRIEF = "Bike rental includes the first 15 minutes. Each started hour after that costs 300 cents, capped at 1800 cents per day. One rental lasts 0 to 1440 whole minutes."


def quote(config, minutes):
    if not 0 <= minutes <= 1440:
        raise ValueError("Outside a single day")
    billable = max(minutes - config["grace_minutes"], 0)
    hours = (billable + config["hour_minutes"] - 1) // config["hour_minutes"]
    return min(config["daily_cap"], config["hour_cents"] * hours)


def expected(minutes):
    if minutes <= 15:
        return 0
    for i in range(1, 7):
        if minutes <= 15 + i * 60:
            return i * 300
    return 1800


def digest(data):
    return hashlib.sha256(json.dumps(data, sort_keys=True).encode()).hexdigest()


def store(path, data):
    with path.open("x") as stream:
        json.dump(data, stream, indent=2)


def prepare(folder, config):
    if set(config) != set(BASE) or not all(
        type(n) is int and 1 <= n <= 10000 for n in config.values()
    ):
        raise ValueError("Unexpected setting")
    folder.mkdir(parents=True, exist_ok=False)
    private = folder / "facilitator"
    private.mkdir(mode=0o700)
    lines = lambda settings: json.dumps(settings, sort_keys=True, indent=2).splitlines()
    diff = list(difflib.unified_diff(lines(BASE), lines(config), lineterm=""))
    token = secrets.token_hex(12)
    packet = {
        "id": token,
        "requirement": BRIEF,
        "diff": diff,
        "tests": TESTS,
        "revision": digest(config),
    }
    changes = {k for k in BASE if BASE[k] != config[k]}
    suggestion = next(
        (
            key
            for field, key in [
                ("grace_minutes", "grace"),
                ("hour_minutes", "hour"),
                ("daily_cap", "cap"),
                ("hour_cents", "first"),
            ]
            if field in changes
        ),
        "late",
    )
    for arm in ("solo", "assisted"):
        public = folder / arm
        public.mkdir()
        store(
            public / "packet.json",
            packet
            | {"arm": arm, "rule_hint": suggestion if arm == "assisted" else None},
        )
    store(private / "candidate.json", config)
    store(
        private / "lock.json",
        {k: digest(load(folder / k / "packet.json")) for k in ("solo", "assisted")},
    )


def load(path):
    return json.loads(path.read_text())


def commit(folder, test, decision, seconds, reason):
    packet = load(folder / "packet.json")
    if (
        test not in TESTS
        or decision not in ("Hold", "Proceed", "Abstain")
        or not 0 < seconds <= 7200
        or len(reason.strip()) < 8
    ):
        raise ValueError("Missing response")
    answer = {
        "packet": digest(packet),
        "test": test,
        "decision": decision,
        "seconds": seconds,
        "reason": reason,
    }
    store(folder / "sealed.json", {"answer": answer, "fingerprint": digest(answer)})


def reveal(folder):
    lock = load(folder / "facilitator/lock.json")
    records = {}
    for arm in ("solo", "assisted"):
        entry = load(folder / arm / "sealed.json")
        answer = entry["answer"]
        if (
            digest(answer) != entry["fingerprint"]
            or answer["packet"] != lock[arm]
            or digest(load(folder / arm / "packet.json")) != lock[arm]
        ):
            raise ValueError("Evidence changed")
        records[arm] = answer
    config = load(folder / "facilitator/candidate.json")
    if digest(config) != load(folder / "solo/packet.json")["revision"]:
        raise ValueError("Candidate changed")
    failures = [m for m in range(1441) if quote(config, m) != expected(m)]
    for row in records.values():
        m = TESTS[row["test"]]
        row.update(
            minutes=m,
            expected=expected(m),
            actual=quote(config, m),
            detected=m in failures,
        )
    result = {
        "reviews": records,
        "disagreement": records["solo"]["decision"] != records["assisted"]["decision"],
        "first_counterexample": failures[0] if failures else None,
        "failing_minutes": len(failures),
    }
    store(folder / "facilitator/result.json", result)
    return result


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("action", choices=["prepare", "commit", "reveal"])
    cli.add_argument("folder", type=Path)
    cli.add_argument("--settings", type=Path)
    cli.add_argument("--test", choices=TESTS)
    cli.add_argument("--decision", choices=["Hold", "Proceed", "Abstain"])
    cli.add_argument("--seconds", type=int, default=0)
    cli.add_argument("--reason", default="")
    args = cli.parse_args()
    if args.action == "prepare":
        prepare(args.folder, load(args.settings))
    elif args.action == "commit":
        commit(args.folder, args.test, args.decision, args.seconds, args.reason)
    else:
        print(json.dumps(reveal(args.folder), indent=2))
