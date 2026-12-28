import json

import pytest

from assurance.public_review import REFERENCE, capture, summarize


@pytest.fixture
def record():
    return json.loads(REFERENCE.read_text())


@pytest.mark.parametrize(
    "section,field,value",
    [
        ("pull", "head", "9" * 40),
        ("pull", "base", "bad"),
        ("pull", "changed_files", 7),
        ("pull", "additions", 0),
        ("run", "status", "queued"),
        ("run", "branch", "other"),
        ("run", "links", [22]),
        ("run", "event", "push"),
        ("run", "attempt", 2),
        ("run", "repository", "else/where"),
        ("run", "head_repository", "else/where"),
        ("run", "job_count", 3),
    ],
)
def test_reject_mismatched_public_record(record, section, field, value):
    record[section][field] = value
    with pytest.raises(ValueError):
        summarize(record)


def test_capture_strips_code_and_rechecks_head(record):
    repo = record["repository"]
    pr = record["pull"]
    run = record["run"]
    identity = {"full_name": repo, "private": False, "visibility": "public"}
    pull = {
        **pr,
        "head": {"repo": identity, "sha": pr["head"], "ref": pr["branch"]},
        "base": {"repo": identity, "sha": pr["base"]},
        "body": "excluded",
    }
    workflow = {
        **run,
        "repository": identity,
        "head_repository": identity,
        "run_attempt": run["attempt"],
        "head_branch": run["branch"],
        "head_sha": run["head"],
        "pull_requests": [],
    }
    jobs = [
        {
            **j,
            "run_attempt": j["attempt"],
            "head_sha": j["head"],
            "logs_url": "excluded",
        }
        for j in record["jobs"]
    ]
    prefix = "repos/" + repo
    actions = prefix + "/actions/runs/" + str(run["id"])
    rows = {
        prefix: identity,
        prefix + "/pulls/41": pull,
        actions: workflow,
        prefix + "/pulls/41/files?per_page=100": [
            {**f, "patch": "excluded"} for f in record["files"]
        ],
        actions + "/attempts/1/jobs?per_page=100": {
            "jobs": jobs,
            "total_count": len(jobs),
        },
    }

    def read(path):
        return json.dumps(rows[path])

    captured = capture(repo, 41, run["id"], read)
    assert "excluded" not in json.dumps(captured)
    assert captured == {**record, "observed": captured["observed"]}
    assert captured["assessment"]["verdict"] == "Insufficient evidence"
    assert captured["assessment"]["successful_jobs"] == 2

    def change(path):
        if "/files?" in path:
            pull["head"]["sha"] = "b" * 40
        return read(path)

    with pytest.raises(ValueError, match="Remote state"):
        capture(repo, 41, run["id"], change)
    identity["private"] = True
    with pytest.raises(ValueError, match="public"):
        capture(repo, 41, run["id"], read)


@pytest.mark.parametrize(
    "repo", ["user", "org/name?x", "../name", "-o/config", "a/b/c"]
)
def test_no_network_for_bad_identifiers(repo):
    with pytest.raises(ValueError):
        capture(repo, 1, 2, lambda path: pytest.fail("No call expected"))


def test_public_status_never_supplies_test_evidence(record):
    record["run"]["links"] = [41]
    record["jobs"][0]["conclusion"] = "failure"
    record["run"]["conclusion"] = "failure"
    result = summarize(record)
    assert result["successful_jobs"] == 1 and result["association"] == "PR and head"
    assert result["verdict"] == "Insufficient evidence"
    record["jobs"][1] = record["jobs"][0]
    with pytest.raises(ValueError, match="job list"):
        summarize(record)
