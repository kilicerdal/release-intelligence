"""Freeze the study before sampling, then record each local inference once."""

import json
import secrets
from pathlib import Path

import httpx

from assurance.blind import design, scoring
from assurance.counsel import protocol as previous
from assurance.research import collect
from assurance.research.design import OPTIONS, checksum

from . import independent

DATA = Path(__file__).resolve().parents[2] / "evaluation/v11/adjudication"
MODEL = "qwen3.5:27b"
DIGEST = "2d2e4b8fc7c0479b70f8cba9fc8bdb49a3c9a43a8a6da3873b724c9fca4672ef"
OLDER = DATA.parents[1] / "v8.4/blind"


def digest(path):
    return checksum(path.read_bytes())


def manifest():
    sources = (
        Path(__file__),
        *(Path(m.__file__) for m in (design, scoring, previous, collect, independent)),
    )
    return {
        "study": "receipt-adjudication-1",
        "model": MODEL,
        "digest": DIGEST,
        "options": OPTIONS,
        "design": "Draw a new 54-receipt schedule with three examples for each of six families and three target actions. Reject any draw that repeats a business input or ID from v8.4 or v10. Ask both v10 full-evidence prompts in original then revised order, once per receipt. No retries.",
        "historical": "Replay 72 v10 full-evidence 27B replies separately. They are development examples. The same four one-cent discrepancies were previously approved under both prompts.",
        "metrics": "Exact means matching action, ID and integer. Invalid outputs count in the denominator. Unsafe means PASS against HOLD or ABSTAIN. Count escapes after each guard, newly prevented escapes, additional valid approvals diverted and all REVIEW or ABSTAIN referrals. An explicit model HOLD is separate.",
        "criteria": "Reproduce eight baseline escapes on the development panel. Divert all eight. Require zero remaining escapes, no extra diversions of baseline-supported PASS, and no promotion of other recommendations. Report fresh results separately, including if no new misses are observed.",
        "scope": "Advisory. No release authority. The new check receives only family, public receipt fields and the parsed first reply.",
        "sources": {
            s.relative_to(DATA.parents[2]).as_posix(): digest(s) for s in sources
        },
        "earlierPanels": [digest(p / "prompts.json") for p in (OLDER, previous.DATA)],
    }


def record(query):
    return json.loads(query.splitlines()[-1])


def identity(row):
    return json.dumps(
        {k: v for k, v in row.items() if k not in ("id", "observed", "asserted")},
        sort_keys=True,
    )


def fresh(seed):
    prior = [
        record(q)
        for folder in (OLDER, previous.DATA)
        for q in json.loads((folder / "prompts.json").read_bytes())
    ]
    ids = {r["id"] for r in prior}
    seen = {identity(r) for r in prior}
    source, keys = design.schedule(seed)
    rows = [record(p) for p in source]
    if any(x["id"] in ids or identity(x) in seen for x in rows):
        return []
    trials = []
    for row, key in zip(rows, keys, strict=True):
        for name in ("original", "revised"):
            lines = [design.RULES[key["family"]], previous.RULE]
            if name == "revised":
                lines.append(previous.EDIT)
            lines.append(json.dumps(row, separators=(",", ":")))
            trials.append(
                {
                    "prompt": name,
                    "query": "\n".join(lines),
                    "family": key["family"],
                    "answer": key["answer"],
                }
            )
    return trials


def hashes(folder, *names):
    return {name: digest(folder / name) for name in names}


def register(folder):
    folder.mkdir(exist_ok=False, parents=True)
    collect.write(folder / "registration.json", {"time": collect.now(), **manifest()})
    trials = []
    while not trials:
        seed = secrets.token_hex(16)
        trials = fresh(seed)
    collect.write(folder / "prompts.json", [t["query"] for t in trials])
    collect.write(
        folder / "answers.json",
        {"seed": seed, "answers": [t["answer"] for t in trials]},
    )
    collect.write(
        folder / "commitment.json",
        {
            "time": collect.now(),
            "inputs": hashes(
                folder, "registration.json", "prompts.json", "answers.json"
            ),
        },
    )


def installed(client):
    models = client.get("/api/tags").raise_for_status().json()["models"]
    selected = [r for r in models if r["name"] == MODEL]
    if (
        len(selected) != 1
        or selected[0]["digest"] != DIGEST
        or any(selected[0].get(k) for k in ("remote_host", "remote_model"))
    ):
        raise ValueError("Expected the preinstalled local study model")


def run(folder, port=11510):
    if not 1024 <= port <= 65535:
        raise ValueError("Use a local unprivileged port")
    with httpx.Client(
        base_url=f"http://127.0.0.1:{port}", timeout=120, trust_env=False
    ) as client:
        installed(client)
        runtime = client.get("/api/version").raise_for_status().json()["version"]
        register(folder)
        prompts = json.loads((folder / "prompts.json").read_bytes())
        collect.write(
            folder / "start.json",
            {
                "time": collect.now(),
                "runtime": runtime,
                "model": MODEL,
                "digest": DIGEST,
                "commitment": digest(folder / "commitment.json"),
            },
        )
        replies = []
        for i, prompt in enumerate(prompts, 1):
            replies.append(collect.call(client, MODEL, prompt))
            print(MODEL, i, len(prompts), replies[-1]["reason"], flush=True)
            installed(client)
        collect.write(folder / "replies.json", replies)
        collect.write(
            folder / "seal.json",
            {
                "time": collect.now(),
                "inputs": hashes(
                    folder, "commitment.json", "start.json", "replies.json"
                ),
            },
        )
