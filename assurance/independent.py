"""Replay a fixed, externally labelled request-compatibility exercise."""

import hashlib
import json
from collections import Counter
from pathlib import Path

from assurance.signals import contracts

DATA = Path(__file__).resolve().parents[1] / "evaluation" / "independent"
PROTOCOL_HASH = "946330ddbdba8960837addfabdc4bfb5b198c4bce535096f2302a971fc08c595"
BLOBS_HASH = "7eb5b572034bdde123ac22d4086ae42981556c79cf2e575387deeb9f640fdf4f"
MODES = ("primary", "paired")


def digest(data):
    return hashlib.sha256(data).hexdigest()


def read_locked(path, expected):
    raw = path.read_bytes()
    if digest(raw) != expected:
        raise ValueError(f"Frozen file changed: {path.name}")
    return json.loads(raw)


def protocol(data=DATA):
    return read_locked(data / "protocol.json", PROTOCOL_HASH)


def baseline_comparator(spec, data=DATA):
    """Check the archived implementation against the original study before import."""
    path = data / "baseline.py"
    if digest(path.read_bytes()) != spec["comparator_sha256"]:
        raise ValueError("Archived comparator differs from the study")
    from evaluation.independent import baseline

    if digest(Path(baseline.__file__).read_bytes()) != spec["comparator_sha256"]:
        raise ValueError("Imported comparator differs from the study")
    return baseline.compare


def project(files):
    """Drop descriptions and comments. Keep the schema, data and validity verbatim."""
    spec = protocol()
    blobs = read_locked(DATA / "blobs.json", BLOBS_HASH)
    inputs, labels = {}, {}
    for family in spec["files"]:
        name = f"{spec['directory']}/{family}.json"
        raw = files(name)
        # Git's blob identifier covers the exact upstream file, including whitespace.
        header = f"blob {len(raw)}\0".encode()
        if hashlib.sha1(header + raw, usedforsecurity=False).hexdigest() != blobs[name]:
            raise ValueError(f"Upstream file differs: {name}")
        inputs[family] = []
        for i, group in enumerate(json.loads(raw), 1):
            values = []
            for j, example in enumerate(group["tests"], 1):
                values.append(example["data"])
                labels[f"{family}/{i}/{j}"] = example["valid"]
            inputs[family].append({"schema": group["schema"], "values": values})
    return inputs, labels


def singleton(value):
    """Describe exactly the same value with redundant, true constraints."""
    schema = {"enum": [value]}
    if value is None:
        schema["type"] = "null"
    elif isinstance(value, bool):
        schema["type"] = "boolean"
    elif isinstance(value, (float, int)):
        schema.update(
            type="integer" if int(value) == value else "number",
            minimum=value,
            maximum=value,
        )
    elif isinstance(value, str):
        schema.update(type="string", minLength=len(value), maxLength=len(value))
    elif isinstance(value, list):
        schema.update(type="array", minItems=len(value), maxItems=len(value))
    elif isinstance(value, dict):
        schema["type"] = "object"
        if value:
            schema["required"] = sorted(value)
    else:
        raise TypeError("Unsupported JSON value")
    return schema


def request(schema):
    post = {
        "requestBody": {
            "required": True,
            "content": {"application/json": {"schema": schema}},
        },
        "responses": {"204": {"description": "Accepted"}},
    }
    return {
        "openapi": "3.1.0",
        "info": {"title": "Compatibility check", "version": "1"},
        "paths": {"/example": {"post": post}},
    }


def screen(old, new, *, baseline=None):
    compare = contracts.compare if baseline is None else baseline
    try:
        findings = compare(request(old), request(new))
    except ValueError:
        return "error"
    kinds = {item["kind"] for item in findings}
    if kinds - {"Breaking", "Review", "Compatible"}:
        raise ValueError("Unknown contract finding")
    # The original study let a breaking finding take precedence over a review.
    # The regression must also reject reviews hidden behind a correct break.
    if baseline is None and {"Review", "Breaking"} <= kinds:
        raise ValueError("Unexpected review alongside a breaking finding")
    if "Breaking" in kinds:
        return "breaking"
    return "review" if "Review" in kinds else "clear"


def predict(inputs, *, baseline=None):
    predictions = {}
    for family, groups in inputs.items():
        for i, group in enumerate(groups, 1):
            for j, value in enumerate(group["values"], 1):
                target = group["schema"]
                predictions[f"{family}/{i}/{j}"] = {
                    "primary": screen({"enum": [value]}, target, baseline=baseline),
                    "paired": screen(singleton(value), target, baseline=baseline),
                }
    return predictions


def score(predictions, labels):
    if not predictions or predictions.keys() != labels.keys():
        raise ValueError("The label set must match every prediction")
    if any(type(valid) is not bool for valid in labels.values()):
        raise ValueError("Each label must be a boolean")
    summary = {
        "cases": len(labels),
        "defects": sum(not valid for valid in labels.values()),
        "paired_disagreements": 0,
        "families": {},
    }
    for mode in MODES:
        totals = Counter(tp=0, tn=0, fp=0, fn=0, errors=0, review_only=0)
        for key, row in predictions.items():
            family = key.split("/")[0]
            counts = (
                summary["families"]
                .setdefault(family, {})
                .setdefault(
                    mode, Counter(tp=0, tn=0, fp=0, fn=0, errors=0, review_only=0)
                )
            )
            verdict = row[mode]
            if verdict == "error":
                outcome = "errors"
            elif verdict == "clear":
                outcome = "tn" if labels[key] else "fn"
            elif verdict in ("breaking", "review"):
                outcome = "fp" if labels[key] else "tp"
            else:
                raise ValueError("Unknown verdict")
            counts[outcome] += 1
            totals[outcome] += 1
            if verdict == "review":
                counts["review_only"] += 1
                totals["review_only"] += 1
        summary[mode] = totals

    def decision(verdict):
        return "flag" if verdict in ("review", "breaking") else verdict

    summary["paired_disagreements"] = sum(
        decision(row["primary"]) != decision(row["paired"])
        for row in predictions.values()
    )
    return summary
