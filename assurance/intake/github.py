"""Read-only adapter for reviewed multi-file maps. No remote checkouts."""

import json
from zipfile import BadZipFile

from pydantic import BaseModel, ConfigDict, Field

from artifacts import sha, unpack
from github_import import github, reviewed_snapshot

from .evidence import MAX_FILES, MAX_XML, Packet, Policy, assess, canonical, decode


class Manifest(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid")
    repo: str
    pr: int = Field(gt=0)
    run: int = Field(gt=0)
    attempt: int = Field(gt=0)
    base: str
    tested: str
    mapping_sha256: str
    report_sha256: str


def fetch(policy: Policy, number: int, run_id: int, get=github):
    if type(number) is not int or type(run_id) is not int or min(number, run_id) < 1:
        raise ValueError("Expected positive PR and run IDs")
    try:
        return _fetch(policy, number, run_id, get)
    except (
        AttributeError,
        KeyError,
        TypeError,
        BadZipFile,
        UnicodeError,
        json.JSONDecodeError,
    ):
        raise ValueError("Malformed GitHub response or artifact") from None


def _fetch(policy, number, run_id, get):
    repo = policy.repo.lower()
    prefix = f"repos/{repo}"
    pull = f"{prefix}/pulls/{number}"
    workflow = f"{prefix}/actions/runs/{run_id}"

    def snapshot():
        pr = decode(get(pull))
        run = decode(get(workflow))
        return reviewed_snapshot(
            pr, run, repo, number, run_id, policy.workflow, MAX_FILES
        )

    before = snapshot()
    (head, _), (base, _), count, attempt, conclusion = before
    changes = decode(get(pull + "/files?per_page=100"))
    if not isinstance(changes, list) or len(changes) != count:
        raise ValueError("Incomplete file inventory")
    changed = []
    for item in changes:
        if item["status"] not in ("added", "modified", "removed", "renamed"):
            raise ValueError("Unsupported GitHub file status")
        changed.append(item["filename"])
        if item["status"] == "renamed":
            changed.append(item["previous_filename"])
    name = f"ri-junit-{attempt}"
    listing = decode(get(workflow + f"/artifacts?name={name}"))
    if listing["total_count"] != 1 or len(listing["artifacts"]) != 1:
        raise ValueError("Expected one artifact for this attempt")
    item = listing["artifacts"][0]
    if (
        item["expired"] is not False
        or item["name"] != name
        or type(item["id"]) is not int
        or item["id"] <= 0
        or not 0 < item["size_in_bytes"] <= MAX_XML + 8192
        or item["workflow_run"]["id"] != run_id
        or item["workflow_run"]["head_sha"] != head
    ):
        raise ValueError("Artifact is unavailable or belongs to a different run")
    raw = get(f"{prefix}/actions/artifacts/{item['id']}/zip")
    if len(raw) > MAX_XML + 8192 or item["digest"] != "sha256:" + sha(raw):
        raise ValueError("Artifact digest mismatch")
    bundle = unpack(raw, {"junit.xml", "run.json"})
    report = bundle["junit.xml"]
    if len(report) > MAX_XML or len(bundle["run.json"]) > 8192:
        raise ValueError("Evidence exceeds the size limit")
    expected = Manifest(
        repo=repo,
        pr=number,
        run=run_id,
        attempt=attempt,
        base=base,
        tested=head,
        mapping_sha256=canonical(policy.model_dump()),
        report_sha256=sha(report),
    )
    if Manifest.model_validate(decode(bundle["run.json"])) != expected:
        raise ValueError(
            "Artifact does not match the reviewed map, report, head or run"
        )
    if before != snapshot():
        raise ValueError("GitHub changed during import")
    return assess(
        Packet(
            policy=policy, revision=head, changed=changed, report=report.decode("utf-8")
        ),
        github={
            **expected.model_dump(),
            "archive": item["digest"],
            "conclusion": conclusion,
        },
    )
