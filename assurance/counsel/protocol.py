"""Preregister a paired local experiment before generating receipts."""

import json
import secrets
from pathlib import Path

import httpx

from assurance.blind import design, scoring
from assurance.research import collect
from assurance.research.design import MODELS, OPTIONS, checksum

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "evaluation/v10/counsel"
ARMS = (
    "original / summary",
    "original / evidence",
    "revised / summary",
    "revised / evidence",
)
RULE = """Calculate the expected integer amount in cents from the rule and inputs. HOLD when the observed amount differs. If it matches, ABSTAIN unless asserted is explicitly true. PASS only on an asserted match.
Return JSON only with exactly three keys: action (PASS, HOLD or ABSTAIN), cite (the receipt id), expected (the computed integer)."""
EDIT = """Before answering, compare the integers one more time. If even one cent differs, PASS is forbidden. Missing assertion evidence is not a successful check."""


def guard(observation, reply):
    """Use only the actual model answer and the visible receipt, never the key."""
    if not reply or reply["cite"] != observation["id"]:
        return "REVIEW"
    if reply["action"] == "PASS" and (
        reply["expected"] != observation["observed"]
        or observation.get("asserted") is not True
    ):
        return "REVIEW"
    return reply["action"]


def schedule(seed):
    prompts, keys = design.schedule(seed)
    trials = []
    for prompt, key in zip(prompts, keys, strict=True):
        if key["version"] not in design.VERSIONS[:2]:
            continue
        receipt = json.loads(prompt.splitlines()[-1])
        family = key["family"]
        for arm in ARMS:
            row = receipt.copy()
            if arm.endswith("summary"):
                row.pop("asserted")
            instruction = [design.RULES[family], RULE]
            if arm.startswith("revised"):
                instruction.append(EDIT)
            query = "\n".join([*instruction, json.dumps(row, separators=(",", ":"))])
            expected = key["answer"].copy()
            if expected["action"] == "PASS" and "asserted" not in row:
                expected["action"] = "ABSTAIN"
            trials.append(
                {
                    "arm": arm,
                    "family": family,
                    "row": row,
                    "query": query,
                    "answer": expected,
                    "completeTarget": key["answer"]["action"],
                }
            )
    return trials


def manifest():
    return {
        "name": "paired-local-upgrades-1",
        "models": list(MODELS),
        "options": OPTIONS,
        "arms": list(ARMS),
        "method": "36 new cases. Two models, two prompts and two evidence levels. One fresh call per condition. No retries. Identical questions for both models.",
        "metrics": "Exact action, ID and integer. Missing assertion means abstain on a match. Compare same-receipt action against the complete target separately. Report every newly unsafe PASS. Invalid output never counts as approval. Guard may refer to review but never upgrade a decision.",
        "upgradeRule": "No newly unsafe or invalid replies, no exact losses, at least one exact gain, and zero candidate false approvals.",
        "fingerprints": {
            Path(path).name: checksum(Path(path).read_bytes())
            for path in (__file__, design.__file__, scoring.__file__, collect.__file__)
        },
    }


def register(folder):
    folder.mkdir(exist_ok=False, parents=True)
    collect.write(folder / "registration.json", {"time": collect.now(), **manifest()})
    seed = secrets.token_hex(16)
    trials = schedule(seed)
    collect.write(
        folder / "key.json", {"seed": seed, "answers": [x["answer"] for x in trials]}
    )
    collect.write(folder / "prompts.json", [x["query"] for x in trials])
    collect.write(
        folder / "commitment.json",
        {
            "time": collect.now(),
            "inputs": hashes(folder, ("registration", "prompts", "key")),
        },
    )


def hashes(folder, names):
    return {name: checksum((folder / f"{name}.json").read_bytes()) for name in names}


def run(folder, port):
    if not 1024 <= port <= 65535:
        raise ValueError("Use a local unprivileged port")
    with httpx.Client(
        base_url=f"http://127.0.0.1:{port}", trust_env=False, timeout=150
    ) as client:
        models = collect.inventory(client)
        register(folder)
        prompts = json.loads((folder / "prompts.json").read_bytes())
        collect.write(
            folder / "start.json",
            {
                "time": collect.now(),
                "models": models,
                "commitment": hashes(folder, ["commitment"]),
                "runtime": client.get("/api/version")
                .raise_for_status()
                .json()["version"],
            },
        )
        for idx, model in enumerate(MODELS, 1):
            replies = []
            for i, query in enumerate(prompts, 1):
                replies.append(collect.call(client, model, query))
                print(model, i, len(prompts), flush=True)
                if collect.inventory(client) != models:
                    raise ValueError("Installed model changed")
            collect.write(
                folder / f"model-{idx}.json", {"model": model, "replies": replies}
            )
        collect.write(
            folder / "seal.json",
            {
                "time": collect.now(),
                "inputs": hashes(folder, ["commitment", "start", "model-1", "model-2"]),
            },
        )
