"""Read an existing Northstar evidence workflow. Never execute imported code."""

import argparse
import base64
import json
import re
import subprocess

from analysis_engine import ROOT, SOURCE, connect
from artifacts import BROWSER_FILES, LIMIT, REQUIRED, persist, sha, unpack
from observations import evidence_object


def github(path):
    return subprocess.run(
        ["gh", "api", "--hostname", "github.com", "--method", "GET", path],
        check=True,
        stdout=subprocess.PIPE,
        timeout=90,
    ).stdout


def same_repository(value, expected):
    """GitHub owner and repository names are case insensitive. Refs are exact."""
    name = value.get("full_name") if isinstance(value, dict) else None
    return isinstance(name, str) and name.isascii() and name.lower() == expected.lower()


def pull_identity(pr, repo, number):
    """Require explicit ownership even when reading a pull through its base URL."""
    if (
        not isinstance(pr, dict)
        or type(pr.get("number")) is not int
        or pr["number"] != number
        or pr.get("state") not in ("open", "closed")
        or type(pr.get("draft")) is not bool
    ):
        raise ValueError("Invalid pull request identity")
    result = []
    for key in ("head", "base"):
        side = pr.get(key)
        if not isinstance(side, dict) or not same_repository(side.get("repo"), repo):
            raise ValueError(
                "Expected explicit same-repository head and base identities"
            )
        ref, commit = side.get("ref"), side.get("sha")
        if (
            not isinstance(ref, str)
            or not ref.isprintable()
            or not ref
            or any(c.isspace() for c in ref)
            or not isinstance(commit, str)
            or not re.fullmatch("[0-9a-f]{40}", commit)
        ):
            raise ValueError("Expected explicit pull request branches and revisions")
        result.append((commit, ref))
    return tuple(result)


def reviewed_snapshot(pr, run, repo, number, run_id, workflow, limit):
    """Bind the evidence to a stable PR and completed workflow on both reads."""
    head, base = pull_identity(pr, repo, number)
    count = pr.get("changed_files")
    if (
        pr["state"] != "open"
        or pr["draft"]
        or head[0] == base[0]
        or type(count) is not int
        or not 1 <= count <= limit
    ):
        raise ValueError(
            "Expected an open, reviewable pull request within the file limit"
        )
    if (
        not isinstance(run, dict)
        or type(run.get("id")) is not int
        or run["id"] != run_id
        or run.get("event") != "pull_request"
        or not same_repository(run.get("repository"), repo)
        or not same_repository(run.get("head_repository"), repo)
        or run.get("head_sha") != head[0]
        or run.get("head_branch") != head[1]
        or run.get("status") != "completed"
        or run.get("path") != workflow
        or run.get("conclusion") not in ("success", "failure")
        or type(run.get("run_attempt")) is not int
        or run["run_attempt"] < 1
        or not isinstance(run.get("pull_requests"), list)
    ):
        raise ValueError("Workflow does not match the pull request")
    linked = [
        item
        for item in run["pull_requests"]
        if isinstance(item, dict)
        and type(item.get("number")) is int
        and item["number"] == number
    ]
    if len(linked) != 1:
        raise ValueError("Workflow does not match the pull request")
    for side, expected in (("head", head), ("base", base)):
        target = linked[0].get(side)
        if (
            not isinstance(target, dict)
            or (target.get("sha"), target.get("ref")) != expected
        ):
            raise ValueError(
                "Workflow does not match the pull request revisions and refs"
            )
    return head, base, count, run["run_attempt"], run["conclusion"]


