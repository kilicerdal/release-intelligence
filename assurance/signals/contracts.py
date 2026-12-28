"""Directional compatibility screening for the JSON subset of OpenAPI 3.

Conservative about unsupported changes. Only local pointers are followed.
"""

import json
import math
from collections.abc import Mapping

from . import finite

HTTP = frozenset(["get", "put", "post", "delete", "options", "head", "patch", "trace"])
INFO = {
    "title",
    "description",
    "example",
    "examples",
    "summary",
    "tags",
    "operationId",
    "deprecated",
    "externalDocs",
}
SCHEMA = {
    "type",
    "enum",
    "properties",
    "required",
    "items",
    "maximum",
    "minimum",
    "minLength",
    "maxLength",
    "minItems",
    "maxItems",
    "nullable",
}


def resolve(doc, value):
    visited = set()
    while isinstance(value, dict) and "$ref" in value:
        ref = value["$ref"]
        if (
            not isinstance(ref, str)
            or not ref.startswith("#/")
            or ref in visited
            or value.keys() - {"$ref", "description", "summary"}
        ):
            return None
        visited.add(ref)
        value = doc
        for part in ref[2:].split("/"):
            if not isinstance(value, dict):
                return None
            value = value.get(part.replace("~1", "/").replace("~0", "~"))
    return value if isinstance(value, dict) else None


def extra_changed(before, after, handled):
    missing = object()
    return any(
        before.get(key, missing) != after.get(key, missing)
        for key in (before.keys() | after.keys()) - handled - INFO
    )


def check_schema(schema):
    for key in ("required", "enum"):
        if key in schema and not isinstance(schema[key], list):
            raise ValueError(f"Expected a list in schema {key}")
    if any(not isinstance(x, str) for x in schema.get("required", [])):
        raise ValueError("Required field names must be strings")
    if not isinstance(schema.get("properties", {}), dict):
        raise TypeError("Expected a properties object")
    if type(schema.get("nullable", False)) is not bool:
        raise ValueError("Nullable must be a boolean")
    for key in ("minimum", "maximum", "minItems", "maxItems", "minLength", "maxLength"):
        if key in schema and (
            type(schema[key]) not in (int, float) or not math.isfinite(schema[key])
        ):
            raise ValueError(f"Expected a finite number for {key}")


def enum_values(values):
    return {json.dumps(value, sort_keys=True, allow_nan=False) for value in values}


def same_definition(left, right):
    def normalized(schema):
        result = schema.copy()
        if "enum" in result:
            result["enum"] = sorted(enum_values(result["enum"]))
        return json.dumps(result, sort_keys=True, allow_nan=False)

    return normalized(left) == normalized(right)


