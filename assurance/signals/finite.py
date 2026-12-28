"""Prove inclusion for finite JSON value sets in OpenAPI 3.1 contracts.

The caller selects the direction. Only the schema on the sending side
bounds the set we need to enumerate. Never infer a domain from examples.
"""

import json

from jsonschema import Draft202012Validator, SchemaError

OAS = "https://spec.openapis.org/oas/3.1/dialect/base"
DIALECTS = (OAS, Draft202012Validator.META_SCHEMA["$id"])
MAX_VALUES = 1024
MAX_DEPTH = 32

# Only enable constraints whose meaning is shared by the supported dialects.
# In particular, do not pass references, custom vocabularies, format rules,
# regular expressions or composition to the validator.
KEYWORDS = {
    "$schema",
    "$comment",
    "title",
    "description",
    "example",
    "examples",
    "default",
    "deprecated",
    "type",
    "enum",
    "const",
    "minimum",
    "maximum",
    "exclusiveMinimum",
    "exclusiveMaximum",
    "minLength",
    "maxLength",
    "minItems",
    "maxItems",
    "items",
    "minProperties",
    "maxProperties",
    "required",
    "properties",
    "additionalProperties",
}


def _supported(schema, depth=0):
    if isinstance(schema, bool):
        return True
    if not isinstance(schema, dict) or depth >= MAX_DEPTH or schema.keys() - KEYWORDS:
        return False
    if schema.get("$schema", OAS) not in DIALECTS:
        return False
    if "enum" in schema and (
        not isinstance(schema["enum"], list) or len(schema["enum"]) > MAX_VALUES
    ):
        return False
    properties = schema.get("properties", {})
    if not isinstance(properties, dict):
        return False
    return (
        all(_supported(child, depth + 1) for child in properties.values())
        and _supported(schema.get("items", True), depth + 1)
        and _supported(schema.get("additionalProperties", True), depth + 1)
    )


def _validate(schema):
    # Reject non-JSON numeric values, including nested overflows from a JSON file.
    json.dumps(schema, allow_nan=False)
    try:
        Draft202012Validator.check_schema(schema)
    except SchemaError as exc:
        raise ValueError("Invalid Draft 2020-12 schema constraint") from exc


def inclusion(sender, receiver, request):
    """Return one finding for a finite sender, or defer to structural comparison."""
    if "enum" not in sender and "const" not in sender:
        return None
    if not _supported(sender) or not _supported(receiver):
        return (
            "Review",
            "The finite comparison contains unsupported rules or exceeds its limits.",
        )

    # Each candidate already belongs to the sender's enum. Check its remaining
    # constraints, including const, before treating the value as reachable.
    _validate(sender)
    _validate(receiver)
    constraints = sender.copy()
    values = constraints.pop("enum", None)
    if values is None:
        values = [sender["const"]]
    source = Draft202012Validator(constraints)
    target = Draft202012Validator(receiver)
    origin = "old request" if request else "new response"
    destination = "new request" if request else "old response"
    reachable = 0
    for index, value in enumerate(values):
        if not source.is_valid(value):
            continue
        reachable += 1
        error = next(target.iter_errors(value), None)
        if error is not None:
            location = f"enum[{index}]" if "enum" in sender else "const"
            rule = error.validator or "a false schema"
            return (
                "Breaking",
                f"The {origin} value at {location} violates {rule} in the {destination} schema.",
            )
    if not reachable:
        return (
            "Review",
            f"No value satisfies the {origin} schema. Check its constraints.",
        )
    return (
        "Compatible",
        f"The {destination} schema accepts every permitted {origin} value ({reachable} checked).",
    )
