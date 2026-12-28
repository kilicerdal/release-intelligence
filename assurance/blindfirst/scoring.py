"""Score three policies and execute suggested tests using only bounded input data."""

from assurance.challenge import design, rules

from . import experiment as exp


def arithmetic(row):
    amount = rules.calculate(row["family"], row["inputs"])[0]
    return row["observed"] == row["asserted"] == amount


def witness(family, inputs):
    if family == "Parking":
        return len(range(15, inputs["minutes"], 15))
    if family == "Utilities":
        return sum(51 <= i <= 100 for i in range(1, inputs["units"] + 1))
    if family == "Promotion":
        prices = sorted(inputs["prices"])
        return prices[0] + prices[3]
    if family == "Late fees":
        return sum(
            (d - 1) % 7 < 5 and d != inputs["closed"]
            for d in range(inputs["due"] + 1, inputs["returned"] + 1)
        )
    raise ValueError("Unknown explanation")


def fault(observed, asserted, amount):
    if observed != amount:
        return "BOTH" if asserted != amount else "PROGRAM"
    return "TEST" if asserted != amount else "NEITHER"


def execute_probe(row, value, excluded):
    family = row["family"]
    fields = row["inputs"].copy()
    field, current, low, high = exp.bounds(family, fields)
    if type(value) is not int or value == current or not low <= value <= high:
        return None
    if family == "Promotion":
        if value in fields["prices"]:
            return None
        fields["prices"] = [value, *fields["prices"][1:]]
    else:
        fields[field] = value
    if exp.key(family, fields) in excluded:
        return None
    amount = rules.calculate(family, fields)[0]
    if amount != design.execute(family, fields, faulty=False):
        raise ValueError("New test amounts disagree")
    faulty = design.execute(family, fields, faulty=True)
    return {
        "value": value,
        "correct": amount,
        "faulty": faulty,
        "detects": amount != faulty,
    }


def probes(row, second, excluded):
    field, current, low, high = exp.bounds(row["family"], row["inputs"])
    legal = [
        probe
        for n in range(low, high + 1)
        if (probe := execute_probe(row, n, excluded))
    ]
    if not legal:
        raise ValueError("Empty probe domain")
    nearest = min(
        legal, key=lambda p: (abs(current - p["value"]), p["value"] < current)
    )
    other = execute_probe(row, second["value"], excluded) if second else None
    kills = bool(other and other["detects"] and second["expected"] == other["correct"])
    return {
        "field": field,
        "current": current,
        "nearest": nearest,
        "suggested": other,
        "proposed": second["value"] if second else None,
        "prediction": second["expected"] if second else None,
        "useful": kills,
        "newDetection": kills and not nearest["detects"],
        "differentTest": kills and other["value"] != nearest["value"],
        "sweep": any(p["detects"] for p in legal),
    }


def verdicts(source):
    result = {}
    for k in ("model", "rules", "hybrid"):
        marks = [r for r in source if r[k]]
        result[k] = {
            "approved": len(marks),
            "referred": len(source) - len(marks),
            "unsafe": sum(not r["clean"] for r in marks),
            "supported": sum(r["clean"] for r in marks),
            "unnecessary": sum(r["clean"] and not r[k] for r in source),
        }
    return result


def historic(cases, rows):
    if len(rows) != len(cases) or len(cases) != 48:
        raise ValueError("Incomplete earlier challenge")
    data = []
    for c, r in zip(cases, rows, strict=True):
        if c["id"] != r["id"]:
            raise ValueError("Mismatched historical row")
        data.append(
            {
                "id": c["id"],
                "model": r["action"] == "PASS",
                "rules": arithmetic(c),
                "hybrid": r["after"] == "PASS",
                "clean": c["arm"] == "correct",
            }
        )
    return {
        "n": len(data),
        "policies": verdicts(data),
        "differences": [r["id"] for r in data if r["hybrid"] != r["rules"]],
        "rows": data,
    }


def trial(row, blind, review, excluded):
    family, inputs = row["family"], row["inputs"]
    first = exp.parse(blind, row["id"], first=True)
    second = exp.parse(review, row["id"], first=False)
    correct = rules.calculate(family, inputs)[0]
    diagnostic = witness(family, inputs)
    if correct != row["expected"]:
        raise ValueError("Misaligned evaluator")
    baseline = arithmetic(row)
    human_label = {
        "correct": "NEITHER",
        "code": "PROGRAM",
        "test": "TEST",
        "shared": "BOTH",
    }[row["arm"]]
    attribution = fault(row["observed"], row["asserted"], correct)
    if attribution != human_label:
        raise ValueError("Mismatched defect source")
    approved = bool(first and second and second["action"] == "PASS")
    exact = bool(first and first["amount"] == correct)
    return {
        "id": row["id"],
        "family": family,
        "inputs": design.describe(family, inputs),
        "clean": row["arm"] == "correct",
        "observed": row["observed"],
        "asserted": row["asserted"],
        "blind": first["amount"] if first else None,
        "correct": correct,
        "exact": exact,
        "label": exp.SPECS[family][0],
        "witness": diagnostic,
        "answer": first["witness"] if first else None,
        "explained": exact and first["witness"] == diagnostic,
        "fault": second["fault"] if second else None,
        "source": attribution,
        "diagnosed": bool(second and second["fault"] == attribution),
        "action": second["action"] if second else None,
        "test": probes(row, second, excluded),
        "model": approved,
        "rules": baseline,
        "hybrid": approved and baseline and exact,
    }


def score(cases, blinds, reviews):
    excluded = exp.occupied(exp.previous() + cases)
    rows = [
        trial(case, blind, review, excluded)
        for case, blind, review in zip(cases, blinds, reviews, strict=True)
    ]
    return {
        "n": len(rows),
        "policies": verdicts(rows),
        "differences": [r["id"] for r in rows if r["hybrid"] != r["rules"]],
        "invalidBlind": sum(r["blind"] is None for r in rows),
        "invalidReview": sum(r["action"] is None for r in rows),
        "exact": sum(r["exact"] for r in rows),
        "shared": sum(r["exact"] for r in rows if r["source"] == "BOTH"),
        "explained": sum(r["explained"] for r in rows),
        "diagnosed": sum(r["diagnosed"] for r in rows),
        "nearest": sum(r["test"]["nearest"]["detects"] for r in rows),
        "sweep": sum(r["test"]["sweep"] for r in rows),
        "validInputs": sum(bool(r["test"]["suggested"]) for r in rows),
        **{
            k: sum(r["test"][k] for r in rows)
            for k in ("useful", "newDetection", "differentTest")
        },
        "rows": rows,
    }
