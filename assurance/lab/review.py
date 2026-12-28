"""Anonymous practice review. Human preference precedes identity and outcome disclosure."""

import json
from collections import OrderedDict
from dataclasses import dataclass, field
from secrets import SystemRandom, token_urlsafe
from threading import RLock
from time import monotonic

from fastapi import HTTPException

from analysis_engine import ROOT
from artifacts import sha
from assurance.lab.benchmark import read_seal
from assurance.lab.models import MODELS
from assurance.lab.packets import NAMES, SOURCES, Submission, packet, rules, validate
from assurance.lab.scenarios import execute, investigate, scenario, variant
from assurance.replay import encoded
from assurance.selection import CATALOG
from assurance.study import validate as legacy_validate

STUDY = ROOT / "evaluation/v4"
TRIAL = ROOT / "docs/ai-roadmap/local-trial.json"


def recordings(i, mode):
    card = packet(i)
    rows = [
        {
            "product": "Rules",
            "model": "Term ranker",
            "access": "Local rules",
            **rules(card),
        }
    ]
    if mode == "study":
        _, data = read_seal(STUDY)
        for model in MODELS:
            rows.append(
                {
                    "product": "Ollama",
                    "access": "Recorded · 28 cases",
                    **data[i - 1][model],
                }
            )
    elif mode == "pilot":
        earlier = json.loads((ROOT / "evaluation/v2/predictions.json").read_bytes())[
            i - 1
        ]
        trial = json.loads(TRIAL.read_bytes())
        if list(card["payload"]["numbered_change"].values()) != [
            "+ " + line for line in earlier["lines"]
        ]:
            raise ValueError("Recording mismatch")
        prompt = next(r["prompt"] for r in trial["design"]["items"] if r["case"] == i)
        for record in trial["plain_text_mode"]:
            if record["case"] != i:
                continue
            line = None
            key = None
            try:
                key = legacy_validate(record["raw"], earlier)
                if key:
                    line = json.loads(record["raw"])["line"]
                state = "Accepted" if key else "Abstained"
            except ValueError:
                state = "Invalid format"
            rows.append(
                {
                    "product": "Ollama",
                    "model": record["model"],
                    "access": "Recorded · pilot",
                    "state": state,
                    "test": key,
                    "line": line,
                    "source": earlier["lines"][line - 1] if line else None,
                    "requirement": CATALOG[key][1] if key else None,
                    "ms": round(record["seconds"] * 1000),
                    "digest": trial["design"]["digests"][record["model"]],
                    "raw": record["raw"],
                    "prompt": prompt,
                    "validator": "v2",
                    "fingerprint": sha(prompt.encode()),
                    "revision": earlier["revision"],
                }
            )
    return rows


@dataclass
class Session:
    case: int
    owner: str | None
    mode: str
    rows: list
    token: str = field(default_factory=lambda: token_urlsafe(24))
    expiry: float = field(default_factory=lambda: monotonic() + 1800)
    groups: list = field(default_factory=list)
    reveal: dict | None = None

    def add(self, entry: Submission):
        if self.groups:
            raise ValueError("Answers are sealed. Reset before adding a review.")
        if self.mode == "pilot":
            raise ValueError("Use the current packet to import a response")
        if any(r["product"] == entry.product for r in self.rows):
            raise ValueError("An answer from this product is already sealed")
        model = entry.model.strip() or "unknown"
        result = validate(entry.raw, packet(self.case))
        if result["state"] not in ("Accepted", "Abstained"):
            raise ValueError(result["state"])
        self.rows.append(
            {
                "product": entry.product,
                "model": model,
                "access": "Manual · unverified origin",
                "raw": entry.raw,
                "cost": "Unknown",
                "tools": "Undisclosed",
                **result,
            }
        )
        return {"state": result["state"], "count": len(self.rows)}

    def seal(self):
        if not self.groups:
            unique = {}
            for r in self.rows:
                if r["state"] not in ("Accepted", "Abstained"):
                    continue
                key = r.get("test") or "abstain"
                slot = unique.setdefault(
                    key,
                    {
                        "test": key,
                        "label": CATALOG[key][0]
                        if key in CATALOG
                        else "Request more evidence",
                        "lines": [],
                    },
                )
                if r.get("line") and r["line"] not in slot["lines"]:
                    slot["lines"].append(r["line"])
            self.groups = list(unique.values())
            SystemRandom().shuffle(self.groups)
        return {"groups": self.groups, "commitment": sha(encoded(self.rows))}

    def result(self, pick):
        if self.reveal:
            if pick != self.reveal["preference"]:
                raise ValueError("Preference already recorded")
            return self.reveal
        if not self.groups or pick not in [r["test"] for r in self.groups] + [
            "neither"
        ]:
            raise ValueError("Seal answers and choose a listed option first")
        evidence = investigate(self.case)
        probes = {
            r["test"]: execute(variant(self.case), scenario(r["test"]))
            for r in self.groups
            if r["test"] != "abstain"
        }
        # One HTTP request is one unit. The diagnostic is a separate action from initial selection.
        costs = {k: len(v["actual"]["statuses"]) for k, v in probes.items()}
        winner = min(
            (k for k, v in probes.items() if v["outcome"] == "Failure"),
            key=lambda k: costs[k],
            default=None,
        )
        known = [
            r["model"].casefold()
            for r in self.rows
            if r["model"].casefold() != "unknown"
        ]
        self.reveal = {
            "preference": pick,
            "answers": self.rows,
            "investigation": evidence,
            "probes": probes,
            "cheapest": winner,
            "costs": costs,
            "correlated": len(known) != len(set(known)),
            "commitment": sha(encoded(self.rows)),
            "packet": packet(self.case),
            "mode": self.mode,
        }
        return self.reveal


sessions = OrderedDict()
guard = RLock()


def create(i, mode, actor):
    if i not in NAMES:
        raise ValueError("Unknown case")
    r = Session(i, actor.user, mode, recordings(i, mode))
    with guard:
        while len(sessions) >= 96:
            sessions.popitem(last=False)
        sessions[r.token] = r
    return {"token": r.token, "packet": packet(i), "products": SOURCES, "mode": mode}


def get(token, actor):
    r = sessions.get(token)
    if r is None or r.owner != actor.user or r.expiry < monotonic():
        raise HTTPException(404, "Practice session expired. Start a new review.")
    return r
