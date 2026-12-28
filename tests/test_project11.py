"""Large test inventories and revision-bound browser exports."""

import json
from pathlib import Path

import pytest
from pydantic import ValidationError

from assurance.field import project
from assurance.field.packet import MAX_RESULTS, MAX_SELECTION, ProjectPacket
from assurance.history import gitstore
from assurance.intake.evidence import Packet, canonical, inventory
from assurance.rollout import cli


def report(count):
    cases = "".join(f'<testcase classname="Suite" name="n{i}"/>' for i in range(count))
    return f'<testsuite tests="{count}">{cases}</testsuite>'


def packet(base, head, count=1):
    value = {
        "schema": "ri-review-2",
        "comparison": {"base": base, "head": head},
        "revision": head,
        "changed": ["src/book.py"],
        "report": report(count),
        "policy": {
            "repo": "local/library",
            "workflow": ".github/workflows/check.yml",
            "dependencies": [],
            "requirements": [
                {
                    "key": "BOOK-42",
                    "title": "Due date is inclusive",
                    "severity": "Critical",
                    "paths": ["src/book.py"],
                    "tests": [f"Suite::n{i}" for i in range(count)],
                }
            ],
        },
    }
    bind(value)
    return value


def bind(value):
    comparison = value["comparison"]
    comparison["digest"] = canonical(
        [
            value["schema"],
            value["policy"]["repo"],
            comparison["base"],
            comparison["head"],
            sorted(value["changed"]),
        ]
    )


@pytest.fixture
def repo(tmp_path, monkeypatch):
    path = gitstore.build(
        tmp_path / "example",
        [
            ("main", None, {"src/book.py": b"initial\n"}),
            ("main", 1, {"src/book.py": b"earlier\n"}),
            ("main", 2, {"src/book.py": b"current\n"}),
        ],
    )
    monkeypatch.chdir(path)
    return [gitstore.resolve(path, ref) for ref in ("main~2", "main~1", "main")]


def enforce(capsys, record, code, *refs, command="analyze"):
    Path("review.json").write_text(json.dumps(record))
    with pytest.raises(SystemExit) as exc:
        cli.main([command, "--packet", "review.json", "--enforce", *refs])
    output = capsys.readouterr()
    assert exc.value.code == code, output.err
    if code == 2:
        assert not output.out and output.err
        return output.err
    result = json.loads(output.out)
    assert result["exitCode"] == code
    return result


@pytest.mark.parametrize("n", [499, 500, 501, 3000])
def test_head_report_and_selection_are_not_truncated(n, repo, capsys):
    _, base, head = repo
    actual = packet(base, head, n)
    Path("actual.xml").write_text(actual["report"])
    snap = project.snapshot(
        "local/library", ["main~1", "main"], [("main", "actual.xml")]
    )
    assert len(snap["revisions"][1]["tests"]) == n
    result = enforce(capsys, actual, 3, "--base", "main~1", "--head", "main")
    assert result["comparison"]["checkedAgainstGit"] is True
    assert result["comparison"]["changed"] == actual["changed"]
    assert result["decision"] == "MAPPED CHECKS PASSED"
    assert "unverified" in result["evidence"]
    actual["policy"]["requirements"][0]["tests"].append("z::required")
    blocked = enforce(capsys, actual, 1)
    assert blocked["comparison"]["checkedAgainstGit"] is False
    assert blocked["findings"][0]["tests"] == ["z::required"]


def test_legacy_limits_remain_in_force():
    item = packet("a" * 40, "b" * 40, 501)
    with pytest.raises(ValueError, match="500"):
        inventory(item["report"])
    with pytest.raises(ValidationError):
        Packet.model_validate(
            {k: v for k, v in item.items() if k not in ("comparison", "schema")}
        )


def test_too_many_report_cases_fail_before_export(repo):
    Path("oversize.xml").write_text(report(MAX_RESULTS + 1))
    with pytest.raises(ValueError, match="3000"):
        project.snapshot(
            "local/library", ["main~1", "main"], [("main", "oversize.xml")]
        )


