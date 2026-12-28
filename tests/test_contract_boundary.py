"""Exercise the public contract checker on fresh, multi-value client payloads."""

import json

import pytest

from assurance.signals import __main__ as cli
from assurance.signals.contracts import compare


def api(schema, *, response=False, route="/invoices"):
    content = {"application/json": {"schema": schema}}
    created = {"description": "Recorded"}
    operation = {"responses": {"201": created}}
    if response:
        created["content"] = content
    else:
        operation["requestBody"] = {"content": content}
    return {"openapi": "3.1.0", "paths": {route: {"put": operation}}}


@pytest.mark.parametrize(
    "allowed, extra, rule",
    [
        (["🌙a", "ab"], "a\u0301b", {"maxLength": 2}),
        ([None, -3, 7.0], True, {"type": ["integer", "null"]}),
        ([False, "ok", 3.25], 3.26, {"maximum": 3.25}),
        (
            [{"batch": [0.0, 2], "label": "ok"}, []],
            {"label": "ok", "batch": [False, 2]},
            {"enum": [[], {"label": "ok", "batch": [0, 2.0]}]},
        ),
        (
            [{"batch": [2, 5]}, {"batch": [4]}],
            {"batch": [2, 6]},
            {
                "required": ["batch"],
                "properties": {"batch": {"items": {"maximum": 5}}},
            },
        ),
    ],
)
def test_each_possible_request_or_response_must_fit(allowed, extra, rule):
    for response in (False, True):
        target = api(rule, response=response)
        for values, breaks in [(allowed, False), ([*allowed, extra], True)]:
            source = api({"enum": values}, response=response)
            before, after = (target, source) if response else (source, target)
            flags = {row["kind"] for row in compare(before, after)} - {"Compatible"}
            assert flags == ({"Breaking"} if breaks else set())


def test_source_constraints_exclude_unreachable_payloads():
    source = {"enum": [3, 4.0, 11, False, 8.5], "type": "integer", "maximum": 10}
    target = api({"enum": [3, 4]})
    assert all(r["kind"] == "Compatible" for r in compare(api(source), target))
    widened = api({**source, "maximum": 11})
    assert any(r["kind"] == "Breaking" for r in compare(widened, target))


def test_openapi_30_clients_can_still_depend_on_nullable_enum_members():
    before = api({"type": "string", "nullable": True, "enum": ["sent", None]})
    after = api({"type": "string"})
    before["openapi"] = after["openapi"] = "3.0.3"
    assert any(row["kind"] == "Breaking" for row in compare(before, after))


def test_a_safe_nested_change_cannot_clear_a_sibling_or_a_deleted_route():
    def envelope(tag, minimum):
        return {
            "type": "object",
            "properties": {
                "tag": tag,
                "count": {"type": "integer", "minimum": minimum},
            },
        }

    before = api(envelope({"enum": ["eu", "us"]}, 0))
    before["paths"].update(api({}, route="/receipts")["paths"])
    after = api(envelope({"maxLength": 2}, 1))
    assert {
        (row["operation"], row["field"], row["kind"])
        for row in compare(before, after)
        if row["kind"] != "Compatible"
    } == {
        ("PUT /invoices", "Request [application/json].count", "Breaking"),
        ("PUT /receipts", "Operation", "Breaking"),
    }


@pytest.mark.parametrize(
    "rule",
    [
        {"$schema": "https://example.invalid/dialect", "maxLength": 4},
        {"properties": {"code": {"$ref": "https://example.invalid/schema"}}},
        {"anyOf": [{"type": "number"}, {"type": "string"}]},
    ],
)
def test_finite_values_do_not_bypass_unsupported_rules(rule):
    source = api({"enum": [{"code": "AB"}, {"code": "CD"}]})
    assert any(row["kind"] != "Compatible" for row in compare(source, api(rule)))


def test_strict_cli_distinguishes_a_safe_rewrite_from_losing_a_client(tmp_path, capsys):
    before, after = tmp_path / "clients.json", tmp_path / "candidate.json"
    source = api({"enum": ["web", "mobile"]}, route="/deliveries")
    before.write_text(json.dumps(source))
    for length, expected in [(6, 0), (5, 1)]:
        rule = {
            "$schema": "https://json-schema.org/draft/2020-12/schema",
            "maxLength": length,
        }
        target = api(rule, route="/deliveries")
        after.write_text(json.dumps(target))
        assert cli.main(["contract", str(before), str(after), "--strict"]) == expected
        assert json.loads(capsys.readouterr().out) == compare(source, target)


@pytest.mark.parametrize(
    "token", ["1e999", "1e-999", "9007199254740993.0", "0.1000000000000000001"]
)
def test_cli_rejects_lossy_numbers_instead_of_clearing_a_rounded_value(tmp_path, token):
    path = tmp_path / "limits.json"
    path.write_text('{"enum": [' + token + "]}")
    with pytest.raises(ValueError, match="precision or range"):
        cli.read_json(path)


def test_reject_non_json_values_before_returning_the_first_witness():
    with pytest.raises(ValueError):
        compare(api({"enum": ["bad", float("inf")]}), api({"type": "number"}))


def test_const_null_is_not_an_unbounded_value():
    assert compare(api({}), api({"const": None}))[0]["kind"] == "Review"
    assert (
        compare(api({"const": None}), api({"type": "null"}))[0]["kind"] == "Compatible"
    )
    assert (
        compare(api({"const": None}), api({"type": "object"}))[0]["kind"] == "Breaking"
    )


def test_supported_dialect_is_not_an_extra_constraint_and_unknown_default_is_reviewed():
    limits = {"type": "integer", "minimum": 2}
    known = {"$schema": "https://json-schema.org/draft/2020-12/schema"}
    assert not compare(api(limits), api({**limits, **known}))
    source = api({"enum": [2, 4]})
    target = api(limits)
    for doc in (source, target):
        doc["jsonSchemaDialect"] = "https://example.invalid/custom"
    assert compare(source, target)[0]["kind"] == "Review"


def test_unreachable_and_oversize_domains_stay_under_review():
    from assurance.signals.finite import MAX_VALUES

    for source in (
        {"enum": [None], "type": "string"},
        {"enum": list(range(MAX_VALUES + 1))},
    ):
        assert compare(api(source), api({}))[0]["kind"] == "Review"


def test_order_is_neutral_and_diagnostics_identify_the_rule_without_echoing_payloads():
    assert not compare(api({"enum": [2, 1]}), api({"enum": [1, 2]}))
    (found,) = compare(api({"enum": ["USD", "sensitive"]}), api({"maxLength": 3}))
    assert found["kind"] == "Breaking"
    assert "enum[1]" in found["reason"] and "maxLength" in found["reason"]
    assert "sensitive" not in found["reason"]


def test_even_a_safe_value_does_not_skip_a_malformed_constraint():
    with pytest.raises(ValueError, match="Draft 2020-12"):
        compare(api({"const": "ok"}), api({"maxLength": 2.5}))
