"""Read-only GitHub Pages preflight. The manual preview never invokes this step."""

import json
import os
import re
import subprocess


def github(path):
    """Use the job's read-only GitHub token. Never turn inputs into shell code."""
    result = subprocess.run(
        ["gh", "api", "--hostname", "github.com", "--method", "GET", path],
        check=True,
        capture_output=True,
        timeout=30,
    )
    return json.loads(result.stdout)


def checked(env, key, pattern):
    raw = env.get(key)
    if not isinstance(raw, str) or not re.fullmatch(pattern, raw):
        raise ValueError(f"Missing or invalid {key}.")
    return raw


def authorize(env, get=github):
    """Rebuild first, then read a specific completed run and the current branch."""
    repo = checked(
        env,
        "GITHUB_REPOSITORY",
        r"[A-Za-z0-9][A-Za-z0-9-]{0,38}/[A-Za-z0-9_-][A-Za-z0-9_.-]{0,99}",
    )
    commit = checked(env, "APPROVED_COMMIT", "[a-f0-9]{40}")
    digest = checked(env, "APPROVED_SHA256", "[a-f0-9]{64}")
    run_id = checked(env, "EVIDENCE_RUN_ID", "[1-9][0-9]{0,19}")
    if env.get("GITHUB_REF") != "refs/heads/main" or env.get("GITHUB_SHA") != commit:
        raise ValueError("This dispatch does not match the reviewed main commit.")
    if env.get("HTML_SHA256") != digest:
        raise ValueError("The rebuilt HTML differs from the reviewed digest.")
    run = get(f"repos/{repo}/actions/runs/{run_id}")
    if (
        not isinstance(run, dict)
        or type(run.get("id")) is not int
        or str(run["id"]) != run_id
        or run.get("event") != "push"
        or run.get("path") != ".github/workflows/evidence.yml"
        or run.get("head_sha") != commit
        or run.get("head_branch") != "main"
        or run.get("status") != "completed"
        or run.get("conclusion") != "success"
        or type(run.get("run_attempt")) is not int
        or run["run_attempt"] < 1
        or any(
            not isinstance(run.get(side), dict) or run[side].get("full_name") != repo
            for side in ("repository", "head_repository")
        )
    ):
        raise ValueError(
            "Expected a successful Release evidence push run for this main commit."
        )
    branch = get(f"repos/{repo}/branches/main")
    if (
        not isinstance(branch, dict)
        or branch.get("name") != "main"
        or not isinstance(branch.get("commit"), dict)
        or branch["commit"].get("sha") != commit
    ):
        raise ValueError("Main has changed since review. Repeat the rehearsal.")
    return run["run_attempt"]


def main():
    try:
        attempt = authorize(os.environ)
    except (OSError, subprocess.SubprocessError, json.JSONDecodeError, UnicodeError):
        raise SystemExit(
            "Unable to confirm the evidence run and main branch."
        ) from None
    except ValueError as exc:
        raise SystemExit(str(exc)) from None
    print(
        f"Verified main commit and HTML against the approval. Evidence run {os.environ['EVIDENCE_RUN_ID']} · Attempt {attempt}."
    )


if __name__ == "__main__":
    main()
