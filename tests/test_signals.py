"""Independently check compatibility direction, rerun identity and release evidence."""

import json
from copy import deepcopy

import pytest

from assurance.signals import __main__ as cli
from assurance.signals.analysis import classify, clusters, risk, stability
from assurance.signals.contracts import compare
from assurance.signals.replay import FIXTURES, REPORT, read_json, report


def spec(schema, *, request=True):
    content = {"content": {"application/json": {"schema": schema}}}
    operation = {"responses": {"200": {"description": "OK"}}}
    if request:
        operation["requestBody"] = content
    else:
        operation["responses"]["200"].update(content)
    return {"openapi": "3.0.3", "paths": {"/payments": {"post": operation}}}


def test_record_rebuilds_with_consistent_chain_and_distinct_snapshots():
    data = report()
    assert data == read_json(REPORT)
    rows = data["revisions"]
    assert len({r["digest"] for r in rows}) == 6
    assert [r["parent"] for r in rows] == ["root", *[r["digest"] for r in rows[:-1]]]
    assert [r["risk"]["total"] for r in rows] == [0, 45, 85, 70, 30, 0]
    for r in rows:
        assert len(r["tests"]) == 9
        assert sum(len(t["runs"]) for t in r["tests"]) == 45
        assert sum(f["points"] for f in r["risk"]["factors"]) == r["risk"]["total"]
        assert sum(t["failures"] for t in r["tests"]) == sum(
            len(g["members"]) for g in r["groups"]
        )


def test_partial_repair_leaves_two_failures_and_one_timing_signal():
    rows = report()["revisions"]
    partial = rows[3]
    groups = partial["groups"]
    assert [(g["tests"], g["first"], g["previous"]) for g in groups] == [
        (["boundary", "full"], "R2", "R1"),
        (["receipt"], "R3", "R2"),
    ]
    assert groups[0]["fields"] == ["state", "statuses"]
    assert [m["attempt"] for m in groups[1]["members"]] == [2, 4]
    assert rows[2]["groups"][0]["tests"] == ["timeout", "repeat", "half"]
    assert not rows[-1]["groups"]


def test_new_assertion_set_is_a_separate_cluster():
    tests = report()["revisions"][2]["tests"]
    tests[1]["runs"][0]["actual"]["state"] = "pending"
    groups = clusters(tests)
    assert len(groups) == 4
    assert groups[-1]["fields"] == ["balance", "debits", "state"]


def test_weights_cap_and_missing_data_is_not_a_zero():
    assert risk([], [])["total"] == 15
    counts = [{"label": "Failed", "missing": 0}] * 5 + [
        {"label": "Intermittent", "missing": 1}
    ] * 3
    assessment = risk(counts, [{"kind": "Breaking"}] * 8)
    assert assessment["total"] == 100
    assert [f["points"] for f in assessment["factors"]] == [45, 30, 10, 15]
    assert (
        risk([{"label": "Passed", "missing": 0}], [{"kind": "Review"}])["total"] == 15
    )


@pytest.mark.parametrize(
    ("outcomes", "label", "flips"),
    [
        (["pass", "fail", "pass", "fail", "pass"], "Intermittent", 4),
        (["fail", "skip", "pass"], "Intermittent", 0),
        (["pass", "pass"], "Passed", 0),
        (["fail", "fail"], "Failed", 0),
        (["fail", "fail", "error"], "Insufficient", 0),
        (["pass"], "Insufficient", 0),
        (["error", "skip"], "Insufficient", 0),
    ],
)
def test_rerun_categories_and_nonconsecutive_flips(outcomes, label, flips):
    row = classify(outcomes)
    assert row["label"] == label
    assert row["switches"] == flips


def attempt(i, outcome, revision="a", environment="cpu", name="t"):
    return {
        "attempt": i,
        "outcome": outcome,
        "revision": revision,
        "environment": environment,
        "test": name,
    }


def test_different_commits_and_profiles_never_create_a_false_flake():
    rows = [
        attempt(2, "pass"),
        attempt(1, "pass"),
        attempt(1, "fail", revision="b"),
        attempt(1, "fail", environment="gpu"),
        attempt(1, "fail", name="t[2]"),
    ]
    groups = stability(rows)
    assert len(groups) == 4
    assert sorted(g["label"] for g in groups) == ["Insufficient"] * 3 + ["Passed"]


@pytest.mark.parametrize(
    "inputs",
    [
        [],
        [attempt(0, "pass")],
        [attempt(True, "pass")],
        [attempt(2, "pass")],
        [attempt(1, "fail"), attempt(1, "pass")],
        [attempt(1, "pending")],
        [attempt(1, "pass", revision=" ")],
        [{}],
    ],
)
def test_ambiguous_or_corrupt_histories_fail_closed(inputs):
    with pytest.raises(ValueError):
        stability(inputs)


