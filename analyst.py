"""Optional local test recommendation. Model output is never rendered as prose."""

import json
import os
from typing import Literal, TypedDict

from psycopg.types.json import Jsonb
from pydantic import BaseModel, ConfigDict

from analysis_engine import connect
from assurance.lab.packets import TESTS
from assurance.selection import CATALOG
from local_model import Model, Ollama
from server import report as reviewed_snapshot

MODEL = "qwen2.5-coder:3b"
OPTIONS = {key: (CATALOG[key][1], text) for key, text in TESTS.items()}


class Pick(BaseModel):
    model_config = ConfigDict(extra="forbid")
    requirement: str
    test: Literal["replay", "timeout", "funds", "normal", "exact", "high", "repeat"]
    added_line: str


def validate(pick, report, diff):
    expected, text = OPTIONS[pick.test]
    gaps = {
        r["key"]
        for r in report["rows"]
        if not r["covered"] and r["severity"] == "Critical"
    }
    additions = {
        line[1:].strip()
        for line in diff
        if line.startswith("+") and not line.startswith("+++")
    }
    if (
        not report["green"]
        or pick.requirement != expected
        or expected not in gaps
        or pick.added_line not in additions
    ):
        raise ValueError(
            "Recommendation lacks matching critical gap or source evidence"
        )
    return text


class Claim(Pick):
    explanation: Literal[
        "timeout_unchecked",
        "funds_unchecked",
        "replay_unchecked",
        "normal_unchecked",
        "exact_unchecked",
        "high_unchecked",
        "repeat_unchecked",
    ]


class State(TypedDict, total=False):
    prompt: str
    schema: dict
    response: dict
    record: dict


def generate_analysis(report, provider: Model):
    for key in ("LANGSMITH_TRACING", "LANGCHAIN_TRACING_V2", "LANGCHAIN_TRACING"):
        os.environ[key] = "false"
    from langgraph.graph import END, START, StateGraph

    if not report["green"] or report["archived"] or report["project"] != "northstar":
        raise ValueError("Expected a current green Northstar candidate")
    if not any(
        r["severity"] == "Critical" and not r["covered"] for r in report["rows"]
    ):
        raise ValueError("No uncovered critical behavior")

    def prepare(_):
        schema = Claim.model_json_schema()
        schema["properties"]["requirement"]["enum"] = [r["key"] for r in report["rows"]]
        schema["properties"]["added_line"]["enum"] = [
            line[1:].strip()
            for line in report["diff"]
            if line.startswith("+") and not line.startswith("+++")
        ]
        data = {
            "requirements": [
                {
                    k: r[k]
                    for k in (
                        "key",
                        "severity",
                        "title",
                        "rule",
                        "covered",
                        "direct",
                        "related",
                    )
                }
                for r in report["rows"]
            ],
            "diff": report["diff"],
            "choices": {k: v[1] for k, v in OPTIONS.items()},
        }
        return {
            "schema": schema,
            "prompt": "Select the uncovered critical requirement. Match its exact precondition to the test. Distinguish a missing confirmation (timeout) from a payment already confirmed (replay). An overdraft uses funds. An ordinary debit uses normal. Never substitute one for another. Cite its exact added source line, choose its test and explain the missing behavior with the corresponding _unchecked code. Return JSON.\n"
            + json.dumps(data),
        }

    def infer(state):
        return {"response": provider.generate(state["prompt"], state["schema"])}

    def check(state):
        response = state["response"].copy()
        choice = Claim.model_validate_json(response.pop("output"))
        text = validate(choice, report, report["diff"])
        if choice.explanation != choice.test + "_unchecked":
            raise ValueError("Unsupported explanation")
        row = next(r for r in report["rows"] if r["key"] == choice.requirement)
        facts = {
            "repeat": "two successive lost confirmations",
            "high": "a high-value retry",
            "exact": "spending the exact balance",
            "timeout": "retrying the same payment after a timeout",
            "normal": "a successful debit",
            "funds": "rejection for insufficient funds",
            "replay": "a completed payment replay",
        }
        summary = f"{len(row['related'])} passing checks called this endpoint without directly verifying {facts[choice.test]}."
        return {
            "record": {
                **response,
                "prompt": state["prompt"],
                "choice": choice.model_dump(),
                "text": text,
                "summary": summary,
                "sources": ["requirements.json", "settlement.diff", "assessment.json"],
                "stages": ["prepare", "infer", "validate"],
                "revision": report["revision"],
            }
        }

    graph = StateGraph(State)
    for name, step in [("prepare", prepare), ("infer", infer), ("validate", check)]:
        graph.add_node(name, step)
    for source, target in [
        (START, "prepare"),
        ("prepare", "infer"),
        ("infer", "validate"),
        ("validate", END),
    ]:
        graph.add_edge(source, target)
    return graph.compile().invoke({})["record"]


def recommend(run=None, provider=None):
    with connect() as db:
        report = reviewed_snapshot(db, run, project="northstar")
    record = generate_analysis(report, provider or Ollama(MODEL))
    with connect() as db:
        db.execute("LOCK TABLE analyses, artifacts IN SHARE MODE")
        current = reviewed_snapshot(db, report["id"])
        if (
            current["archived"]
            or not current["green"]
            or current["revision"] != record["revision"]
        ):
            raise ValueError("Evidence changed during inference")
        db.execute(
            "INSERT INTO recommendations(analysis,payload) VALUES (%s,%s)",
            (report["id"], Jsonb(record)),
        )
    print(report["id"], record["model"], record["choice"], record["seconds"])
    return record


if __name__ == "__main__":
    recommend()
