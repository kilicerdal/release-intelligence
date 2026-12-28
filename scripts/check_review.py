"""Verify and compare PAYMENT-482 decisions or PostgreSQL reports offline."""

import argparse
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LIMIT = 32 * 1024
LEGACY = "ri-guided-review-1"
FORMAT = "ri-guided-review-2"
TRIAL_LEGACY = "ri-refund-race-1"
TRIAL_FORMAT = "ri-refund-race-2"
GIT = "evaluation/v10/history/report.json"
TRACE = "evaluation/v8.4/rollout-metrics.json"
ROLLOUT = "evaluation/v8.0/rollout.json"
CHECKS = "evaluation/v8.0/probes.json"


def load(path):
    return json.loads((ROOT / path).read_bytes())


def require(value, message):
    if not value:
        raise ValueError(message)


def unique(pairs):
    body = dict(pairs)
    require(len(body) == len(pairs), "Duplicate JSON field")
    return body


def reject(_):
    raise ValueError("Expected integer amounts")


def integer(token):
    require(token != "-0", "Negative zero is not a recorded amount")
    return int(token)


def canonical(data):
    return json.dumps(
        data, sort_keys=True, allow_nan=False, separators=(",", ":"), ensure_ascii=False
    ).encode()


def control(index, second):
    # Reconstruct the three ordered payments independently of the web API.
    requests = [6000, second]
    expected = [6000, second] if sum(requests) <= 10000 else [6000]
    result = {
        "input": {"requests": requests, "cap": 10000},
        "candidate": requests,
        "expected": expected,
        "repair": expected,
        "case": index,
        "blocked": requests != expected,
        "repaired": True,
    }
    digest = hashlib.sha256(json.dumps(result, sort_keys=True).encode()).hexdigest()
    return {**result, "domain": "payments", "fingerprint": digest}


def reconstruct(percent, comparison, total):
    waves = load(ROLLOUT)["candidate"]["waves"]
    checkpoint = next((w for w in waves if w["percent"] == percent), None)
    require(checkpoint is not None, "Unknown exposure level")
    branches = load(GIT)["merge"]["branches"][1:4]
    trace = load(TRACE)["trace"]
    excess = sum(trace["candidate"]["postings"]) - trace["original"]
    require(excess == 1000 and trace["id"] == 240, "Unexpected reference trace")
    body = {
        "format": LEGACY,
        "requirement": "PAYMENT-482",
        "scope": "Synthetic. Recorded Git experiment and rollout. Three live local control replays. No deployment authorization.",
        "candidateDecision": "BLOCK",
        "repair": "THREE CONTROLS MATCHED",
        "git": {"source": GIT, "branches": branches},
        "assertion": {
            "source": TRACE,
            "rule": "Posted credits cannot exceed original principal",
            "trace": trace,
            "excessCents": excess,
        },
        "exposure": {"source": ROLLOUT, "checkpoint": checkpoint},
        "live": {
            "source": "assurance/field/lab.py",
            "cases": [control(i, cents) for i, cents in enumerate([5000, 4000, 4001])],
        },
    }
    if total is None:
        return body
    require(
        type(total) is bool and comparison in ("SAME_ORDER", "SEPARATE_ORDERS"),
        "Invalid reviewer selection",
    )
    choices = []
    for item in load(CHECKS):
        if item["probe"] not in ("receipt", "individual", "serial", "conservation"):
            continue
        selected = total or item["probe"] != "conservation"
        choices.append(
            {
                "probe": item["probe"],
                "label": item["label"],
                "selected": selected,
                "outcome": ("FAIL" if item["failed"] else "PASS")
                if selected
                else "OMITTED",
            }
        )
    body.update(
        format=FORMAT,
        review={
            "source": CHECKS,
            "exposurePercent": percent,
            "comparison": comparison,
            "checks": choices,
            "outcome": "FAIL" if total else "INCOMPLETE",
            "replayEngine": "PYTHON_ORDERED_CREDITS",
        },
    )
    body["checksum"] = hashlib.sha256(canonical(body)).hexdigest()
    return body


def ledger(requests, guarded, micros):
    """Rebuild both journal entries without importing the service or database."""
    require(type(micros) is int and 0 <= micros < 2**53, "Invalid update duration")
    balance = 10000
    attempts = []
    expected = []
    for channel, cents in requests:
        affordable = cents <= 10000 - sum(expected)
        if affordable:
            expected.append(cents)
        posted = cents if affordable or not guarded else 0
        balance -= posted
        attempts.append(
            {
                "channel": channel,
                "requested": cents,
                "opening": 10000,
                "posted": posted,
                "balance": balance,
            }
        )
    return {
        "policy": "guarded" if guarded else "candidate",
        "waitObserved": True,
        "secondUpdateMicros": micros,
        "attempts": attempts,
        "total": 10000 - balance,
        "remaining": balance,
        "expected": expected,
    }


