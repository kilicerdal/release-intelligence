"""Read-only, file and job level observations from a public GitHub PR."""

import argparse
import json
import re
from datetime import UTC, datetime
from pathlib import Path

from github_import import github

REFERENCE = Path("evaluation/public/pr41.json")


def require(condition, message):
    if not condition:
        raise ValueError(message)


def is_number(value):
    return type(value) is int and value > 0


def valid_repo(repo):
    return bool(
        re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9-]*/[A-Za-z0-9_-][A-Za-z0-9_.-]*", repo)
    )


def summarize(record):
    repo = record["repository"]
    pr = record["pull"]
    run = record["run"]
    jobs = record["jobs"]
    files = record["files"]
    require(
        valid_repo(repo) and record["visibility"] == "public",
        "Expected a public repository",
    )
    require(
        is_number(pr["number"]) and is_number(run["id"]) and is_number(run["attempt"]),
        "Invalid IDs",
    )
    require(
        all(re.fullmatch(r"[0-9a-f]{40}", x) for x in (pr["base"], pr["head"])),
        "Invalid revision",
    )
    require(
        run["event"] == "pull_request"
        and run["head"] == pr["head"]
        and run["branch"] == pr["branch"],
        "Workflow does not match PR head",
    )
    require(
        run["repository"] == repo and run["head_repository"] == repo,
        "Cross-repository evidence",
    )
    require(not run["links"] or pr["number"] in run["links"], "Different pull request")
    require(run["status"] == "completed" and run["conclusion"], "Unfinished workflow")
    require(
        0 < len(files) == pr["changed_files"] <= 100
        and len({f["filename"] for f in files}) == len(files),
        "Incomplete file list",
    )
    for counter in ("additions", "deletions"):
        counts = [f[counter] for f in files]
        require(
            all(type(n) is int and n >= 0 for n in counts)
            and sum(counts) == pr[counter],
            "Inconsistent changes",
        )
    require(
        0 < len(jobs) == run["job_count"] <= 100
        and len({j["id"] for j in jobs}) == len(jobs),
        "Incomplete job list",
    )
    for j in jobs:
        require(
            is_number(j["id"])
            and j["run_id"] == run["id"]
            and j["attempt"] == run["attempt"]
            and j["head"] == pr["head"]
            and j["conclusion"]
            and j["status"] == "completed",
            "Unrelated or unfinished job",
        )
    test_files = [
        f["filename"]
        for f in files
        if re.search(r"(^|/)(tests?/|test_)|\.(spec|test)\.", f["filename"])
    ]
    return {
        "successful_jobs": sum(j["conclusion"] == "success" for j in jobs),
        "test_paths": test_files,
        "association": "PR and head" if run["links"] else "Matching branch and head",
        "verdict": "Insufficient evidence",
        "reason": "Workflow status and changed test paths do not identify the assertions executed against the tested tree.",
    }


def capture(repo, number, run_id, get=github):
    require(
        valid_repo(repo) and is_number(number) and is_number(run_id), "Invalid request"
    )

    def read(path):
        return json.loads(get("repos/" + repo + path))

    def public():
        source = read("")
        require(
            source["full_name"] == repo
            and source["private"] is False
            and source["visibility"] == "public",
            "Only public repositories are supported",
        )

    def pull():
        row = read(f"/pulls/{number}")
        require(
            row["number"] == number
            and all(row[k]["repo"]["full_name"] == repo for k in ("base", "head")),
            "Wrong PR or fork",
        )
        return {
            **{
                k: row[k]
                for k in (
                    "title",
                    "number",
                    "state",
                    "merged_at",
                    "changed_files",
                    "additions",
                    "deletions",
                )
            },
            "head": row["head"]["sha"],
            "branch": row["head"]["ref"],
            "base": row["base"]["sha"],
        }

    def workflow():
        r = read(f"/actions/runs/{run_id}")
        require(r["id"] == run_id, "Run identity changed")
        return {
            **{
                k: r[k]
                for k in (
                    "id",
                    "name",
                    "path",
                    "event",
                    "status",
                    "conclusion",
                    "created_at",
                    "updated_at",
                )
            },
            "attempt": r["run_attempt"],
            "branch": r["head_branch"],
            "head": r["head_sha"],
            "repository": r["repository"]["full_name"],
            "head_repository": r["head_repository"]["full_name"],
            "links": [p["number"] for p in r["pull_requests"]],
        }

    public()
    pr = pull()
    run = workflow()
    changed = read(f"/pulls/{number}/files?per_page=100")
    files = [
        {k: f[k] for k in ("filename", "status", "additions", "deletions")}
        for f in changed
    ]
    job_list = read(
        f"/actions/runs/{run_id}/attempts/{run['attempt']}/jobs?per_page=100"
    )
    jobs = [
        {
            **{
                k: j[k]
                for k in (
                    "id",
                    "run_id",
                    "name",
                    "status",
                    "conclusion",
                    "started_at",
                    "completed_at",
                )
            },
            "head": j["head_sha"],
            "attempt": j["run_attempt"],
            "steps": [
                {"name": s["name"], "conclusion": s["conclusion"]} for s in j["steps"]
            ],
        }
        for j in job_list["jobs"]
    ]
    require(pr == pull() and run == workflow(), "Remote state changed during capture")
    public()
    result = {
        "repository": repo,
        "visibility": "public",
        "observed": datetime.now(UTC).isoformat(timespec="seconds"),
        "pull": pr,
        "run": {**run, "job_count": job_list["total_count"]},
        "files": files,
        "jobs": jobs,
    }
    return {**result, "assessment": summarize(result)}


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    sub = cli.add_subparsers(dest="action", required=True)
    fetch = sub.add_parser("capture")
    fetch.add_argument("repo")
    fetch.add_argument("number", type=int)
    fetch.add_argument("run_id", type=int)
    fetch.add_argument("--out", type=Path, required=True)
    verify = sub.add_parser("verify")
    verify.add_argument("file", type=Path, nargs="?", default=REFERENCE)
    args = cli.parse_args()
    if args.action == "capture":
        record = capture(args.repo, args.number, args.run_id)
        args.out.parent.mkdir(parents=True, exist_ok=True)
        with args.out.open("x") as output:
            json.dump(record, output, indent=2)
            output.write("\n")
    else:
        record = json.loads(args.file.read_text())
        require(summarize(record) == record["assessment"], "Assessment mismatch")
    print(record["repository"], record["pull"]["number"], record["assessment"])


if __name__ == "__main__":
    main()
