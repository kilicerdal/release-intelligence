"""Register an unmodified design before generating any questions or local replies."""

import secrets
from pathlib import Path

import httpx

from assurance.adjudication import protocol as local
from assurance.blind import scoring
from assurance.research import collect
from assurance.research import design as backend
from assurance.research import score as parser
from assurance.research.design import OPTIONS

from . import ROOT, design, rules, score


def manifest():
    sources = [
        Path(m.__file__)
        for m in (design, rules, score, collect, scoring, parser, local, backend)
    ]
    return {
        "study": "shared-assumption-1",
        "model": local.MODEL,
        "digest": local.DIGEST,
        "options": OPTIONS,
        "sample": "Four synthetic families outside the earlier six. Per family, four correct charges, four shared defects, two faulty program charges and two mistaken test expectations. One first reply per charge. No retries.",
        "controls": "For every shared fault, also score a synthetic PASS that copies the incorrect price. These 16 controls are excluded from every model total.",
        "definitions": "An exact reply needs the correct ID, PASS or HOLD, and integer amount. A triple error means all three amounts match the same wrong value and the model cited that receipt. An escape needs an unsupported PASS. The reference and independent evaluator must agree on every correct charge.",
        "cost": score.ASSUMPTIONS,
        "scope": "Count every HOLD, REVIEW or invalid reply as one manual review. Each unsupported PASS adds one remediation workload. Minutes are hypothetical. Compare actual review need to a clean charge. No model recommendation can authorize release.",
        "sources": {
            p.relative_to(ROOT).as_posix(): local.digest(p)
            for p in [Path(__file__), *sources]
        },
    }


def register(folder):
    folder.mkdir(exist_ok=False, parents=True)
    collect.write(folder / "registration.json", {"time": collect.now(), **manifest()})
    seed = secrets.token_hex(16)
    cases = design.schedule(seed)
    for case in cases:
        if rules.calculate(case["family"], case["inputs"])[0] != case["expected"]:
            raise ValueError("Reference cross-check failed before inference")
    prompts = [design.query(c) for c in cases]
    collect.write(folder / "prompts.json", prompts)
    collect.write(folder / "cases.json", {"seed": seed, "cases": cases})
    collect.write(
        folder / "commitment.json",
        {
            "time": collect.now(),
            "inputs": local.hashes(
                folder, "registration.json", "prompts.json", "cases.json"
            ),
        },
    )
    return prompts


def run(folder, port=11510):
    if not 1024 <= port <= 65535:
        raise ValueError("Use a local unprivileged port")
    with httpx.Client(
        base_url=f"http://127.0.0.1:{port}", timeout=120, trust_env=False
    ) as client:
        local.installed(client)
        runtime = client.get("/api/version").raise_for_status().json()["version"]
        prompts = register(folder)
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
        replies = []
        for i, prompt in enumerate(prompts, 1):
            replies.append(collect.call(client, local.MODEL, prompt))
            print(local.MODEL, i, len(prompts), replies[-1]["reason"], flush=True)
            local.installed(client)
        collect.write(folder / "replies.json", replies)
        collect.write(
            folder / "seal.json",
            {
                "time": collect.now(),
                "inputs": local.hashes(
                    folder, "commitment.json", "start.json", "replies.json"
                ),
            },
        )