@pytest.mark.parametrize(
    ("before", "after"),
    [
        ({"type": "integer"}, {"type": "number"}),
        ({"type": "integer", "maximum": 2}, {"type": "integer", "maximum": 3}),
        ({"type": "string", "minLength": 3}, {"type": "string", "minLength": 1}),
        (
            {"type": "string", "enum": ["posted"]},
            {"type": "string", "enum": ["posted", "pending"]},
        ),
        ({"type": "string", "nullable": False}, {"type": "string", "nullable": True}),
        (
            {"type": "array", "items": {"type": "integer"}},
            {"type": "array", "items": {"type": "number"}},
        ),
    ],
)
def test_requests_can_widen_and_responses_can_narrow(before, after):
    for first, last, request, kind in [
        (before, after, True, "Compatible"),
        (before, after, False, "Breaking"),
        (after, before, True, "Breaking"),
        (after, before, False, "Compatible"),
    ]:
        result = compare(spec(first, request=request), spec(last, request=request))
        assert [item["kind"] for item in result] == [kind]


def test_enum_order_is_neutral_and_boolean_is_not_integer():
    assert not compare(spec({"enum": [1, 2]}), spec({"enum": [2, 1]}))
    assert compare(spec({"enum": [True]}), spec({"enum": [1]}))[0]["kind"] == "Breaking"


def test_closed_response_disallows_even_an_optional_addition():
    response = {"type": "object", "properties": {}, "additionalProperties": False}
    updated = {**response, "properties": {"fee": {"type": "number"}}}
    changes = compare(spec(response, request=False), spec(updated, request=False))
    assert changes[0]["kind"] == "Breaking"


def test_path_level_parameter_is_overridden_by_operation_and_header_names_fold():
    before = spec({})
    parameters = [{"in": "header", "name": "X-Currency", "required": False}]
    before["paths"]["/payments"]["parameters"] = parameters
    after = deepcopy(before)
    after["paths"]["/payments"]["post"]["parameters"] = [
        {"in": "header", "name": "x-currency", "required": True}
    ]
    result = compare(before, after)
    assert [(c["field"], c["kind"]) for c in result] == [
        ("header x-currency", "Breaking")
    ]


def test_removed_operations_and_response_media_are_reported():
    before = spec({"type": "string"}, request=False)
    before["paths"]["/payments"]["get"] = {"responses": {"200": {"description": "OK"}}}
    after = spec({}, request=False)
    response = after["paths"]["/payments"]["post"]["responses"]
    response["200"].pop("content")
    response["422"] = {"description": "invalid"}
    changes = compare(before, after)
    assert [row["kind"] for row in changes] == ["Breaking", "Breaking", "Review"]
    assert changes[0]["operation"] == "GET /payments"


def test_local_escaped_pointers_and_malformed_references():
    before = spec({"$ref": "#/components/schemas/Payment~1New~0"})
    before["components"] = {"schemas": {"Payment/New~": {"type": "string"}}}
    assert not compare(before, spec({"type": "string"}))
    invalid = spec({"$ref": "https://example.invalid/new.json"})
    assert compare(before, invalid)[0]["kind"] == "Review"
    cycle = deepcopy(before)
    cycle["components"]["schemas"]["Payment/New~"] = {
        "$ref": "#/components/schemas/Payment~1New~0"
    }
    assert compare(before, cycle)[0]["kind"] == "Review"


@pytest.mark.parametrize(
    "bad",
    [
        None,
        {"openapi": "2.0", "paths": {}},
        spec({"properties": None}),
        spec({"maximum": False}),
        spec({"required": "amount"}),
        spec({"enum": "unknown"}),
    ],
)
def test_reject_malformed_contract_data(bad):
    with pytest.raises(ValueError):
        compare(spec({}), bad)


def test_cli_strict_and_permissive_capture_the_same_changes(capsys):
    args = [
        "contract",
        str(FIXTURES / "baseline.json"),
        str(FIXTURES / "required-channel.json"),
    ]
    assert cli.main(args) == 0
    expected = json.loads(capsys.readouterr().out)
    assert len(expected) == 3 and all(c["kind"] == "Breaking" for c in expected)
    assert cli.main([*args, "--strict"]) == 1
    assert json.loads(capsys.readouterr().out) == expected
    assert (
        cli.main(["contract", args[1], str(FIXTURES / "extended.json"), "--strict"])
        == 0
    )


def test_cli_reruns_and_replay_drift_are_independent_of_the_original(
    tmp_path, monkeypatch, capsys
):
    path = tmp_path / "data.json"
    path.write_text(json.dumps([attempt(1, "fail"), attempt(2, "pass")]))
    assert cli.main(["stability", str(path)]) == 0
    assert json.loads(capsys.readouterr().out)[0]["label"] == "Intermittent"
    path.write_text('{"name":"one","name":"two"}')
    with pytest.raises(ValueError, match="duplicate"):
        read_json(path)
    path.write_text("{}")
    monkeypatch.setattr(cli, "REPORT", path)
    with pytest.raises(SystemExit) as exc:
        cli.main(["verify"])
    assert exc.value.code == 2
