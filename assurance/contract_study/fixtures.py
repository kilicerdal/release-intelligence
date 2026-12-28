"""Compile a synthetic courier study using ordinary business predicates.

This module deliberately imports neither the comparator nor a schema validator.
Every family has distinct messages on the two sides of the API. Expectations
come from the examples and predicates, never from the receiving schemas.
"""

import hashlib
import json


def integer(n):
    return type(n) is int or (type(n) is float and n.is_integer())


def words(s):
    return isinstance(s, str)


def records():
    cases, key = {}, {}

    def add(route, direction, sender, receiver, answer):
        before, after = (
            (sender, receiver) if direction == "request" else (receiver, sender)
        )
        case = {
            "route": "/dispatch/" + route,
            "direction": direction,
            "before": before,
            "after": after,
        }
        serial = json.dumps(case, sort_keys=True, ensure_ascii=False).encode()
        code = hashlib.sha256(serial).hexdigest()[:12]
        if code in cases:
            raise ValueError("Repeated dispatch comparison")
        cases[code], key[code] = case, answer

    def family(
        route,
        rule,
        receive,
        accept,
        requests,
        responses,
        *,
        limits=None,
        possible=lambda v: True,
        constant=False,
    ):
        for direction, samples in (("request", requests), ("response", responses)):
            for values in samples:
                if constant and len(values) != 1:
                    raise ValueError("A constant must identify exactly one message")
                send = (
                    {"const": values[0]}
                    if constant
                    else {"enum": values, **(limits or {})}
                )
                excluded = [i for i, value in enumerate(values) if not possible(value)]
                rejected = [
                    i
                    for i, value in enumerate(values)
                    if i not in excluded and not accept(value)
                ]
                if len(excluded) == len(values):
                    raise ValueError(
                        "A scored sender must have at least one permitted message"
                    )
                add(
                    route,
                    direction,
                    send,
                    receive,
                    {
                        "rule": rule,
                        "expected": "Breaking" if rejected else "Compatible",
                        "excluded": excluded,
                        "rejected": rejected,
                    },
                )

    family(
        "weight",
        "The scale reports whole grams above 50 through 10,000.",
        {"type": "integer", "exclusiveMinimum": 50, "maximum": 10000},
        lambda v: integer(v) and 50 < v <= 10000,
        [[51, 540, 10000], [250, 50, 51]],
        [[10001, 10000], [77, 9999, 310.0]],
    )
    family(
        "fee",
        "A fee may be zero and must stay below 25 credits.",
        {"type": "number", "minimum": 0, "exclusiveMaximum": 25},
        lambda v: type(v) in (int, float) and 0 <= v < 25,
        [[5.5, -0.25, 24], [0, 12.75, 24.5]],
        [[1, 24.875], [0, 0.25, 25]],
    )
    family(
        "label",
        "A short label has two to four Unicode code points before normalization.",
        {"type": "string", "minLength": 2, "maxLength": 4},
        lambda v: words(v) and 2 <= len(v) <= 4,
        [["箱📦", "ABCD"], ["🚲", "🚲2"]],
        [["è123", "e\u0300123"], ["e\u0300", "北西2"]],
    )
    family(
        "priority",
        "The priority code is null, false, 1 or the text rush. Booleans and numbers differ.",
        {"enum": [None, False, 1, "rush"]},
        lambda v: v is None or v is False or (integer(v) and v == 1) or v == "rush",
        [[1, True, "rush"], ["rush", False, 1.0]],
        [[None, 1, False], [0, None]],
    )

    family(
        "bins",
        "A pallet occupies one to three bins numbered 0 through 7.",
        {
            "type": "array",
            "minItems": 1,
            "maxItems": 3,
            "items": {"type": "integer", "minimum": 0, "maximum": 7},
        },
        lambda v: 1 <= len(v) <= 3 and all(integer(i) and 0 <= i <= 7 for i in v),
        [[[0, 4, 7], [1]], [[2], [], [6]]],
        [[[3, 2], [0, 2, 7, 6]], [[3, 7], [7, 2, 0]]],
    )
    family(
        "dimensions",
        "A parcel requires a size in millimetres with positive integral length and width.",
        {
            "type": "object",
            "required": ["mm"],
            "properties": {
                "mm": {
                    "type": "object",
                    "required": ["l", "w"],
                    "properties": {
                        k: {"type": "integer", "minimum": 1} for k in ("l", "w")
                    },
                }
            },
        },
        lambda v: all(
            integer(v.get("mm", {}).get(k)) and v["mm"][k] > 0 for k in ("l", "w")
        ),
        [
            [{"mm": {"l": 20, "w": 15}}, {"mm": {"l": 4}}],
            [{"mm": {"l": 1, "w": 12}}, {"mm": {"l": 7, "w": 3}}],
        ],
        [
            [{"mm": {"l": 2, "w": 1}}, {"mm": {"l": 80, "w": 30, "h": 8}}],
            [{"mm": {"l": 0, "w": 9}}, {"mm": {"l": 40, "w": 8}}],
        ],
    )
    family(
        "zone",
        "A zone needs a three-character depot code. Only a bay number may accompany it.",
        {
            "type": "object",
            "required": ["depot"],
            "properties": {
                "depot": {"type": "string", "minLength": 3, "maxLength": 3},
                "bay": {"type": "integer"},
            },
            "additionalProperties": False,
        },
        lambda v: (
            set(v) <= {"depot", "bay"}
            and words(v.get("depot"))
            and len(v["depot"]) == 3
            and integer(v.get("bay", 0))
        ),
        [
            [{"depot": "Q18"}, {"depot": "S20", "bay": 2}],
            [{"depot": "A01", "shelf": 5}, {"depot": "B02"}],
        ],
        [
            [{"depot": "DC1"}, {"depot": "X11", "bay": True}],
            [{"depot": "E10", "bay": 3}, {"depot": "M20"}],
        ],
    )
    family(
        "notice",
        "If present, the notification flag must be a boolean or null.",
        {"type": "object", "properties": {"notify": {"type": ["boolean", "null"]}}},
        lambda v: v.get("notify") is None or isinstance(v["notify"], bool),
        [[{"notify": True}, {"notify": 1}], [{}, {"notify": False}, {"notify": None}]],
        [[{"notify": None}, {"notify": True}], [{}, {"notify": "yes"}]],
    )

    family(
        "seal",
        "The seal is a closed manifest with verification true and leg sequence [1, 2].",
        {"const": {"verified": True, "legs": [1, 2]}},
        lambda v: (
            v.get("verified") is True
            and set(v) == {"legs", "verified"}
            and all(integer(i) for i in v["legs"])
            and v["legs"] == [1, 2]
        ),
        [[{"legs": [1.0, 2], "verified": True}], [{"verified": 1, "legs": [1, 2]}]],
        [
            [{"legs": [True, 2], "verified": True}],
            [{"verified": True, "legs": [1, 2.0]}],
        ],
        constant=True,
    )
    family(
        "reference",
        "Only text references can leave the sender. The receiver accepts at most five code points.",
        {"type": "string", "maxLength": 5},
        lambda v: len(v) <= 5,
        [[99, "ID119", "ID1200"], ["R1000", None, "RU9"]],
        [[False, "Q31", "Z0000"], ["F8401", "TOOLONG", 23]],
        limits={"type": "string"},
        possible=words,
    )
    family(
        "temperature",
        "The sensor suppresses readings below minus five. Cold storage also rejects readings above three.",
        {"type": "number", "minimum": -5, "maximum": 3},
        lambda v: -5 <= v <= 3,
        [[-6, -5, 3], [-7, 1, 3.25]],
        [[-8, 4, -4], [0, -5, -10, 2.5]],
        limits={"type": "number", "minimum": -5},
        possible=lambda v: v >= -5,
    )
    family(
        "scans",
        "A scan list contains one or more records. Each holds only a Boolean signature flag.",
        {
            "type": "array",
            "minItems": 1,
            "items": {
                "type": "object",
                "additionalProperties": False,
                "required": ["signed"],
                "properties": {"signed": {"type": "boolean"}},
            },
        },
        lambda v: (
            bool(v)
            and all(set(s) == {"signed"} and isinstance(s["signed"], bool) for s in v)
        ),
        [
            [[{"signed": True}, {}], [{"signed": False}]],
            [[{"signed": False}, {"signed": True}], [{"signed": True}]],
        ],
        [
            [[{"signed": True}, {"signed": True}], [{"signed": False}]],
            [[{"signed": True}], [{"signed": False, "id": 9}]],
        ],
    )

    # Policy controls have no compatible/breaking truth label. Do not use them
    # to improve the scored denominator or count them as compatibility errors.
    for direction, rule, send, receive in (
        ("request", "composition", {"enum": [2, 4]}, {"allOf": [{"minimum": 3}]}),
        (
            "response",
            "composition",
            {"const": "gate"},
            {"anyOf": [{"type": "string"}, {"type": "integer"}]},
        ),
        (
            "request",
            "unsupported rule",
            {"enum": [4, 8]},
            {"type": "integer", "multipleOf": 4},
        ),
        (
            "response",
            "unsupported rule",
            {"enum": [[1], [1, 1]]},
            {"type": "array", "uniqueItems": True},
        ),
        (
            "request",
            "empty sending domain",
            {"const": "pallet", "type": "integer"},
            {"type": "string"},
        ),
        (
            "response",
            "empty sending domain",
            {"enum": [-3, -4], "minimum": 0},
            {"type": "number"},
        ),
        (
            "request",
            "unknown dialect",
            {"const": 1},
            {"$schema": "https://example.invalid/courier", "type": "integer"},
        ),
        (
            "response",
            "unknown dialect",
            {"const": "lost", "$schema": "https://example.invalid/courier"},
            {"type": "string"},
        ),
    ):
        add("policy", direction, send, receive, {"expected": "Review", "rule": rule})
    return cases, key
