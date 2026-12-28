"""Offline checks for the optional public tour and hosted run summaries."""

import hashlib
import subprocess

import pytest
import yaml

from scripts import launch


def workflow(name):
    return yaml.safe_load(
        (launch.ROOT / ".github/workflows" / f"{name}.yml").read_text()
    )


def test_cli_prints_only_a_dynamic_main_badge_until_a_site_is_known(capsys):
    launch.main(["links", "Org/demo"])
    base = "https://github.com/Org/demo/actions/workflows/evidence.yml"
    assert capsys.readouterr().out == (
        f"[![Release evidence]({base}/badge.svg?branch=main)]({base})\n"
    )


@pytest.mark.parametrize(
    "repo, site",
    [
        ("org/demo", "https://org.github.io/demo/"),
        ("org/org.github.io", "https://org.github.io/"),
        ("org/demo", "https://show.example.org/"),
    ],
)
def test_cli_uses_the_supplied_https_pages_output(capsys, repo, site):
    launch.main(["links", repo, "--page-url", site])
    assert capsys.readouterr().out == (
        f"{launch.links(repo)} · [Open the interactive tour]({site})\n"
    )


@pytest.mark.parametrize(
    "repo, site",
    [
        ("demo", None),
        ("org/..", None),
        ("org/demo\n[bad](url)", None),
        ("org/demo", "http://org.github.io/demo/"),
        ("org/demo", "https://another.github.io/demo/"),
        ("org/demo", "https://org.github.io/"),
        ("org/demo", "https://org.github.io/different/"),
        ("org/demo", "https://bad..example.org/"),
        ("org/demo", "https://example.org/../demo"),
        ("org/demo", "https://example.org/)\n[bad](url)"),
        ("org/demo", "https://example.org/?token=private"),
    ],
)
def test_reject_unsafe_or_mismatched_markdown(repo, site):
    with pytest.raises(ValueError):
        launch.links(repo, site)


def test_stage_only_the_canonical_file_and_report_its_digest(tmp_path, capsys):
    target = tmp_path / "tour"
    launch.main(["stage", str(target)])
    assert list(target.iterdir()) == [target / "index.html"]
    body = (target / "index.html").read_bytes()
    assert body == launch.TOUR.read_bytes()
    assert capsys.readouterr().out.strip() == hashlib.sha256(body).hexdigest()
    (target / "local.txt").write_text("exclude")
    with pytest.raises(FileExistsError):
        launch.stage(target)


def test_stage_rejects_truncated_or_linked_html(tmp_path, monkeypatch):
    source = tmp_path.resolve() / "index.html"
    monkeypatch.setattr(launch, "TOUR", source)
    target = tmp_path / "tour"
    source.write_bytes(b"<!DOCTYPE html>")
    with pytest.raises(ValueError, match="complete"):
        launch.stage(target)
    source.unlink()
    source.symlink_to(launch.ROOT / "demo/interactive/index.html")
    with pytest.raises(ValueError, match="regular"):
        launch.stage(target)
    assert not target.exists()


def test_pages_is_manual_public_main_only_and_defaults_to_artifact_only():
    pages = workflow("pages")
    events = pages[True]  # PyYAML treats an unquoted "on" as a boolean.
    assert list(events) == ["workflow_dispatch"]
    publish = events["workflow_dispatch"]["inputs"]["publish"]
    assert publish["type"] == "boolean" and publish["default"] is False
    assert pages["permissions"] == {}
    build, deploy = (pages["jobs"][job] for job in ("build", "deploy"))
    for job in (build, deploy):
        assert "github.ref == 'refs/heads/main'" in job["if"]
        assert "github.event.repository.visibility == 'public'" in job["if"]
    assert build["permissions"] == {"contents": "read"}
    assert (
        set(deploy["needs"]) == {"build", "authorize"}
        and "inputs.publish" in deploy["if"]
    )
    assert deploy["permissions"] == {"pages": "write", "id-token": "write"}
    assert deploy["environment"]["name"] == "github-pages"
    assert deploy["environment"]["url"] == "${{ steps.deployment.outputs.page_url }}"
    assert [s["uses"] for s in deploy["steps"] if "uses" in s] == [
        "actions/deploy-pages@v4"
    ]


def test_pages_upload_follows_rebuild_and_single_file_staging():
    steps = workflow("pages")["jobs"]["build"]["steps"]
    upload = next(
        s for s in steps if s.get("uses") == "actions/upload-pages-artifact@v4"
    )
    assert upload["with"] == {"path": "${{ runner.temp }}/tour", "retention-days": 1}
    commands = "\n".join(s.get("run", "") for s in steps[: steps.index(upload)])
    assert (
        commands.index("npm ci")
        < commands.index("node scripts/studio.cjs --check")
        < commands.index('python3 scripts/launch.py stage "$RUNNER_TEMP/tour"')
    )
    assert steps[-1]["env"]["ARTIFACT_ID"] == "${{ steps.upload.outputs.artifact_id }}"


def test_evidence_receipt_depends_on_both_jobs_and_keeps_measurements_private():
    jobs = workflow("evidence")["jobs"]
    receipt = jobs["receipt"]
    assert set(receipt["needs"]) == {"verify", "recovery"}
    assert receipt["if"].startswith("success()")
    uploads = [
        step["with"]["path"]
        for step in jobs["verify"]["steps"]
        if step.get("uses", "").startswith("actions/upload-artifact@")
        and step.get("if") == "success()"
    ]
    assert len(uploads) == 1
    assert set(uploads[0].splitlines()) == {
        ".local/public-summary.json",
        ".local/public-summary.md",
        ".local/public-cases.json",
        ".local/check_executions.py",
    }
    assert "benchmarks.json" not in uploads[0]


@pytest.mark.parametrize("name, job", [("evidence", "receipt"), ("pages", "build")])
def test_hosted_summaries_use_the_actual_repository_and_valid_shell(name, job):
    steps = workflow(name)["jobs"][job]["steps"]
    command = steps[-1]["run"]
    assert 'python3 scripts/launch.py links "$GITHUB_REPOSITORY"' in command
    assert '>> "$GITHUB_STEP_SUMMARY"' in command
    subprocess.run(["bash", "-n"], input=command, text=True, check=True)