def fetch(repo, number, run_id, get=github):
    if (
        not re.fullmatch(r"[A-Za-z0-9_-]+/[A-Za-z0-9_-][A-Za-z0-9_.-]*", repo)
        or type(number) is not int
        or type(run_id) is not int
        or min(number, run_id) < 1
    ):
        raise ValueError("Expected owner/repository and positive IDs")
    prefix = f"repos/{repo}"
    pull = f"{prefix}/pulls/{number}"
    workflow = f"{prefix}/actions/runs/{run_id}"

    def snapshot(pr, run):
        return reviewed_snapshot(
            pr, run, repo, number, run_id, ".github/workflows/evidence.yml", 1
        )

    pr_raw = get(pull)
    run_raw = get(workflow)
    pr, run = evidence_object(pr_raw), evidence_object(run_raw)
    initial = snapshot(pr, run)
    head = pr["head"]["sha"]
    changes_raw = get(pull + "/files")
    changes = json.loads(changes_raw)
    if (
        pr["changed_files"] != 1
        or len(changes) != 1
        or changes[0]["filename"] != SOURCE
        or changes[0]["status"] != "modified"
    ):
        raise ValueError("Only a single Northstar settlement change is supported")
    for ref, path in [(head, SOURCE), (pr["base"]["sha"], "demo/settlement.before")]:
        content = json.loads(get(f"{prefix}/contents/{SOURCE}?ref={ref}"))
        if base64.b64decode(content["content"]) != (ROOT / path).read_bytes():
            raise ValueError("Checkout does not match settlement source")
    attempt = run["run_attempt"]
    listing = json.loads(get(workflow + f"/artifacts?name=release-evidence-{attempt}"))
    if listing["total_count"] != 1:
        raise ValueError("Expected exactly one evidence archive for this attempt")
    item = listing["artifacts"][0]
    if (
        item["expired"]
        or item["size_in_bytes"] > LIMIT
        or item["name"] != f"release-evidence-{attempt}"
    ):
        raise ValueError("Archive unavailable")
    archive = get(f"{prefix}/actions/artifacts/{item['id']}/zip")
    if "sha256:" + sha(archive) != item["digest"]:
        raise ValueError("GitHub archive digest mismatch")
    files = unpack(
        unpack(archive, {"evidence.zip"})["evidence.zip"], REQUIRED | BROWSER_FILES
    )
    info = json.loads(files["run.json"])
    if info.get("tested") != head or info["probe"]:
        raise ValueError("A merge revision cannot serve as head evidence")
    if (info["head"], info["run"], info["attempt"]) != (
        head,
        str(run_id),
        str(attempt),
    ):
        raise ValueError("Bundle provenance mismatch")
    if initial != snapshot(evidence_object(get(pull)), evidence_object(get(workflow))):
        raise ValueError("Pull request or workflow changed during import")
    return files, {
        "repo": repo.lower(),
        "base_sha": pr["base"]["sha"],
        "tested": head,
        "checkout": "head",
        "collector": info["version"],
        "archive": item["digest"],
        "number": number,
        "head": head,
        "title": pr["title"],
        "branch": pr["head"]["ref"],
        "base": pr["base"]["ref"],
        "run": run_id,
        "attempt": attempt,
        "conclusion": run["conclusion"],
        "originals": {
            "pull.json": pr_raw,
            "workflow.json": run_raw,
            "changes.json": changes_raw,
            "artifact.json": json.dumps(item, indent=2).encode(),
        },
    }


def refresh(repo, number, get=github):
    """Remember a new head even if its workflow has not completed yet."""
    if (
        not re.fullmatch(r"[A-Za-z0-9_-]+/[A-Za-z0-9_-][A-Za-z0-9_.-]*", repo)
        or number < 1
    ):
        raise ValueError("Invalid PR identity")
    with connect() as db:
        db.execute((ROOT / "schema.sql").read_text())
        db.execute(
            "SELECT pg_advisory_xact_lock(hashtextextended(%s,0))",
            (f"{repo.lower()}/{number}",),
        )
        pr = evidence_object(get(f"repos/{repo}/pulls/{number}"))
        pull_identity(pr, repo, number)
        db.execute(
            """INSERT INTO review_targets (repo,number,head,base,active) VALUES(%s,%s,%s,%s,%s)
            ON CONFLICT(repo,number) DO UPDATE SET head=excluded.head,base=excluded.base,
            active=excluded.active,observed=clock_timestamp()""",
            (
                repo.lower(),
                number,
                pr["head"]["sha"],
                pr["base"]["sha"],
                pr["state"] == "open" and not pr["draft"],
            ),
        )


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("repo")
    cli.add_argument("pr", type=int)
    cli.add_argument("run", type=int, nargs="?")
    args = cli.parse_args()
    refresh(args.repo, args.pr)
    if args.run:
        print("Imported analysis", persist(*fetch(args.repo, args.pr, args.run))[0])