def test_full_six_report_union_preserved_and_overflow_rejected():
    item = packet("a" * 40, "b" * 40)
    ids = [f"Suite::n{i}" for i in range(MAX_SELECTION)]
    item["policy"]["requirements"][0]["tests"] = ids
    output = cli.impact(ProjectPacket.model_validate(item), {})
    assert output["decision"] == "BLOCK"
    assert [t for row in output["findings"] for t in row["tests"]] == ids[1:]
    assert all(len(row["tests"]) <= 500 for row in output["findings"])
    ids.append("Suite::extra")
    with pytest.raises(ValidationError):
        ProjectPacket.model_validate(item)


@pytest.mark.parametrize(
    "base,head,reason",
    [("main~2", "main", "Base commit"), ("main~1", "main~2", "Head commit")],
)
def test_substitution_of_either_commit_is_rejected_even_with_identical_paths(
    base, head, reason, repo, capsys
):
    _, before, after = repo
    message = enforce(
        capsys,
        packet(before, after),
        2,
        "--base",
        base,
        "--head",
        head,
        command="annotate",
    )
    assert reason in message
    assert not Path(".local/ri-review.json").exists()


def test_path_changes_even_with_an_updated_digest_fail_git_recheck(repo, capsys):
    _, base, head = repo
    item = packet(base, head)
    item["changed"].append("extra.py")
    bind(item)
    message = enforce(capsys, item, 2, "--base", base, "--head", head)
    assert "Changed paths differ" in message


def test_missing_git_paths_are_blocked_before_annotation(repo, capsys):
    _, base, head = repo
    item = packet(base, head)
    item["changed"] = ["other.py"]
    item["policy"]["requirements"][0]["paths"] = ["other.py"]
    bind(item)
    assert "Changed paths differ" in enforce(
        capsys, item, 2, "--base", base, "--head", head, command="annotate"
    )


def test_matching_git_annotates_and_makes_scope_visible(repo, capsys):
    _, base, head = repo
    item = packet(base, head, 501)
    item["report"] = item["report"].replace(
        'name="n500"/>', 'name="n500"><failure/></testcase>'
    )
    result = enforce(
        capsys, item, 1, "--base", base, "--head", head, command="annotate"
    )
    saved = json.loads(Path(result["output"]).read_bytes())
    assert saved["comparison"] == {
        **item["comparison"],
        "changed": item["changed"],
        "checkedAgainstGit": True,
    }
    assert saved["findings"][0]["tests"] == ["Suite::n500"]


@pytest.mark.parametrize(
    "key,value",
    [
        ("schema", "ri-review-3"),
        ("schema", 2),
        ("revision", "c" * 40),
        ("changed", ["src/book.py", "extra.py"]),
        ("changed", ["src/book.py", "src/book.py"]),
        ("changed", ["../src/book.py"]),
        ("policy.repo", "other/library"),
        ("comparison.base", "b" * 40),
        ("comparison.base", "f" * 64),
        ("comparison.head", "c" * 40),
        ("comparison.digest", "c" * 64),
        ("comparison.unexpected", True),
        ("comparison.base", None),
        ("comparison.head", 42),
        ("comparison", None),
    ],
)
def test_changed_or_malformed_scope_cannot_replay_in_packet_only_mode(
    key, value, tmp_path, monkeypatch, capsys
):
    monkeypatch.chdir(tmp_path)
    item = packet("a" * 40, "b" * 40)
    row = item
    if "." in key:
        name, key = key.split(".")
        row = item[name]
    row[key] = value
    enforce(capsys, item, 2)


def test_valid_sha256_object_ids_and_reordered_changed_set():
    item = packet("a" * 64, "b" * 64)
    item["changed"].append("src/tax.py")
    bind(item)
    item["changed"].reverse()
    assert ProjectPacket.model_validate(item).comparison.base == "a" * 64