def verify_trials(doc):
    kind = doc["format"]
    rows = doc["trials"]
    require(isinstance(rows, list) and len(rows) == 12, "Expected twelve trials")
    trials = []
    for amount in (5000, 4000, 4001):
        pair = (("Wallet", 6000), ("Portal", amount))
        for order in (pair, pair[::-1]):
            for guarded in (False, True):
                duration = rows[len(trials)]["secondUpdateMicros"]
                trials.append(ledger(order, guarded, duration))
    expected = {
        "format": kind,
        "sessions": 2,
        "limit": 10000,
        "isolation": "READ COMMITTED",
        "trials": trials,
    }
    if kind == TRIAL_FORMAT:
        focus = doc["focus"]
        amount, leader = focus["portalRequest"], focus["firstWriter"]
        require(
            amount in (5000, 4000, 4001) and leader in ("Wallet", "Portal"),
            "Unknown trial selection",
        )
        expected["focus"] = {"portalRequest": amount, "firstWriter": leader}
        expected["checksum"] = hashlib.sha256(canonical(expected)).hexdigest()
    require(
        canonical(doc) == canonical(expected),
        "Report differs from reconstructed trial evidence or checksum",
    )
    return {
        "format": kind,
        "verification": "VERIFIED" if kind == TRIAL_FORMAT else "LIMITED",
        "trialsVerified": len(trials),
        "waitsObserved": sum(t["waitObserved"] for t in trials),
        "candidateViolations": sum(t["remaining"] < 0 for t in trials[::2]),
        "guardMatches": sum(t["total"] == sum(t["expected"]) for t in trials[1::2]),
        "focus": expected.get("focus"),
        "secondUpdateMicros": [t["secondUpdateMicros"] for t in trials],
        "checksum": expected.get("checksum"),
    }


def verify(raw):
    require(0 < len(raw) <= LIMIT, "Expected up to 32 KiB of JSON")
    try:
        doc = json.loads(
            raw.decode("utf-8"),
            object_pairs_hook=unique,
            parse_float=reject,
            parse_constant=reject,
            parse_int=integer,
        )
        kind = doc["format"]
        if kind in (TRIAL_LEGACY, TRIAL_FORMAT):
            return verify_trials(doc)
        require(kind in (LEGACY, FORMAT), "Unsupported receipt format")
        percent = doc["exposure"]["checkpoint"]["percent"]
        comparison = total = None
        if kind == FORMAT:
            comparison = doc["review"]["comparison"]
            total = doc["review"]["checks"][3]["selected"]
            require(type(total) is bool, "Missing selection")
        expected = reconstruct(percent, comparison, total)
        require(
            canonical(doc) == canonical(expected),
            "Receipt differs from recorded evidence or checksum",
        )
    except (
        IndexError,
        KeyError,
        TypeError,
        UnicodeError,
        RecursionError,
        json.JSONDecodeError,
    ) as exc:
        raise ValueError("Malformed evidence file") from exc
    return {
        "format": kind,
        "verification": "VERIFIED" if kind == FORMAT else "LIMITED",
        "candidateDecision": "BLOCK",
        "exposurePercent": percent,
        "comparison": comparison,
        "totalCredits": "UNKNOWN"
        if total is None
        else ("FAIL" if total else "OMITTED"),
        "controlsMatched": 3,
        "checksum": expected.get("checksum"),
    }


def read_file(path):
    require(path.is_file(), "Expected a regular file")
    with path.open("rb") as stream:
        return verify(stream.read(LIMIT + 1))


def compare(left, right):
    database = "trialsVerified" in left
    require(database == ("trialsVerified" in right), "Incompatible reports")
    fields = (
        ("format", "focus", "candidateViolations", "guardMatches", "waitsObserved")
        if database
        else (
            "format",
            "comparison",
            "exposurePercent",
            "totalCredits",
            "candidateDecision",
            "controlsMatched",
        )
    )
    changes = {
        key: [left[key], right[key]] for key in fields if left[key] != right[key]
    }
    result = {
        "verification": "LIMITED"
        if "LIMITED" in (left["verification"], right["verification"])
        else "VERIFIED",
        "changes": changes,
        "first": left,
        "second": right,
    }
    if database:
        result["changedTimingTrials"] = [
            i + 1
            for i, (a, b) in enumerate(
                zip(left["secondUpdateMicros"], right["secondUpdateMicros"])
            )
            if a != b
        ]
    return result


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("file", type=Path)
    parser.add_argument(
        "--compare",
        type=Path,
        metavar="SECOND",
        help="Compare two verified files of the same type.",
    )
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)
    try:
        result = read_file(args.file)
        if args.compare:
            other = read_file(args.compare)
            if ("trialsVerified" in result) != ("trialsVerified" in other):
                print(
                    "INVALID · Compare two decisions or two database reports.",
                    file=sys.stderr,
                )
                return 1
            result = compare(result, other)
    except (OSError, ValueError):
        print(
            "INVALID · Choose an unaltered PAYMENT-482 JSON export of up to 32 KiB.",
            file=sys.stderr,
        )
        return 1
    if args.json:
        print(json.dumps(result, sort_keys=True))
    else:
        if args.compare:
            print(f"{result['verification']} · PAYMENT-482 · Saved evidence comparison")
            for key, (first, second) in result["changes"].items():
                print(f"{key} · {json.dumps(first)} → {json.dumps(second)}")
            if "changedTimingTrials" in result:
                count = len(result["changedTimingTrials"])
                print(
                    f"Same committed credits and waits · {count}/12 recorded update times differ"
                )
            else:
                print(
                    "Both candidates blocked · Same Git revisions and three repair outcomes"
                )
        elif "trialsVerified" in result:
            print(
                f"{result['verification']} · PAYMENT-482 · 12/12 saved PostgreSQL trials · 12 waits · Candidate exceeded the cap in 4/6 schedules · Guard matched 6/6"
            )
        else:
            print(
                f"{result['verification']} · PAYMENT-482 · BLOCK · {result['exposurePercent']}% exposure · Total credits {result['totalCredits']} · 3/3 saved controls matched"
            )
        if result["verification"] == "LIMITED":
            print("Earlier file. Reviewer choices were not recorded.")
        print(
            "Checks consistency only. No author authentication or deployment approval."
        )
    return 0 if result["verification"] == "VERIFIED" else 2


if __name__ == "__main__":
    raise SystemExit(main())
