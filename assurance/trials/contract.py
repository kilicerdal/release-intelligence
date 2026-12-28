"""Rainline synthetic telemetry trial. This file is fingerprinted before collection."""

import json
from hashlib import sha256

RULES = """Rainline aggregates readings from two rain gauges. Each reading is [gauge, event, value]. The total starts at 0 and the seen set is empty for each test. Values are integer tenths of a millimeter. Accept values from 0 through 100 inclusive. Ignore invalid readings without reserving their IDs. Count each (gauge, event) only once, keeping the first valid value. Output [total, accepted_count] for the entire batch."""
BASE = """Each candidate starts from this pseudocode, with only the stated replacements. Variable names g, e, v correspond to gauge, event and value.
total, count, seen = 0, 0, set()
for g, e, v in batch:
    key = (g, e)
    if v < 0 or v > 100: continue
    if key in seen: continue
    seen.add(key)
    total += v
    count += 1
return [total, count]"""
PROBES = {
    "A": [["W", 1, 17], ["W", 2, 12]],
    "B": [["E", 2, 21], ["E", 2, 28]],
    "C": [["W", 3, 33], ["E", 3, 33]],
    "D": [["W", 1, 0], ["W", 2, 100]],
    "E": [["E", 8, 101], ["E", 8, 11]],
    "F": [["W", 1, -1], ["W", 2, 8]],
}
EXPECTED = {
    "A": [29, 2],
    "B": [21, 1],
    "C": [66, 2],
    "D": [100, 2],
    "E": [11, 1],
    "F": [8, 1],
}
# Each option is a separate implementation. The prompt contains the exact fragments.
EDITS = [
    "Replace key = (g, e) with key = (e, g). Replace total += v with total = v + total.",
    "Replace key = (g, e) with key = (g, e, v).",
    "Replace if v < 0 or v > 100 with if v <= -1 or v >= 101.",
    "Replace key = (g, e) with key = (e,). Replace total += v with total = total + v.",
    "Move the invalid value guard to immediately AFTER seen.add(key).",
    "Replace if v < 0 or v > 100 with if v < 0 or v >= 100.",
    "Replace key = (g, e) with key = (g, e + 1). Move count += 1 before total += v.",
    "Replace if v < 0 or v > 100 with if v < -1 or v > 100.",
]
PICK = [*PROBES, "SAFE"]
SCORING = "One point per candidate for selecting any failing probe or SAFE when none fails. No partial credit. Wrong trial, malformed response, wrong length or unsupported options give zero for the whole batch. No retries."
NAME = "rainline-5A"
OPTIONS = {"temperature": 0, "seed": 42, "num_predict": 192}
MODELS = ("qwen2.5-coder:3b", "qwen3.5:27b")


def packet():
    probes = "\n".join(f"{k} = {json.dumps(v)}" for k, v in PROBES.items())
    changes = "\n".join(f"{i}. {line}" for i, line in enumerate(EDITS, 1))
    return f"""Review these eight independent synthetic changes without tools. For each change choose ONE probe that would expose a difference from the requirement. Use SAFE only if none of the six probes would expose a difference. Order the eight picks by change number. Return only a JSON object with exactly two keys. "trial" must be "{NAME}". "answers" must be an array of eight strings chosen from A, B, C, D, E, F, SAFE.

Requirement
{RULES}

{BASE}

Probes
{probes}

Changes
{changes}

{SCORING}
"""


def digest(data):
    return sha256(data).hexdigest()


def run(index, batch):
    total, count, seen = 0, 0, set()
    for g, e, v in batch:
        key = {1: (e, g), 2: (g, e, v), 4: (e,), 7: (g, e + 1)}.get(index, (g, e))
        if index == 3:
            invalid = v <= -1 or v >= 101
        elif index == 6:
            invalid = v < 0 or v >= 100
        elif index == 8:
            invalid = v < -1 or v > 100
        else:
            invalid = v < 0 or v > 100
        if invalid and index != 5:
            continue
        if key in seen:
            continue
        seen.add(key)
        if invalid:
            continue
        if index == 7:
            count += 1
        total = v + total if index == 1 else total + v
        if index != 7:
            count += 1
    return [total, count]
