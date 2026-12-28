"""Register, draw, commit, collect and seal. The runner consumes only prompts."""

import secrets
from pathlib import Path

import httpx

from assurance.research import collect
from assurance.research.archive import read
from assurance.research.design import MODELS, OPTIONS, checksum

from . import design, scoring


def manifest():
    sources = [
        Path(__file__),
        Path(design.__file__),
        Path(scoring.__file__),
        Path(collect.__file__),
    ]
    return {
        "protocol": "blind-1",
        "models": MODELS,
        "options": OPTIONS,
        "sources": {f.name: checksum(f.read_bytes()) for f in sources},
        "families": list(design.RULES),
        "versions": design.VERSIONS,
        "sampling": "One case for each version, family and required action. Fresh 128-bit seed after registration. Same shuffled panel for both models.",
        "scoring": "First answer only, no retries. Exact JSON action, expected integer and citation. Every attempt counted. False approval is PASS on HOLD or ABSTAIN, escape is PASS on HOLD and false rejection is HOLD on PASS. Invalid and ABSTAIN are separate.",
    }


def digests(folder, names):
    return {name: checksum((folder / name).read_bytes()) for name in names}


def register(folder):
    folder.mkdir(parents=True, exist_ok=False)
    collect.write(
        folder / "registration.json", {"registered": collect.now(), **manifest()}
    )
    seed = secrets.token_hex(16)
    prompts, answers = design.schedule(seed)
    collect.write(folder / "prompts.json", prompts)
    collect.write(folder / "answers.json", {"seed": seed, "answers": answers})
    collect.write(
        folder / "commitment.json",
        {
            "frozen": collect.now(),
            "hashes": digests(
                folder, ["registration.json", "prompts.json", "answers.json"]
            ),
        },
    )


def run(folder, port):
    if not 1024 <= port <= 65535:
        raise ValueError("Choose an unprivileged local port")
    with httpx.Client(
        base_url=f"http://127.0.0.1:{port}", trust_env=False, timeout=150
    ) as client:
        models = collect.inventory(client)
        runtime = client.get("/api/version").raise_for_status().json()["version"]
        register(folder)
        prompts = read(folder / "prompts.json")
        collect.write(
            folder / "start.json",
            {
                "started": collect.now(),
                "models": models,
                "runtime": runtime,
                "commitment": checksum((folder / "commitment.json").read_bytes()),
            },
        )
        files = ["commitment.json", "start.json"]
        for index, model in enumerate(MODELS, 1):
            replies = []
            for ordinal, prompt in enumerate(prompts, 1):
                print(model, ordinal, "of", len(prompts), flush=True)
                replies.append(collect.call(client, model, prompt))
                if collect.inventory(client) != models:
                    raise ValueError("Model inventory changed during the study")
            name = f"local-{index}.json"
            collect.write(folder / name, {"model": model, "replies": replies})
            files.append(name)
        collect.write(
            folder / "seal.json",
            {"closed": collect.now(), "hashes": digests(folder, files)},
        )
