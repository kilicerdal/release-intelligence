"""Two rounds of first replies with a checkpoint before revealing any outputs."""

import secrets
from pathlib import Path

import httpx

from assurance.adjudication import protocol as local
from assurance.challenge import design, rules
from assurance.research import collect
from assurance.research import design as backend
from assurance.research import score as parser

from . import ROOT, experiment, scoring

PRE = ("registration.json", "cases.json", "blind-prompts.json")
MID = ("commitment.json", "start.json", "blind-replies.json")
END = ("checkpoint.json", "review-prompts.json", "review-replies.json")


def manifest():
    paths = [
        Path(m.__file__)
        for m in (experiment, scoring, design, rules, local, collect, backend, parser)
    ]
    return {
        "study": "blind-first-1",
        "model": local.MODEL,
        "digest": local.DIGEST,
        "options": backend.OPTIONS,
        "prior": local.hashes(experiment.PREVIOUS, "cases.json", "report.json"),
        "sample": "Four families, each with two clean charges, two shared faults, one program fault and one test fault. Exclude prior inputs including price permutations. The separate earlier baseline is retrospective.",
        "order": "Calculate all 24 amounts plus a numerical witness with only rule, inputs and ID. Seal those replies before sending a separate review prompt with the locked amount and program/test outputs. One request per case per round. No retries or selection.",
        "policies": "The model approves only a well-formed pair ending in PASS. Rules approve iff program and test both match the independent amount. Hybrid requires both approvals plus a correct blind amount. Count invalid replies as misses and require review. Advice only.",
        "metrics": "Count exact amounts, correct blind amounts for shared errors, explanation hits requiring both amount and numerical witness, and exact location (program, test, both, neither). Compare against the deterministic calculation and amount differences. No prose quality score.",
        "probe": "Change one specified integer. Exclude original, published and fresh inputs. Require agreement with two reference calculations and disagreement with the faulty program. Compare with the nearest allowed edit (prefer higher on ties) and all allowed edits. Count new detections over the nearest edit and distinct successful suggestions per source case, with every case in the denominator.",
        "sources": {
            p.relative_to(ROOT).as_posix(): local.digest(p)
            for p in [Path(__file__), *paths]
        },
    }


def mark(folder, name, files):
    collect.write(
        folder / name, {"time": collect.now(), "inputs": local.hashes(folder, *files)}
    )


def register(folder):
    folder.mkdir(parents=True, exist_ok=False)
    collect.write(folder / PRE[0], {"time": collect.now(), **manifest()})
    seed = secrets.token_hex(16)
    cases = experiment.schedule(seed)
    prompts = [experiment.blind_prompt(row) for row in cases]
    collect.write(folder / PRE[1], {"seed": seed, "cases": cases})
    collect.write(folder / PRE[2], prompts)
    mark(folder, MID[0], PRE)
    return cases, prompts


def collect_round(client, folder, name, prompts):
    replies = []
    for i, prompt in enumerate(prompts, 1):
        local.installed(client)
        replies.append(collect.call(client, local.MODEL, prompt))
        print(name, i, len(prompts), replies[-1]["reason"], flush=True)
    local.installed(client)
    collect.write(folder / name, replies)
    return replies


def run(folder, port=11510):
    if type(port) is not int or not 1024 <= port <= 65535:
        raise ValueError("Use an unprivileged local port")
    with httpx.Client(
        base_url=f"http://127.0.0.1:{port}", trust_env=False, timeout=150
    ) as client:
        local.installed(client)
        runtime = client.get("/api/version").raise_for_status().json()["version"]
        cases, prompts = register(folder)
        collect.write(
            folder / MID[1],
            {
                "time": collect.now(),
                "runtime": runtime,
                "model": local.MODEL,
                "digest": local.DIGEST,
                "commitment": local.digest(folder / MID[0]),
            },
        )
        first = collect_round(client, folder, MID[2], prompts)
        mark(folder, END[0], MID)
        reveal = [
            experiment.reveal_prompt(c, turn)
            for c, turn in zip(cases, first, strict=True)
        ]
        collect.write(folder / END[1], reveal)
        collect_round(client, folder, END[2], reveal)
        mark(folder, "seal.json", END)
