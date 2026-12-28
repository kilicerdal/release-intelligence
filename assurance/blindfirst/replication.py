"""A preregistered template-only follow-up. Never rescore the original answers."""

import hashlib
import secrets
from pathlib import Path

import httpx

from assurance.adjudication import protocol as local
from assurance.research import collect
from assurance.research.archive import read

from . import DATA, ROOT, experiment, protocol

FOLDER = DATA.parent / "template"


def manifest():
    registration = protocol.manifest()
    registration["study"] = "blind-first-template-1"
    registration["pilot"] = local.hashes(
        DATA, "registration.json", "cases.json", "seal.json"
    )
    registration["followup"] = (
        "All 24 pilot calculations used id instead of cite. Preserve the failed contract. "
        "Append literal key templates to each original instruction. Keep the same strict parser, policies, "
        "model, request budget, grade and sample mix. Reject any draw with an input or ID shared with the pilot. "
        "As before, proposed edits exclude the prior 48 and the current 24 cases. Record this follow-up independently."
    )
    source = Path(__file__)
    registration["sources"][source.relative_to(ROOT).as_posix()] = local.digest(source)
    return registration


def schedule(seed):
    prior = read(DATA / "cases.json")["cases"]
    seen = experiment.occupied(prior)
    ids = {row["id"] for row in prior}
    for attempt in range(1000):
        draw = hashlib.sha256(f"{seed}/{attempt}".encode()).hexdigest()
        cases = experiment.schedule(draw)
        if not seen.intersection(experiment.occupied(cases)) and ids.isdisjoint(
            r["id"] for r in cases
        ):
            return cases
    raise ValueError("No disjoint schedule available")


def template(prompt, row, fields):
    directions, data = prompt.rsplit("\n", 1)
    shape = '{"cite":"' + row["id"] + '",' + fields + "}"
    return (
        directions
        + "\nUse exactly these JSON keys and replace the placeholders. "
        + shape
        + "\n"
        + data
    )


def blind_prompt(row):
    return template(
        experiment.blind_prompt(row), row, '"amount":<integer>,"witness":<integer>'
    )


def reveal_prompt(row, first):
    return template(
        experiment.reveal_prompt(row, first),
        row,
        '"action":"<action>","fault":"<fault>","value":<integer>,"expected":<integer>',
    )


def run(folder, port=11510):
    if type(port) is not int or not 1024 <= port <= 65535:
        raise ValueError("Use an unprivileged local port")
    # Require the completed pilot before registering the follow-up design.
    from .archive import verify

    verify(DATA)
    with httpx.Client(
        base_url=f"http://127.0.0.1:{port}", trust_env=False, timeout=150
    ) as client:
        local.installed(client)
        runtime = client.get("/api/version").raise_for_status().json()["version"]
        folder.mkdir(exist_ok=False, parents=True)
        collect.write(
            folder / "registration.json", {"time": collect.now(), **manifest()}
        )
        seed = secrets.token_hex(16)
        cases = schedule(seed)
        prompts = [blind_prompt(r) for r in cases]
        collect.write(folder / "cases.json", {"seed": seed, "cases": cases})
        collect.write(folder / "blind-prompts.json", prompts)
        protocol.mark(folder, "commitment.json", protocol.PRE)
        collect.write(
            folder / "start.json",
            {
                "time": collect.now(),
                "runtime": runtime,
                "model": local.MODEL,
                "digest": local.DIGEST,
                "commitment": local.digest(folder / "commitment.json"),
            },
        )
        first = protocol.collect_round(client, folder, "blind-replies.json", prompts)
        protocol.mark(folder, "checkpoint.json", protocol.MID)
        reveal = [reveal_prompt(c, r) for c, r in zip(cases, first, strict=True)]
        collect.write(folder / "review-prompts.json", reveal)
        protocol.collect_round(client, folder, "review-replies.json", reveal)
        protocol.mark(folder, "seal.json", protocol.END)