class Comparison:
    """An old client must still be able to send its requests and read new responses."""

    def __init__(self, before, after):
        for spec in (before, after):
            if (
                not isinstance(spec, Mapping)
                or not str(spec.get("openapi", "")).startswith(("3.0.", "3.1."))
                or not isinstance(spec.get("paths"), dict)
            ):
                raise ValueError("Expected OpenAPI 3.0 or 3.1 JSON with a paths object")
        self.before = before
        self.after = after
        self.changes = []
        self.operation = "API"
        self.schema_count = 0

    def add(self, kind, field, reason):
        self.changes.append(
            {
                "kind": kind,
                "operation": self.operation,
                "field": field,
                "reason": reason,
            }
        )

    def pair(self, left, right, field):
        old = resolve(self.before, left)
        new = resolve(self.after, right)
        if old is None or new is None:
            self.add(
                "Review",
                field,
                "Invalid, external or unsupported reference. Inspect this definition manually.",
            )
            return None
        return old, new

    def schema(self, left, right, field, request, trail=()):
        pair = self.pair(left, right, field)
        if pair is None:
            return
        a, b = pair
        self.schema_count += 1
        if self.schema_count > 10000:
            raise ValueError("Contract exceeds 10,000 schema comparisons")
        check_schema(a)
        check_schema(b)
        ids = (id(a), id(b))
        if ids in trail or len(trail) >= 32:
            self.add(
                "Review",
                field,
                "Recursive or deeply nested definition. Inspect manually.",
            )
            return
        trail = (*trail, ids)
        handled = SCHEMA
        if all(
            str(doc["openapi"]).startswith("3.1.") for doc in (self.before, self.after)
        ):
            for doc, schema in ((self.before, a), (self.after, b)):
                default = doc.get("jsonSchemaDialect", finite.OAS)
                if schema.get("$schema", default) not in finite.DIALECTS:
                    self.add("Review", field, "Unsupported JSON Schema dialect.")
                    return

            handled = SCHEMA | {"$schema"}
            sender, receiver = (a, b) if request else (b, a)
            proof = finite.inclusion(sender, receiver, request)
            if proof is not None:
                kind, reason = proof
                # A reordering of enum members alone is not a change. JSON
                # serialization distinguishes booleans from numbers in Python.
                if kind != "Compatible" or not same_definition(a, b):
                    self.add(kind, field, reason)
                return
        if extra_changed(a, b, handled) or any(
            k in a or k in b
            for k in (
                "allOf",
                "oneOf",
                "anyOf",
                "not",
                "if",
                "unevaluatedProperties",
                "$dynamicRef",
            )
        ):
            self.add(
                "Review",
                field,
                "Composition or another unsupported schema rule requires inspection.",
            )
        old_type = a.get("type")
        new_type = b.get("type")
        if old_type != new_type:
            # For responses the new output set must fit the old one.
            source, target = (old_type, new_type) if request else (new_type, old_type)
            safe = target is None or (source, target) == ("integer", "number")
            kind = (
                "Review"
                if isinstance(old_type, list) or isinstance(new_type, list)
                else "Compatible"
                if safe
                else "Breaking"
            )
            self.add(
                kind,
                field,
                f"Type changed from {old_type or 'unrestricted'} to {new_type or 'unrestricted'}.",
            )
        if a.get("nullable", False) != b.get("nullable", False):
            kind = "Breaking" if request != bool(b.get("nullable")) else "Compatible"
            self.add(kind, field, "The set of allowed null values changed.")
        if "enum" in a or "enum" in b:
            source, target = (a, b) if request else (b, a)
            unsafe = "enum" in target and (
                "enum" not in source
                or not enum_values(source["enum"]) <= enum_values(target["enum"])
            )
            if (
                unsafe
                or "enum" not in source
                or "enum" not in target
                or enum_values(source["enum"]) != enum_values(target["enum"])
            ):
                self.add(
                    "Breaking" if unsafe else "Compatible",
                    field,
                    f"Allowed values changed from {a.get('enum', 'unrestricted')} to {b.get('enum', 'unrestricted')}.",
                )
        for key in (
            "minimum",
            "maximum",
            "minItems",
            "maxItems",
            "minLength",
            "maxLength",
        ):
            if a.get(key) == b.get(key):
                continue
            source, target = (a, b) if request else (b, a)
            unsafe = key in target and (
                key not in source
                or (
                    target[key] > source[key]
                    if key.startswith("min")
                    else target[key] < source[key]
                )
            )
            self.add(
                "Breaking" if unsafe else "Compatible",
                field,
                f"{key} changed from {a.get(key, 'unbounded')} to {b.get(key, 'unbounded')}.",
            )
        if "items" in a or "items" in b:
            self.schema(
                a.get("items", {}), b.get("items", {}), field + "[]", request, trail
            )
        old_props, new_props = a.get("properties", {}), b.get("properties", {})
        old_req, new_req = set(a.get("required", [])), set(b.get("required", []))
        for key in sorted(old_props.keys() | new_props.keys() | old_req | new_req):
            name = field + "." + key
            lost_guarantee = key in old_req - new_req
            now_required = key in new_req - old_req
            if request and now_required:
                self.add(
                    "Breaking",
                    name,
                    "Existing clients omit this newly required request field.",
                )
            elif not request and lost_guarantee:
                self.add(
                    "Breaking", name, "The response no longer guarantees this field."
                )
            elif key in old_props and key not in new_props:
                self.add(
                    "Review",
                    name,
                    "A previously documented optional field was removed."
                    if key not in old_req
                    else "Field no longer documented. Check how old clients are handled.",
                )
            elif key not in old_props and key in new_props:
                strict = not request and a.get("additionalProperties") is False
                self.add(
                    "Breaking" if strict else "Compatible",
                    name,
                    "A closed response now includes a new field."
                    if strict
                    else "Added a field. Tolerant readers can ignore it."
                    if not request
                    else "Added an optional request field.",
                )
            elif lost_guarantee or now_required:
                self.add(
                    "Compatible",
                    name,
                    "Request field became optional."
                    if request
                    else "Response field is now guaranteed.",
                )
            if key in old_props and key in new_props:
                self.schema(old_props[key], new_props[key], name, request, trail)

    def body(self, left, right, field, request):
        pair = self.pair(left, right, field)
        if not pair:
            return
        a, b = pair
        if request and b.get("required") and not a.get("required"):
            self.add("Breaking", field, "A request body is now required.")
        if extra_changed(a, b, {"content", "required"}):
            self.add("Review", field, "Additional message rules changed.")
        old, new = a.get("content", {}), b.get("content", {})
        for media in sorted(old.keys() | new.keys()):
            label = f"{field} [{media}]"
            if media not in new:
                self.add("Breaking", label, "Media type removed.")
            elif media not in old:
                self.add(
                    "Compatible" if request else "Review", label, "Media type added."
                )
            else:
                self.schema(
                    old[media].get("schema", {}),
                    new[media].get("schema", {}),
                    label,
                    request,
                )

    def parameters(self, doc, path, op):
        out = {}
        for raw in path.get("parameters", []) + op.get("parameters", []):
            data = resolve(doc, raw)
            if not data:
                self.add(
                    "Review", "parameters", "Could not resolve parameter definition."
                )
                continue
            name = data["name"]
            place = data["in"]
            out[place, name.lower() if place == "header" else name] = data
        return out

    def operation_diff(self, a, b, path_a, path_b):
        old = self.parameters(self.before, path_a, a)
        new = self.parameters(self.after, path_b, b)
        for key in sorted(old.keys() | new.keys()):
            field = " ".join(key)
            if key not in new:
                self.add(
                    "Review",
                    field,
                    "Parameter removed. Confirm old requests are still accepted.",
                )
            else:
                if new[key].get("required") and not old.get(key, {}).get("required"):
                    self.add(
                        "Breaking",
                        field,
                        "A previously optional or absent parameter is now required.",
                    )
                elif key not in old:
                    self.add("Compatible", field, "Optional parameter added.")
                if key in old:
                    if extra_changed(
                        old[key], new[key], {"name", "in", "required", "schema"}
                    ):
                        self.add("Review", field, "Parameter options changed.")
                    self.schema(
                        old[key].get("schema", {}),
                        new[key].get("schema", {}),
                        field,
                        True,
                    )
        if "requestBody" in a or "requestBody" in b:
            self.body(
                a.get("requestBody", {}), b.get("requestBody", {}), "Request", True
            )
        old, new = a["responses"], b["responses"]
        if not old or not new:
            raise ValueError("Each operation needs at least one response")
        for key in sorted(old.keys() | new.keys()):
            field = "Response " + key
            if key not in new:
                self.add("Breaking", field, "Documented response removed.")
            elif key not in old:
                self.add(
                    "Review",
                    field,
                    "Clients may need to handle this new response status.",
                )
            else:
                self.body(old[key], new[key], field, False)
        if extra_changed(a, b, {"parameters", "requestBody", "responses"}):
            self.add("Review", "Operation", "Additional operation rules changed.")

    def compare(self):
        if extra_changed(self.before, self.after, {"info", "paths", "components"}):
            self.add("Review", "API", "Top-level settings changed.")
        if extra_changed(
            self.before.get("components", {}),
            self.after.get("components", {}),
            {"schemas", "parameters", "responses", "requestBodies"},
        ):
            self.add("Review", "Components", "Shared component settings changed.")
        old, new = self.before["paths"], self.after["paths"]
        for path in sorted(old.keys() | new.keys()):
            self.operation = "API"
            a, b = old.get(path, {}), new.get(path, {})
            if not isinstance(a, dict) or not isinstance(b, dict):
                raise TypeError("Expected an object for each path")
            if "$ref" in a or "$ref" in b:
                self.add("Review", path, "Path references require manual inspection.")
                continue
            if extra_changed(a, b, {"parameters", *HTTP}):
                self.add("Review", path, "Path-level settings changed.")
            for method in sorted((a.keys() | b.keys()) & HTTP):
                self.operation = f"{method.upper()} {path}"
                if method not in b:
                    self.add("Breaking", "Operation", "Route removed.")
                elif method not in a:
                    self.add("Compatible", "Operation", "Route added.")
                else:
                    self.operation_diff(a[method], b[method], a, b)
        return self.changes


def compare(before, after):
    try:
        return Comparison(before, after).compare()
    except (AttributeError, KeyError, TypeError, RecursionError, OverflowError) as exc:
        raise ValueError("Malformed or unsupported OpenAPI definition") from exc
