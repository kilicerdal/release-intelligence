"""Offline rehearsal of the importer's PR boundary, without gh, services or credentials.

This small archive checks provenance only. tests/test_artifacts.py separately
imports the complete collector bundle into a disposable database.
"""

import base64
import json

import pytest

from analysis_engine import ROOT, SOURCE
from github_import import fetch
from tests.test_artifacts import encoded, github_fixture


def demo(problem=None):
    base = (ROOT / "demo/settlement.before").read_bytes()
    candidate = (ROOT / SOURCE).read_bytes()
    assert base != candidate
    run = {"version": 2, "probe": problem == "diagnostic"}
    original = github_fixture({"run.json": encoded(run)}, "success")

    def get(path):
        raw = original(path)
        if path.endswith("/pulls/42"):
            pr = json.loads(raw)
            pr["draft"] = problem == "draft"
            pr["base"]["ref"] = "ri-demo/baseline"
            pr["head"]["ref"] = "ri-demo/retry"
            for side in ("base", "head"):
                pr[side]["repo"] = {"full_name": "example/demo"}
            return encoded(pr)
        if path.endswith("/actions/runs/70"):
            workflow = json.loads(raw)
            if problem in ("push", "workflow_dispatch"):
                workflow["event"] = problem
            if problem == "other_base":
                workflow["pull_requests"][0]["base"]["sha"] = "c" * 40
            return encoded(workflow)
        if "/contents/" in path:
            current = base64.b64decode(json.loads(raw)["content"])
            if problem == "baseline_already_contains_candidate" and current == base:
                return encoded({"content": base64.b64encode(candidate).decode()})
            if problem == "unexpected_head" and current == candidate:
                return encoded({"content": base64.b64encode(base).decode()})
        return raw

    return fetch("example/demo", 42, 70, get)


def test_exact_pr_head_and_previous_provider_are_accepted():
    files, metadata = demo()
    observed = json.loads(files["run.json"])
    assert metadata["base"] == "ri-demo/baseline"
    assert metadata["branch"] == "ri-demo/retry"
    assert metadata["tested"] == metadata["head"] == observed["tested"]
    assert metadata["checkout"] == "head"
    assert metadata["run"] == int(observed["run"]) == 70
    assert metadata["attempt"] == int(observed["attempt"]) == 2
    assert metadata["base_sha"] != metadata["head"]


@pytest.mark.parametrize(
    ("problem", "reason"),
    [
        ("baseline_already_contains_candidate", "Checkout does not match"),
        ("unexpected_head", "Checkout does not match"),
        ("other_base", "Workflow does not match"),
        ("push", "Workflow does not match"),
        ("workflow_dispatch", "Workflow does not match"),
        ("draft", "open, reviewable pull request"),
        ("diagnostic", "head evidence"),
    ],
)
def test_incompatible_rehearsal_is_rejected(problem, reason):
    with pytest.raises(ValueError, match=reason):
        demo(problem)


@pytest.mark.parametrize("side", ["head", "base"])
@pytest.mark.parametrize("phase", ["initial", "repeat"])
@pytest.mark.parametrize(
    "problem", ["absent", "null", "unnamed", "empty", "foreign", "missing-ref"]
)
def test_explicit_repository_and_ref_required_on_every_read(side, phase, problem):
    fixture = github_fixture(
        {"run.json": encoded({"version": 2, "probe": False})}, "success"
    )
    reads = 0

    def get(path):
        nonlocal reads
        data = fixture(path)
        if path.endswith("/pulls/42"):
            reads += 1
            if reads == (1 if phase == "initial" else 2):
                pr = json.loads(data)
                if problem == "absent":
                    del pr[side]["repo"]
                elif problem == "missing-ref":
                    del pr[side]["ref"]
                else:
                    pr[side]["repo"] = {
                        "null": None,
                        "unnamed": {},
                        "empty": {"full_name": ""},
                        "foreign": {"full_name": "fork/demo"},
                    }[problem]
                return encoded(pr)
        return data

    with pytest.raises(ValueError, match="explicit"):
        fetch("example/demo", 42, 70, get)
    assert reads == (1 if phase == "initial" else 2)


@pytest.mark.parametrize(
    "issue",
    [
        "head",
        "base",
        "run-owner",
        "head-owner",
        "conclusion",
        "attempt",
        "linked-ref",
        "linked-sha",
    ],
)
def test_same_hash_does_not_hide_changed_branches_or_workflow(issue):
    fixture = github_fixture(
        {"run.json": encoded({"version": 2, "probe": False})}, "success"
    )
    downloaded = False

    def get(path):
        nonlocal downloaded
        raw = fixture(path)
        if path.endswith("/zip"):
            downloaded = True
        elif downloaded and path.endswith("/pulls/42") and issue in ("head", "base"):
            pr = json.loads(raw)
            pr[issue]["ref"] = "moved"
            return encoded(pr)
        elif downloaded and path.endswith("/actions/runs/70"):
            run = json.loads(raw)
            linked = run["pull_requests"][0]
            if issue in ("head", "base"):
                linked[issue]["ref"] = "moved"
                if issue == "head":
                    run["head_branch"] = "moved"
            elif issue in ("run-owner", "head-owner"):
                del run["repository" if issue == "run-owner" else "head_repository"]
            elif issue == "conclusion":
                run["conclusion"] = "failure"
            elif issue == "attempt":
                run["run_attempt"] += 1
            elif issue == "linked-ref":
                linked["base"]["ref"] = "other"
            elif issue == "linked-sha":
                linked["head"]["sha"] = "0" * 40
            return encoded(run)
        return raw

    with pytest.raises(
        ValueError, match="changed during import|Workflow does not match"
    ):
        fetch("example/demo", 42, 70, get)
    assert downloaded
