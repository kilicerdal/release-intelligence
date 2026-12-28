"""Project the public PR snapshots into the portable evidence center without job logs."""

import argparse
import json
from pathlib import Path

from assurance.public_review import summarize
from scripts.check_executions import SCHEMA, canonical, digest, verify
from scripts.pr_assessment import replay
from scripts.replay_webkit import check as check_replay

ROOT = Path(__file__).resolve().parents[1] / "evaluation"
LAUNCH = ROOT / "launch"
PROJECTS = (
    (
        "SettlementLab",
        "launch/settlement.json",
        "kilicerdal/settlementlab",
        37,
        51922401574,
    ),
    (
        "Healthcare Quality Lab",
        "launch/healthcare.json",
        "kilicerdal/healthcare-quality-lab",
        27,
        51927097865,
    ),
    (
        "Agent Reliability Lab",
        "public/pr41.json",
        "kilicerdal/agent-reliability-lab",
        41,
        51920239189,
    ),
)


def project(label, path, repo, number, run_id):
    record = json.loads((ROOT / path).read_bytes())
    assessment = summarize(record)
    pr, run = record["pull"], record["run"]
    if (record["repository"], pr["number"], run["id"], record["assessment"]) != (
        repo,
        number,
        run_id,
        assessment,
    ):
        raise ValueError("Public record changed")
    if not pr["merged_at"] or run["conclusion"] != "success":
        raise ValueError("Expected a merged PR and a successful workflow")
    return dict(
        label=label,
        repo=repo,
        number=number,
        workflow=run_id,
        title=pr["title"],
        head=pr["head"],
        files=pr["changed_files"],
        jobs=len(record["jobs"]),
        attempt=run["attempt"],
        observed=record["observed"][:10],
        **assessment,
    )


# Pin original sanitized captures. A change requires a fresh evidence review.
FINGERPRINTS = {
    "launch/payment-focus.json": "dffc524cb8abb7c4c9b7a6e6bbbee1418335cd41e12ec663749684c2e6cf2672",
    "self-review15.json": "0db4d9c7ed8f760f0fc6850fceb3d7d12161c217059a49ff75f7f7fdfd3a7e85",
    "public/pr41.json": "9a55806e11e84b972f0fb5de69af1dda8bee25075eda704d4799fbdb3bd53c88",
    "launch/healthcare.json": "f98bcd4db5f8c13a9e9fd8df695763a277f30b5e22df1e81f32d013254a63159",
    "launch/settlement.json": "a7add6ed4fe6430c9a0b8dc06f18d5271f5b6d1dc25e85aa6df3a0d8653d0ff4",
    "launch/initial-timeouts.json": "3e4badfbb3c2ba90b9fc28e542d7de4154dec992dcc9ef7830b5c6ee412470e6",
    "launch/candidate-executions.json": "34b9579f78795b090f22036d5cc2aa734e22ec9b5f350929154e0052eee55f75",
    "launch/candidate-verification.json": "47440c16fe9edeb7e2ec64f94fef9e41ff5027f41f9aeb225a23f0621ad10e29",
    "launch/hosted.json": "80494108540087857fa1d3c6932980c8fe0866117689459ce51bcf745b3f9443",
    "launch/recovery.json": "0970c07b77fb8e11c69695a3c3b391772d1b974e8927d634a9308dddafb4db0a",
    "launch/webkit.json": "b03c3800004bc40e5883b492dc894bb7cad548c02781c9db1773888a2a98658a",
}


def proposal_claim(proposals, reviews):
    """Keep missing merge evidence distinct from the additional image requirement."""
    heads = {
        p["number"]
        for p in proposals
        if p["tested"] == p["head"] and p["tested"] != p["base"]
    }
    images = {p["number"] for p in proposals if "Dockerfile" in p["changed"]}
    if len(proposals) != 8 or heads != set(range(1, 9)) or set(reviews) != heads:
        raise ValueError("Unexpected proposal or merge evidence")
    if images != {1, 3}:
        raise ValueError("Unexpected image changes")
    for number, result in reviews.items():
        blocked = number in images
        if (
            result["missing"] != (["runtime::image"] if blocked else [])
            or result["decision"] != ("BLOCK" if blocked else "REVIEW")
            or result["unmapped"]
        ):
            raise ValueError("Unexpected image or merge assessment")
    return f"All {len(heads)} proposals lacked a tested merge. Two also lacked hosted image checks."


def check_claim(document, claim):
    if " ".join(document.split()).count(claim) != 1:
        raise ValueError("Incorrect or duplicated proposal evidence")


def validate():
    for name, expected in FINGERPRINTS.items():
        if digest((ROOT / name).read_bytes()) != expected:
            raise ValueError(f"Changed historical evidence: {name}")
    raw = (LAUNCH / "hosted.json").read_bytes()
    summary = json.loads(raw)
    archived_cases = (LAUNCH / "candidate-executions.json").read_bytes()
    archived_summary = (LAUNCH / "candidate-verification.json").read_bytes()
    verify(archived_cases, archived_summary)
    inventory = json.loads(archived_cases)["runs"]["full"]
    cases = canonical(
        {"schema": SCHEMA, "summary_sha256": digest(raw), "runs": {"ci": inventory}}
    )
    if (
        digest(cases)
        != "b43376be8ef9a32c35d01a15b22977038d6d5c9b4edaae3e707fcc4380f8553f"
    ):
        raise ValueError("Case file differs from GitHub's recorded artifact")
    verify(
        cases,
        raw,
        commit="70349e67b9a913e636b167fb3073023f8eac30d5",
        run_id="52317109823",
        attempt="1",
        recovery=(LAUNCH / "recovery.json").read_bytes(),
    )
    # Preserve the independent RC snapshot. A new launch cannot rewrite the prior result.
    previous = json.loads(archived_summary)["full"]
    if any(
        previous[k] != summary["runs"]["ci"][k]
        for k in ("suites", "passed", "projects", "dashboard", "portable")
    ):
        raise ValueError("Historical runs disagree")
    verify(
        (ROOT / "v15.0/executions.json").read_bytes(),
        (ROOT / "v15.0/verification.json").read_bytes(),
    )
    check_replay(json.loads((LAUNCH / "webkit.json").read_bytes()))
    failure = json.loads((LAUNCH / "initial-timeouts.json").read_bytes())
    if (
        failure["counts"]["failures"],
        sorted((i["project"], i["source"], i["category"]) for i in failure["cases"]),
    ) != (
        2,
        [
            ("webkit", "e2e/experience.spec.ts", "timeout"),
            ("webkit", "e2e/intake.spec.ts", "timeout"),
        ],
    ):
        raise ValueError("Unexpected original incident")
    reviews = replay()
    proposals = json.loads((ROOT / "self-review15.json").read_bytes())["proposals"]
    return {
        "summary": proposal_claim(proposals, reviews),
        "public": [project(*row) for row in PROJECTS],
        "reviews": [
            {
                "number": n,
                "decision": r["decision"],
                "missing": r["missing"],
                "policy": list(r["rules"]),
            }
            for n, r in sorted(reviews.items())
        ],
    }


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--build", action="store_true")
    args = cli.parse_args()
    destination = LAUNCH / "portfolio.json"
    data = json.dumps(validate(), indent=2, ensure_ascii=False) + "\n"
    if args.build:
        destination.write_text(data)
    elif destination.read_text() != data:
        raise ValueError("Rebuild the cross-project index")
    print(
        "3 public PRs · archived CI and recovery identity · historical browser controls checked"
    )


if __name__ == "__main__":
    main()
